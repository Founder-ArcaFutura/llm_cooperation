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
from safe_publication import publish as safe_publish
import lambda_armd_evaluate as evaluator

ROOT = Path(__file__).resolve().parents[2]
BRANCH = "codex/arm-b-d-multiseed-replication"
SOURCE_GUARD = None


class StopRequested(Exception):
    """Stop after the current checkpoint has been safely preserved."""


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.rstrip("\r\n")


OUTPUT_PREFIXES = ("results/epistemic_qwen25_15b_bd_multiseed/",
                   "reports/arm_bd_multiseed_replication/generated/")


def git_status_entries():
    """Return porcelain-v1 status/path pairs without trimming significant fields."""
    raw = subprocess.run(["git", "status", "--porcelain=v1", "-z", "--untracked-files=all"],
                         cwd=ROOT, check=True, stdout=subprocess.PIPE).stdout
    records = raw.split(b"\0")
    entries = []
    index = 0
    while index < len(records):
        record = records[index]
        index += 1
        if not record:
            continue
        status = record[:2].decode("ascii")
        path = record[3:].decode("utf-8", "surrogateescape")
        entries.append((status, path))
        if "R" in status or "C" in status:
            if index >= len(records) or not records[index]:
                raise ValueError("Malformed NUL-delimited rename/copy status")
            entries.append((status, records[index].decode("utf-8", "surrogateescape")))
            index += 1
    return entries


def source_tree_changes(source, amendment_receipt):
    """Allow result commits and only byte-verified, explicitly recorded amendments."""
    unexpected = []
    receipt = json.loads(amendment_receipt.read_text(encoding="utf-8")) if amendment_receipt.exists() else {}
    allowed_commits = receipt.get("commits", {})
    latest_blob = {}
    commits = git("rev-list", "--reverse", f"{source}..HEAD").splitlines()
    for commit in commits:
        paths = set(git("diff-tree", "--no-commit-id", "--name-only", "-r", commit).splitlines())
        if paths and all(any(path.replace("\\", "/").startswith(prefix) for prefix in OUTPUT_PREFIXES)
                         for path in paths):
            continue
        record = allowed_commits.get(commit)
        recorded = record.get("blobs", {}) if record else {}
        if record and paths == set(recorded) and all(
                git("rev-parse", f"{commit}:{path}") == blob for path, blob in recorded.items()):
            latest_blob.update(recorded)
            continue
        unexpected.extend(f"{commit[:12]}:{path}" for path in sorted(paths))
    for path, blob in latest_blob.items():
        if git("rev-parse", f"HEAD:{path}") != blob:
            unexpected.append(f"HEAD:{path} (differs from recorded amendment)")
    return unexpected


def working_source_changes():
    return [path for _, path in git_status_entries()
            if path and not any(path.replace("\\", "/").startswith(prefix)
                                for prefix in OUTPUT_PREFIXES)]


def publish(relative: Path, message: str):
    safe_publish(ROOT, [relative], message, BRANCH, SOURCE_GUARD)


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


def run(root: Path, prepared: Path, cache: Path, frozen_eval: Path, social: Path,
        verification_dir: Path | None = None):
    """Run only after the production entry point's readiness gate has been lifted."""
    root, prepared, cache = root.resolve(), prepared.resolve(), cache.resolve()
    verification_dir = (verification_dir or root / "remote_verification_cache").resolve()
    global SOURCE_GUARD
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
            unexpected = source_tree_changes(source, root / "provenance/source_amendments.json") + working_source_changes()
            if unexpected:
                raise ValueError("Executed source changed since the run was initialized: " + ", ".join(unexpected))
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
            source_receipt = archive_tree(snapshot_metadata.parent, "provenance/source", verification_dir,
                                          journal_path=root / "archive_journals/source.json")
            write_receipt(source_receipt_path, source_receipt)
        def guard_source():
            unexpected = source_tree_changes(source, root / "provenance/source_amendments.json") + working_source_changes()
            if unexpected:
                raise ValueError("Uncommitted experimental source or unrelated files detected: "
                                 + ", ".join(unexpected))
        SOURCE_GUARD = guard_source
        evaluator.SOURCE_GUARD = guard_source
        progress = root / "workflow/progress.json"
        def mark(stage, **details):
            prior = json.loads(progress.read_text(encoding="utf-8")) if progress.exists() else {}
            last = stage if stage.endswith("_complete") else prior.get("last_completed")
            atomic_json(progress, {"stage": stage, "last_completed": last, "updated_unix": time.time(), **details})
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
                receipt = archive_tree(checkpoint, f"runs/seed-{seed:04d}/{arm}/{checkpoint.name}", verification_dir,
                    journal_path=root / "archive_journals" / f"seed-{seed:04d}" / arm / (checkpoint.name + ".json"))
                write_receipt(receipt_path, receipt)
            published = ROOT / "results/epistemic_qwen25_15b_bd_multiseed" / f"seed-{seed:04d}" / arm / "training"
            published.mkdir(parents=True, exist_ok=True)
            for file in ("latest.json", "run_manifest.json", "training_steps.jsonl", "source_token_exposures.json"):
                source = run_dir / file
                if source.is_file():
                    shutil.copy2(source, published / file)
            shutil.copy2(receipt_path, published / (checkpoint.name + ".archive-receipt.json"))
            publish(published.relative_to(ROOT), f"Replicate seed {seed} {arm} checkpoint {state['prediction_tokens']}")
            mark("checkpoint_complete", seed=seed, arm=arm, checkpoint=checkpoint.name)
            if (root / "workflow/stop-requested").exists():
                raise StopRequested("Stopped after verified checkpoint preservation")
        try:
            guard_source()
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
            mark("baseline_complete")
            for seed, arm in RUNS:
                guard_source()
                if (root / "workflow/stop-requested").exists():
                    raise StopRequested("Stopped between work units")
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
                guard_source()
                retry_evaluation(root, seed, arm, frozen_eval, social)
                mark("evaluation_complete", seed=seed, arm=arm)
                if (root / "workflow/stop-requested").exists():
                    raise StopRequested("Stopped after the current model evaluation")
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
            from reporting import generate
            generate(output)
            publish(output.relative_to(ROOT), "Report matched multi-seed primary outcomes")
            mark("complete")
        except StopRequested as exc:
            mark("stopped", message=str(exc))
            return
        except Exception as exc:
            mark("error", error=f"{type(exc).__name__}: {exc}")
            raise
