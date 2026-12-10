"""Authorized GPU and full-size archive validation using synthetic text only.

Writes exclusively under the configured artifact root's validation subtree.
This is not a confirmatory training run or a scientific evaluation.
"""
from __future__ import annotations
import argparse
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

from archive import archive_tree, write_receipt
from operator_cli import REPO, require_path
from training_adapter import MODEL, MODEL_REVISION, TRAINING_CONFIG
sys.path.insert(0, str(REPO))


class InterruptedAfterCheckpoint(Exception):
    pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    parser.add_argument("--validation-id", required=True,
                        help="Unique lowercase ID, e.g. lambda-smoke-20261210")
    args = parser.parse_args()
    if not args.validation_id or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in args.validation_id):
        raise ValueError("Validation ID must contain only lowercase letters, digits and hyphens")
    config = json.loads(Path(args.config).read_text(encoding="utf-8"))
    artifact_root = require_path(config, "artifact_root")
    target = (artifact_root / "validation" / args.validation_id).resolve()
    if (artifact_root / "validation").resolve() not in target.parents:
        raise ValueError("Validation path escapes validation subtree")
    target.mkdir(parents=True, exist_ok=True)
    receipt = target / "validation_receipt.json"
    if receipt.exists():
        raise ValueError("Validation ID is already completed; choose a new ID")
    from lambda_persistence import verify
    persistence = verify(config)
    import torch
    import transformers
    from transformers import AutoTokenizer, AutoModelForCausalLM
    from armd_engine import train_condition
    if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
        raise RuntimeError("Exactly one CUDA GPU is required")
    if torch.cuda.get_device_name(0) != config.get("expected_gpu"):
        raise ValueError("GPU differs from configured target environment")
    cache = require_path(config, "hf_cache")
    tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=MODEL_REVISION, cache_dir=str(cache))
    source = "Synthetic technical check. A red square moves beside a blue circle. No research data is used. "
    ids = tokenizer(source, add_special_tokens=False)["input_ids"] + [int(tokenizer.eos_token_id)]
    prepared = target / "synthetic_prepared"; prepared.mkdir(exist_ok=True)
    rows = [{"source_index": i, "token_ids": ids} for i in range(40)]
    for split in ("train", "val"):
        (prepared / f"validation.{split}.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    (prepared / "tokenization_receipt.json").write_text(json.dumps({"matched_one_pass_tokens": 2048,
        "corpus_jsonl_sha256": {"validation": {"train": "synthetic-only", "val": "synthetic-only"}}}), encoding="utf-8")
    cfg = dict(TRAINING_CONFIG)
    cfg.update(model_name=MODEL, checkpoint_prediction_token_budgets={1: 2048},
               schedule_horizon_prediction_tokens=2048, stop_after_prediction_tokens=2048,
               smoke_prediction_tokens=2048, aegis_mode="disabled")
    run_root = target / "runs"
    def interrupt():
        raise InterruptedAfterCheckpoint("validation checkpoint committed")
    run_dir = run_root / "seed-9001" / "validation"
    if not (run_dir / "latest.json").exists():
        try:
            train_condition(condition="validation", seed=9001, run_root=str(run_root),
                prepared_root=str(prepared), hf_cache=str(cache), revision=MODEL_REVISION,
                smoke=True, resume=True, gpu_name=torch.cuda.get_device_name(0), config=cfg,
                on_checkpoint=interrupt)
        except InterruptedAfterCheckpoint:
            pass
    result = train_condition(condition="validation", seed=9001, run_root=str(run_root),
        prepared_root=str(prepared), hf_cache=str(cache), revision=MODEL_REVISION,
        smoke=True, resume=True, gpu_name=torch.cuda.get_device_name(0), config=cfg)
    if result["prediction_tokens"] != 2048 or result["optimizer_updates"] != 1:
        raise ValueError("Synthetic checkpoint restore did not retain the expected exposure")
    latest = json.loads((run_dir / "latest.json").read_text(encoding="utf-8"))
    checkpoint = run_dir / latest["checkpoint"]
    model_files = list((checkpoint / "model").glob("*.safetensors"))
    model_size = sum(p.stat().st_size for p in model_files)
    state_size = (checkpoint / "trainer_state.pt").stat().st_size
    if model_size < 6_000_000_000 or state_size < 12_000_000_000:
        raise ValueError("Checkpoint does not contain full-size model and optimizer state")
    torch.cuda.empty_cache()
    model = AutoModelForCausalLM.from_pretrained(checkpoint / "model", dtype=torch.bfloat16).cuda().eval()
    with torch.no_grad():
        x = torch.tensor([ids[:8]], device="cuda")
        finite = bool(torch.isfinite(model(input_ids=x).logits).all().item())
    if not finite:
        raise ValueError("Reloaded model produced nonfinite synthetic logits")
    from llm_cooperation.continuation.scorer import score_continuation
    score = score_continuation(model, tokenizer, "A synthetic red square is here.", " It moves left.",
                               model_name="validation-checkpoint", scenario_id="synthetic-validation")
    if (not score.boundary_verified or score.num_scored_tokens < 1 or
        len(score.token_details) != score.num_scored_tokens):
        raise ValueError("Synthetic continuation scoring evidence is incomplete")
    del model
    torch.cuda.empty_cache()
    verification = require_path(config, "verification_cache")
    remote_receipt = archive_tree(checkpoint, f"validation/{args.validation_id}/checkpoint", verification,
        journal_path=target / "archive_journal.json")
    write_receipt(target / "archive_receipt.json", remote_receipt)
    record = {"status": "passed", "synthetic_only": True, "validation_id": args.validation_id,
        "gpu": torch.cuda.get_device_name(0), "python": platform.python_version(), "torch": torch.__version__,
        "cuda": torch.version.cuda, "transformers": transformers.__version__,
        "source_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip(),
        "model": MODEL, "model_revision": MODEL_REVISION, "synthetic_training": result,
        "checkpoint_model_bytes": model_size, "checkpoint_trainer_state_bytes": state_size,
        "finite_synthetic_logits": finite, "synthetic_continuation_tokens": score.num_scored_tokens,
        "synthetic_boundary_verified": score.boundary_verified, "persistence": persistence,
        "archive_receipt": str(target / "archive_receipt.json"), "timestamp_unix": time.time()}
    receipt.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    main()
