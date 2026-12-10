"""Experimental single-GPU coordinator. Launch is gated pending end-to-end validation."""
from __future__ import annotations
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

from archive import archive_tree, sha256, write_receipt
from evaluation_adapter import evaluate
from replication import RUNS, training_status
from training_adapter import train_one, validate_prepared
from workflow import atomic_json, exclusive_lock

ROOT = Path(__file__).resolve().parents[2]
BRANCH = "codex/arm-b-d-multiseed-replication"


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.strip()


def publish(relative: Path, message: str):
    git("add", "--", relative.as_posix())
    if git("diff", "--cached", "--name-only", "--", relative.as_posix()):
        git("commit", "--only", "-m", message, "--", relative.as_posix())
    # A previous push may have failed after the commit was created.
    git("push", "origin", f"HEAD:refs/heads/{BRANCH}")


def environment():
    import torch, transformers, numpy
    if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
        raise RuntimeError("The replication requires exactly one CUDA GPU visible to the worker")
    info = torch.cuda.get_device_properties(0)
    return {"gpu": torch.cuda.get_device_name(0), "gpu_memory_bytes": info.total_memory,
            "torch": torch.__version__, "cuda_runtime": torch.version.cuda,
            "transformers": transformers.__version__, "numpy": numpy.__version__,
            "python": platform.python_version(), "platform": platform.platform(),
            "branch": git("branch", "--show-current")}


def run(root: Path, prepared: Path, cache: Path, frozen_eval: Path, social: Path):
    """Run only after the production entry point's readiness gate has been lifted."""
    root, prepared, cache = root.resolve(), prepared.resolve(), cache.resolve()
    with exclusive_lock(root / "workflow/coordinator.lock"):
        if git("branch", "--show-current") != BRANCH:
            raise ValueError("Unexpected branch")
        validate_prepared(prepared)
        runtime = environment()
        state_path = root / "workflow/runtime.json"
        if state_path.exists():
            if json.loads(state_path.read_text(encoding="utf-8")) != runtime:
                raise ValueError("Runtime differs from the frozen replication environment")
        else:
            if git("status", "--porcelain"):
                raise ValueError("Commit all source and configuration changes before launch")
            atomic_json(state_path, runtime)
        snapshot_metadata = root / "provenance/source.json"
        if snapshot_metadata.exists():
            source = json.loads(snapshot_metadata.read_text(encoding="utf-8"))["git_commit"]
            changed = git("diff", "--name-only", source, "HEAD", "--", ".",
                          ":(exclude)results/epistemic_qwen25_15b_bd_multiseed",
                          ":(exclude)reports/arm_bd_multiseed_replication/generated")
            if changed or git("diff", "--name-only", "--", "."):
                raise ValueError("Executed source changed since the run was initialized")
        else:
            snapshot_metadata.parent.mkdir(parents=True, exist_ok=True)
            source = git("rev-parse", "HEAD")
            snapshot = snapshot_metadata.parent / "source.tar"
            subprocess.run(["git", "archive", "--format=tar", f"--output={snapshot}", source], cwd=ROOT, check=True)
            shutil.copy2(state_path, snapshot_metadata.parent / "runtime.json")
            freeze = subprocess.run([sys.executable, "-m", "pip", "freeze"], check=True,
                                    text=True, stdout=subprocess.PIPE).stdout
            (snapshot_metadata.parent / "requirements.resolved.txt").write_text(freeze, encoding="utf-8")
            atomic_json(snapshot_metadata, {"git_commit": source, "source_tar_sha256": sha256(snapshot)})
        source_receipt_path = root / "archive_receipts/source.json"
        if not source_receipt_path.exists():
            source_receipt = archive_tree(snapshot_metadata.parent, "provenance/source", root / "remote_verification_cache")
            write_receipt(source_receipt_path, source_receipt)
        progress = root / "workflow/progress.json"
        def mark(stage, **details):
            atomic_json(progress, {"stage": stage, "updated_unix": time.time(), **details})
        verification_dir = root / "remote_verification_cache"
        def save_checkpoint(seed, arm, run_dir):
            state = training_status(root, seed, arm)
            if state["training"] == "error":
                raise ValueError(str(state))
            latest = json.loads((run_dir / "latest.json").read_text(encoding="utf-8"))
            checkpoint = run_dir / latest["checkpoint"]
            mark("archiving_checkpoint", seed=seed, arm=arm, **{"checkpoint": checkpoint.name})
            receipt_path = root / "archive_receipts" / f"seed-{seed:04d}" / arm / (checkpoint.name + ".json")
            if receipt_path.exists():
                receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
                actual = {p.relative_to(checkpoint).as_posix(): sha256(p)
                          for p in checkpoint.rglob("*") if p.is_file()}
                recorded = {p: v["sha256"] for p, v in receipt.get("verified_files", {}).items()}
                if receipt.get("status") != "verified" or actual != recorded:
                    raise ValueError("Previously archived checkpoint has changed or is incomplete")
            else:
                receipt = archive_tree(checkpoint, f"runs/seed-{seed:04d}/{arm}/{checkpoint.name}", verification_dir)
                write_receipt(receipt_path, receipt)
            published = ROOT / "results/epistemic_qwen25_15b_bd_multiseed" / f"seed-{seed:04d}" / arm / "training"
            published.mkdir(parents=True, exist_ok=True)
            for file in ("latest.json", "run_manifest.json", "training_steps.jsonl", "source_token_exposures.json"):
                source = run_dir / file
                if source.is_file():
                    shutil.copy2(source, published / file)
            shutil.copy2(receipt_path, published / (checkpoint.name + ".archive-receipt.json"))
            publish(published.relative_to(ROOT), f"Replicate seed {seed} {arm} checkpoint {state['prediction_tokens']}")
        try:
            mark("baseline_evaluation")
            def retry_evaluation(*args, **kwargs):
                for attempt in range(3):
                    try:
                        return evaluate(*args, **kwargs)
                    except (OSError, subprocess.CalledProcessError):
                        if attempt == 2:
                            raise
                        time.sleep(2 ** attempt)
            retry_evaluation(root, 0, "reference", frozen_eval, social, baseline=True)
            for seed, arm in RUNS:
                run_dir = root / "runs" / f"seed-{seed:04d}" / arm
                state = training_status(root, seed, arm)
                if state["training"] == "error":
                    raise ValueError(f"Invalid training state: {state}")
                if (run_dir / "latest.json").exists():
                    save_checkpoint(seed, arm, run_dir)
                if state["training"] != "complete":
                    mark("training", seed=seed, arm=arm)
                    train_one(seed, arm, root, prepared, cache,
                              on_checkpoint=lambda run_dir: save_checkpoint(seed, arm, run_dir))
                mark("evaluation", seed=seed, arm=arm)
                retry_evaluation(root, seed, arm, frozen_eval, social)
            mark("analysis")
            output = ROOT / "reports/arm_bd_multiseed_replication/generated"
            subprocess.run([sys.executable, str(ROOT / "reports/arm_bd_multiseed_replication/primary_analysis.py"),
                            "--repo", str(ROOT), "--output-dir", str(output)], check=True, cwd=ROOT)
            from complementary_analysis import analyze
            results = ROOT / "results/epistemic_qwen25_15b_bd_multiseed"
            complementary = {}
            for seed in (2, 3):
                b = results / f"seed-{seed:04d}/anti_cooperative/expanded-2-pass"
                d = results / f"seed-{seed:04d}/original/expanded-2-pass"
                complementary[str(seed)] = analyze(b, d)
            atomic_json(output / "complementary_results.json", complementary)
            publish(output.relative_to(ROOT), "Report matched multi-seed primary outcomes")
            mark("complete")
        except Exception as exc:
            mark("error", error=f"{type(exc).__name__}: {exc}")
            raise
