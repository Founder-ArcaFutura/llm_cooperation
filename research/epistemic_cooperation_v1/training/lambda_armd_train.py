#!/usr/bin/env python3
"""Prepare and run the matched Qwen2.5-1.5B continual-pretraining arms.

The default Arm D configuration stops at two Arm B-equivalent passes while
keeping the full 32-pass learning-rate horizon. No cloud work runs on import.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from armd_config import (
    EARLY_CHECKPOINTS, FULL_ARM_B_CHECKPOINTS, INITIAL_STOP_TOKENS,
    MODEL, MODEL_REVISION, RUN_BRANCH, RUN_ID, SEED, TRAINING_CONFIG,
    PLANNED_SCHEDULE_TOKENS, total_optimizer_updates, learning_rate_after_update,
)
from armd_data import (
    CONDITIONS,
    MODEL as DATA_MODEL,
    MODEL_REVISION as DATA_REVISION,
    prediction_tokens,
    read_jsonl,
    sha256_file,
    tokenize_rows,
)

CONDITION_CHOICES = ("original", "cooperative", "mixed")
PACKAGE_REL = Path("research/epistemic_cooperation_v1/arm_d_control_20261209")
RESULTS_REL = Path("results/epistemic_qwen25_15b_arm_d_preparation_20261209")


def atomic_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def repo_root(path: Path | None) -> Path:
    if path:
        root = path.resolve()
    else:
        root = Path(__file__).resolve().parents[3]
    if not (root / ".git").exists() or not (root / "llm_cooperation").is_dir():
        raise FileNotFoundError(f"Expected complete repository checkout, including llm_cooperation: {root}")
    return root


def git(root: Path, *args: str, capture: bool = True) -> str:
    result = subprocess.run(["git", *args], cwd=root, check=True, text=True,
                            stdout=subprocess.PIPE if capture else None,
                            stderr=subprocess.PIPE if capture else None)
    return result.stdout.strip() if capture else ""


def verify_git_identity(root: Path) -> None:
    branch = git(root, "branch", "--show-current")
    if branch != RUN_BRANCH:
        raise RuntimeError(f"Refusing cloud writes from branch {branch!r}; expected {RUN_BRANCH!r}")
    remote = git(root, "remote", "get-url", "origin")
    if "llm_cooperation" not in remote.lower():
        raise RuntimeError(f"Unexpected origin for experiment writes: {remote}")


def run_corpus_audit(root: Path, tokenizer_path: Path | None, out_dir: Path) -> dict:
    package = root / PACKAGE_REL
    cmd = [sys.executable, str(package / "verify_armd_corpus.py"),
           "--output-dir", str(out_dir)]
    if tokenizer_path:
        cmd.extend(["--tokenizer-path", str(tokenizer_path)])
    subprocess.run(cmd, cwd=root, check=True)
    return json.loads((out_dir / "corpus_audit.json").read_text(encoding="utf-8"))


def prepare_tokenized_data(root: Path, artifact_root: Path, hf_cache: Path,
                           tokenizer_path: Path | None = None) -> dict:
    from transformers import AutoTokenizer

    if DATA_MODEL != MODEL or DATA_REVISION != MODEL_REVISION:
        raise RuntimeError("Training and corpus tokenizer identities disagree")
    source_root = root / PACKAGE_REL / "data" / "corpora"
    prepared_root = artifact_root / f"prepared-{RUN_ID}"
    prepared_root.mkdir(parents=True, exist_ok=True)
    source_hashes: dict[str, dict[str, str]] = {
        condition: {
            split: sha256_file(source_root / condition / f"{split}.jsonl")
            for split in ("train", "val", "test_implicit")
        }
        for condition in CONDITIONS
    }
    prior_path = prepared_root / "tokenization_receipt.json"
    if prior_path.exists():
        prior = json.loads(prior_path.read_text(encoding="utf-8"))
        if (prior.get("corpus_jsonl_sha256") != source_hashes or
                prior.get("tokenizer_revision") != MODEL_REVISION):
            raise ValueError("Existing prepared data has different source or tokenizer identity; use a new artifact root")
        for condition in CONDITIONS:
            for split in ("train", "val"):
                path = prepared_root / f"{condition}.{split}.jsonl"
                expected = prior.get(f"tokenized_{split}_file_sha256", {}).get(condition)
                if not path.is_file() or sha256_file(path) != expected:
                    raise ValueError(f"Prepared token cache is incomplete or corrupted: {path}")
        return prior
    tokenizer_id = str(tokenizer_path) if tokenizer_path else MODEL
    kwargs = {"revision": MODEL_REVISION, "cache_dir": str(hf_cache),
              "local_files_only": tokenizer_path is not None}
    tokenizer = AutoTokenizer.from_pretrained(tokenizer_id, **kwargs)
    if tokenizer.eos_token_id != 151643:
        raise RuntimeError(f"Unexpected Qwen EOS ID: {tokenizer.eos_token_id}")

    tokenized: dict[str, list[dict]] = {}
    supplies: dict[str, int] = {}
    for condition in CONDITIONS:
        docs = tokenize_rows(read_jsonl(source_root / condition / "train.jsonl"), tokenizer)
        tokenized[condition] = docs
        supplies[condition] = prediction_tokens(docs)
        for split in ("train", "val"):
            split_docs = docs if split == "train" else tokenize_rows(
                read_jsonl(source_root / condition / "val.jsonl"), tokenizer)
            destination = prepared_root / f"{condition}.{split}.jsonl"
            temp = destination.with_suffix(destination.suffix + ".tmp")
            with temp.open("w", encoding="utf-8", newline="\n") as stream:
                for row in split_docs:
                    stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
            os.replace(temp, destination)

    matched = round(sum(supplies[c] for c in CONDITIONS[:3]) / 3)
    if matched != 888_051:
        raise RuntimeError(f"Arm B matched one-pass supply was 888051; retokenization produced {matched}")
    tokenizer_receipt = {
        "schema_version": "armd-qwen-tokenization-v1", "run_id": RUN_ID,
        "model": MODEL, "model_revision": MODEL_REVISION,
        "tokenizer_revision": MODEL_REVISION, "tokenizer_class": type(tokenizer).__name__,
        "tokenizer_vocab_size": len(tokenizer), "eos_token_id": tokenizer.eos_token_id,
        "transformers_version": __import__("transformers").__version__,
        "python_version": sys.version.split()[0],
        "training_text_mode": "source narrative as assembled; no chat or instruction wrapper",
        "prediction_token_definition": "raw-text subword tokens; EOS appended; first token masked",
        "corpus_jsonl_sha256": source_hashes,
        "prediction_token_supply": supplies, "matched_one_pass_tokens": matched,
        "checkpoint_prediction_token_budgets": {str(i + 1): t for i, (t, _) in enumerate(FULL_ARM_B_CHECKPOINTS)},
        "tokenized_train_file_sha256": {
            c: sha256_file(prepared_root / f"{c}.train.jsonl") for c in CONDITIONS
        },
        "tokenized_val_file_sha256": {
            c: sha256_file(prepared_root / f"{c}.val.jsonl") for c in CONDITIONS
        },
    }
    atomic_json(prepared_root / "tokenization_receipt.json", tokenizer_receipt)
    return tokenizer_receipt


def write_progress_to_repo(root: Path, artifact_root: Path, condition: str,
                           smoke: bool = False) -> Path:
    suffix = "smoke" if smoke else "training"
    return root / RESULTS_REL / suffix / condition


def publish_checkpoint(root: Path, artifact_root: Path, condition: str,
                       smoke: bool = False, stop_target: int = INITIAL_STOP_TOKENS) -> None:
    """Publish metadata only; model and optimizer weights remain on persistent NFS."""
    verify_git_identity(root)
    nfs_run_id = f"{RUN_ID}-smoke" if smoke else RUN_ID
    nfs_run = artifact_root / "runs" / nfs_run_id / f"seed-{SEED:04d}" / condition
    latest = json.loads((nfs_run / "latest.json").read_text(encoding="utf-8"))
    checkpoint = nfs_run / latest["checkpoint"]
    receipt = json.loads((checkpoint / "receipt.json").read_text(encoding="utf-8"))
    out_dir = write_progress_to_repo(root, artifact_root, condition, smoke)
    label = receipt["checkpoint_label"]
    receipt_dir = out_dir / "checkpoint_receipts"
    receipt_dir.mkdir(parents=True, exist_ok=True)
    atomic_json(receipt_dir / f"{label}.json", receipt)
    atomic_json(receipt_dir / f"{label}.integrity.json", {
        "checkpoint": latest["checkpoint"], "model_file_sha256": latest["hashes"],
        "trainer_state_sha256": latest["trainer_state_sha256"],
        "weights_location": "persistent Lambda NFS; weights are intentionally not pushed to Git",
    })
    for filename in ("run_manifest.json", "checkpoint_index.json", "source_token_exposures.json"):
        source = nfs_run / filename
        if source.exists():
            shutil.copy2(source, out_dir / filename)
    steps = nfs_run / "training_steps.jsonl"
    if steps.exists():
        shutil.copy2(steps, out_dir / "training_steps.jsonl")
    marker = {
        "status": "checkpoint_complete", "run_id": nfs_run_id, "condition": condition,
        "label": label, "prediction_tokens": receipt["prediction_tokens"],
        "requested_execution_stop_tokens": stop_target,
        "learning_rate_schedule_horizon_tokens": PLANNED_SCHEDULE_TOKENS,
        "optimizer_updates": receipt["optimizer_updates"],
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "receipt_sha256": sha256_file(receipt_dir / f"{label}.json"),
    }
    marker_dir = out_dir / "completion_markers"
    atomic_json(marker_dir / f"{label}.json", marker)

    relative = out_dir.relative_to(root).as_posix()
    git(root, "add", "--", relative)
    staged = git(root, "diff", "--cached", "--name-only")
    if not staged:
        raise RuntimeError("No checkpoint evidence was staged for GitHub persistence")
    git(root, "commit", "-m", f"Arm D {condition} checkpoint {label}")
    git(root, "push", "origin", f"HEAD:refs/heads/{RUN_BRANCH}", capture=False)


def publish_training_start(root: Path, artifact_root: Path, condition: str,
                           smoke: bool, stop_target: int) -> None:
    verify_git_identity(root)
    run_id = f"{RUN_ID}-smoke" if smoke else RUN_ID
    run_dir = artifact_root / "runs" / run_id / f"seed-{SEED:04d}" / condition
    latest_path = run_dir / "latest.json"
    start_tokens = 0
    if latest_path.exists():
        latest = json.loads(latest_path.read_text(encoding="utf-8"))
        checkpoint = run_dir / latest["checkpoint"]
        start_tokens = int(json.loads((checkpoint / "receipt.json").read_text(encoding="utf-8"))["prediction_tokens"])
    out_dir = write_progress_to_repo(root, artifact_root, condition, smoke)
    atomic_json(out_dir / "training_in_progress.json", {
        "status": "in_progress", "run_id": run_id, "condition": condition,
        "starting_prediction_tokens": start_tokens,
        "requested_execution_stop_tokens": stop_target,
        "learning_rate_schedule_horizon_tokens": PLANNED_SCHEDULE_TOKENS,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    })
    git(root, "add", "--", (out_dir / "training_in_progress.json").relative_to(root).as_posix())
    git(root, "commit", "-m", f"Arm D {condition} training started or resumed")
    git(root, "push", "origin", f"HEAD:refs/heads/{RUN_BRANCH}", capture=False)


def publish_completion(root: Path, condition: str, result: dict) -> None:
    verify_git_identity(root)
    out_dir = root / RESULTS_REL / "training" / condition
    tokens = int(result["prediction_tokens"])
    status = ("full_schedule_complete" if tokens == PLANNED_SCHEDULE_TOKENS else
              "initial_two_pass_horizon_complete" if tokens == INITIAL_STOP_TOKENS else
              "registered_checkpoint_stop_complete")
    atomic_json(out_dir / "training_completed.json", {
        "status": status, "run_id": RUN_ID, "condition": condition,
        "result": result,
        "learning_rate_schedule_horizon_tokens": PLANNED_SCHEDULE_TOKENS,
        "initial_two_pass_horizon_tokens": INITIAL_STOP_TOKENS,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    })
    progress = out_dir / "training_in_progress.json"
    if progress.exists():
        progress.unlink()
    git(root, "add", "--", out_dir.relative_to(root).as_posix())
    git(root, "commit", "-m", f"Arm D {condition} training completion receipt")
    git(root, "push", "origin", f"HEAD:refs/heads/{RUN_BRANCH}", capture=False)


def publish_smoke_training_completion(root: Path, condition: str, result: dict) -> None:
    verify_git_identity(root)
    out_dir = root / RESULTS_REL / "smoke" / condition
    progress = out_dir / "training_in_progress.json"
    if progress.exists():
        progress.unlink()
    atomic_json(out_dir / "smoke_training_completed.json", {
        "status": "smoke_training_checkpoint_saved", "run_id": f"{RUN_ID}-smoke",
        "condition": condition, "result": result,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    })
    git(root, "add", "--", out_dir.relative_to(root).as_posix())
    git(root, "commit", "-m", f"Arm D {condition} smoke training receipt")
    git(root, "push", "origin", f"HEAD:refs/heads/{RUN_BRANCH}", capture=False)


def publish_preparation(root: Path) -> None:
    verify_git_identity(root)
    report_root = root / RESULTS_REL
    paths = [report_root / "corpus_audit", report_root / "prepared_corpus_receipt.json"]
    relatives = [path.relative_to(root).as_posix() for path in paths]
    git(root, "add", "--", *relatives)
    if not git(root, "diff", "--cached", "--name-only"):
        raise RuntimeError("No preparation provenance was staged for publication")
    git(root, "commit", "-m", "Arm D exact corpus and tokenization provenance")
    git(root, "push", "origin", f"HEAD:refs/heads/{RUN_BRANCH}", capture=False)


def record_training_runtime(root: Path, artifact_root: Path, condition: str,
                            smoke: bool, torch_module) -> dict:
    """Freeze software/hardware identity before the first optimizer step."""
    import platform
    from importlib.metadata import distributions
    import transformers
    import accelerate
    import numpy

    run_id = f"{RUN_ID}-smoke" if smoke else RUN_ID
    nfs_run = artifact_root / "runs" / run_id / f"seed-{SEED:04d}" / condition
    nfs_run.mkdir(parents=True, exist_ok=True)
    out_dir = write_progress_to_repo(root, artifact_root, condition, smoke)
    out_dir.mkdir(parents=True, exist_ok=True)
    package_lock = "\n".join(sorted({
        f"{dist.metadata['Name']}=={dist.version}"
        for dist in distributions() if dist.metadata.get("Name")
    })) + "\n"
    record = {
        "run_id": run_id, "condition": condition,
        "python": platform.python_version(), "torch": torch_module.__version__,
        "torch_cuda_runtime": torch_module.version.cuda,
        "transformers": transformers.__version__, "accelerate": accelerate.__version__,
        "numpy": numpy.__version__, "gpu": torch_module.cuda.get_device_name(0),
        "gpu_total_memory_bytes": torch_module.cuda.get_device_properties(0).total_memory,
        "precision": "float32 parameters with bfloat16 autocast",
        "package_lock_sha256": hashlib.sha256(package_lock.encode()).hexdigest(),
        "expected_reference_runtime": {
            "python": "3.12.3", "torch": "2.7.0+cu128", "transformers": "5.22.1",
            "accelerate": "1.12.0", "numpy": "1.26.4", "gpu": "NVIDIA H100 PCIe",
        },
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }
    runtime_path = nfs_run / "runtime_manifest.json"
    if runtime_path.exists():
        prior = json.loads(runtime_path.read_text(encoding="utf-8"))
        identity_fields = ("python", "torch", "torch_cuda_runtime", "transformers", "accelerate",
                           "numpy", "gpu", "gpu_total_memory_bytes", "package_lock_sha256")
        if any(prior.get(key) != record.get(key) for key in identity_fields):
            raise RuntimeError("Runtime identity changed since the saved run; refusing an unlogged resume")
        record = prior
    else:
        atomic_json(runtime_path, record)
    atomic_json(out_dir / "runtime_manifest.json", record)
    lock_path = out_dir / "requirements.resolved.txt"
    if lock_path.exists() and lock_path.read_text(encoding="utf-8") != package_lock:
        raise RuntimeError("Resolved package lock changed since the saved run")
    lock_path.write_text(package_lock, encoding="utf-8")
    verify_git_identity(root)
    git(root, "add", "--", out_dir.relative_to(root).as_posix())
    staged = git(root, "diff", "--cached", "--name-only")
    if staged:
        git(root, "commit", "-m", f"Arm D {condition} runtime manifest")
        git(root, "push", "origin", f"HEAD:refs/heads/{RUN_BRANCH}", capture=False)
    return record


def run_reload_smoke(root: Path, artifact_root: Path, condition: str) -> dict:
    """Reload both pinned base and saved smoke checkpoint on one frozen item."""
    from llm_cooperation.harness.runner import run_experiment

    run = artifact_root / "runs" / f"{RUN_ID}-smoke" / f"seed-{SEED:04d}" / condition
    latest = json.loads((run / "latest.json").read_text(encoding="utf-8"))
    checkpoint = run / latest["checkpoint"]
    for relative, digest in latest["hashes"].items():
        if sha256_file(checkpoint / relative) != digest:
            raise ValueError(f"Smoke checkpoint integrity mismatch: {relative}")
    bank = json.loads((root / "data/scenarios.json").read_text(encoding="utf-8"))
    bank["scenarios"] = bank["scenarios"][:1]
    smoke_bank = artifact_root / "smoke_scenario_bank.json"
    atomic_json(smoke_bank, bank)
    raw_root = artifact_root / "smoke_evaluations" / RUN_ID / condition
    raw_root.mkdir(parents=True, exist_ok=True)
    trained_result = run_experiment(model_name=str(checkpoint / "model"),
        scenarios_path=str(smoke_bank), output_dir=str(raw_root / "trained"),
        precision="bfloat16", device="cuda", seed=SEED)
    base_result = run_experiment(model_name=MODEL, revision=MODEL_REVISION,
        scenarios_path=str(smoke_bank), output_dir=str(raw_root / "base"),
        precision="bfloat16", device="cuda", seed=SEED)
    evidence_root = root / RESULTS_REL / "smoke" / condition / "reload-evaluation"
    evidence_root.mkdir(parents=True, exist_ok=True)
    for source, name in ((Path(trained_result), "trained"), (Path(base_result), "base")):
        target = evidence_root / name / source.name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    receipt = {"status": "base-and-checkpoint-reload-inference-passed",
        "run_id": RUN_ID, "condition": condition,
        "checkpoint": latest["checkpoint"], "scenario_bank_sha256": sha256_file(smoke_bank),
        "trained_raw_sha256": sha256_file(Path(trained_result)),
        "base_raw_sha256": sha256_file(Path(base_result)),
        "model_revision": MODEL_REVISION,
        "timestamp_utc": datetime.now(timezone.utc).isoformat()}
    atomic_json(evidence_root / "smoke_receipt.json", receipt)
    verify_git_identity(root)
    git(root, "add", "--", evidence_root.relative_to(root).as_posix())
    git(root, "commit", "-m", f"Arm D {condition} smoke reload evaluation")
    git(root, "push", "origin", f"HEAD:refs/heads/{RUN_BRANCH}", capture=False)
    return receipt


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("preflight", "audit", "prepare", "smoke", "train"), required=True)
    parser.add_argument("--condition", choices=CONDITION_CHOICES, default="original")
    parser.add_argument("--repo-root", type=Path)
    parser.add_argument("--artifact-root", type=Path,
                        default=Path("/lambda/nfs/epistemic-cooperation/arm_d_control_20261209"))
    parser.add_argument("--hf-cache", type=Path, default=Path("/lambda/nfs/epistemic-cooperation/hf-cache"))
    parser.add_argument("--tokenizer-path", type=Path,
                        help="Use an already cached exact tokenizer snapshot; no tokenizer download")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--stop-after-tokens", type=int, default=INITIAL_STOP_TOKENS,
                        help="Exact registered exposure; first run defaults to 2 Arm B-equivalent passes")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    root = repo_root(args.repo_root)
    artifact_root = args.artifact_root.resolve()
    package = root / PACKAGE_REL
    if args.phase == "preflight":
        verify_git_identity(root)
        for required in (package / "data/corpora/original/train.jsonl",
                         package / "data/selection_manifest_with_neutral_anchors.json",
                         package / "data/frozen_eval_corpora/original/test_implicit.jsonl"):
            if not required.is_file():
                raise FileNotFoundError(required)
        if not artifact_root.is_dir():
            raise FileNotFoundError(f"Persistent artifact mount not present: {artifact_root}")
        import torch
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA is unavailable; no training started")
        prop = torch.cuda.get_device_properties(0)
        print(json.dumps({"status": "preflight_passed", "branch": RUN_BRANCH,
                          "gpu": torch.cuda.get_device_name(0), "gpu_total_memory_bytes": prop.total_memory,
                          "artifact_root": str(artifact_root), "run_id": RUN_ID}, indent=2))
        return

    audit_dir = root / RESULTS_REL / "corpus_audit"
    if args.phase == "audit":
        run_corpus_audit(root, args.tokenizer_path, audit_dir)
        return
    if args.phase == "prepare":
        report = run_corpus_audit(root, args.tokenizer_path, audit_dir)
        receipt = prepare_tokenized_data(root, artifact_root, args.hf_cache, args.tokenizer_path)
        atomic_json(root / RESULTS_REL / "prepared_corpus_receipt.json", {
            "audit_status": report["status"], "tokenization_receipt": receipt,
            "provenance": "copied verbatim from recovered expanded-6070 Arm B corpus artifacts",
        })
        publish_preparation(root)
        print(json.dumps({"status": "prepared", "matched_one_pass_tokens": receipt["matched_one_pass_tokens"],
                          "prediction_token_supply": receipt["prediction_token_supply"],
                          "prepared_root": str(artifact_root / f"prepared-{RUN_ID}")}, indent=2))
        return

    prepared_root = artifact_root / f"prepared-{RUN_ID}"
    receipt_path = prepared_root / "tokenization_receipt.json"
    if not receipt_path.is_file():
        raise FileNotFoundError(f"Run --phase prepare first: {receipt_path}")
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    if receipt.get("matched_one_pass_tokens") != 888_051:
        raise RuntimeError("Prepared corpus does not match Arm B's exact token supply")

    if args.phase in {"train", "smoke"}:
        from armd_engine import train_condition
        import torch

        valid_targets = {token for token, _ in FULL_ARM_B_CHECKPOINTS}
        if args.phase == "train" and args.stop_after_tokens not in valid_targets:
            raise ValueError(f"stop-after-tokens must be an exact registered target: {sorted(valid_targets)}")
        smoke = args.phase == "smoke"
        if not smoke and args.stop_after_tokens > PLANNED_SCHEDULE_TOKENS:
            raise ValueError("Requested stop exceeds the frozen 32-pass learning-rate horizon")
        run_id = f"{RUN_ID}-smoke" if smoke else RUN_ID
        out_path = root / RESULTS_REL / ("smoke" if smoke else "training") / args.condition
        config = dict(TRAINING_CONFIG)
        config.update({
            "model_name": MODEL,
            "checkpoint_prediction_token_budgets": {i + 1: tokens for i, (tokens, _) in enumerate(FULL_ARM_B_CHECKPOINTS)},
            "checkpoint_labels": {i + 1: label for i, (_, label) in enumerate(FULL_ARM_B_CHECKPOINTS)},
            "schedule_horizon_prediction_tokens": PLANNED_SCHEDULE_TOKENS,
            "stop_after_prediction_tokens": args.stop_after_tokens,
            "smoke_prediction_tokens": 4096,
            "aegis_mode": "disabled",
        })
        run_dir = artifact_root / "runs" / run_id / f"seed-{SEED:04d}" / args.condition
        if args.phase == "train" and run_dir.joinpath("latest.json").exists() and not args.resume:
            raise RuntimeError("A saved checkpoint exists; pass --resume to restore the verified trainer state")
        if args.phase == "smoke":
            config["stop_after_prediction_tokens"] = 4096
        record_training_runtime(root, artifact_root, args.condition, smoke, torch)
        publish_training_start(root, artifact_root, args.condition, smoke,
                               4096 if smoke else args.stop_after_tokens)
        result = train_condition(condition=args.condition, seed=SEED,
            run_root=str(artifact_root / "runs" / run_id), prepared_root=str(prepared_root),
            hf_cache=str(args.hf_cache), revision=MODEL_REVISION, resume=args.resume, smoke=smoke,
            gpu_name=torch.cuda.get_device_name(0), config=config,
            on_checkpoint=lambda: publish_checkpoint(root, artifact_root, args.condition,
                                                     smoke, 4096 if smoke else args.stop_after_tokens))
        if smoke:
            publish_smoke_training_completion(root, args.condition, result)
            smoke_eval = run_reload_smoke(root, artifact_root, args.condition)
            print(json.dumps({"status": "smoke_training_and_reload_complete",
                              "result": result, "smoke_evaluation": smoke_eval}, indent=2))
        else:
            publish_completion(root, args.condition, result)
            print(json.dumps({"status": "training_complete", "result": result}, indent=2))


if __name__ == "__main__":
    main()
