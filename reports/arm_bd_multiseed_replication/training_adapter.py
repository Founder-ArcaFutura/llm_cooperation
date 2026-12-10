"""Training adapter for the frozen Arm B/D replication; no work on import."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "research/epistemic_cooperation_v1/training"))
from armd_config import (FULL_ARM_B_CHECKPOINTS, INITIAL_STOP_TOKENS, MODEL,
                         MODEL_REVISION, PLANNED_SCHEDULE_TOKENS, TRAINING_CONFIG,
                         learning_rate_after_update, validate_schedule)
from armd_engine import train_condition


def training_config():
    validate_schedule()
    config = dict(TRAINING_CONFIG)
    config.update(model_name=MODEL,
        checkpoint_prediction_token_budgets={i + 1: t for i, (t, _) in enumerate(FULL_ARM_B_CHECKPOINTS)},
        checkpoint_labels={i + 1: label for i, (_, label) in enumerate(FULL_ARM_B_CHECKPOINTS)},
        schedule_horizon_prediction_tokens=PLANNED_SCHEDULE_TOKENS,
        stop_after_prediction_tokens=INITIAL_STOP_TOKENS, aegis_mode="disabled")
    return config


def validate_prepared(prepared: Path):
    from replication import digest
    reference = json.loads((ROOT / "results/epistemic_qwen25_15b_arm_d_preparation_20261209/"
                            "prepared_corpus_receipt.json").read_text(encoding="utf-8"))["tokenization_receipt"]
    receipt = json.loads((prepared / "tokenization_receipt.json").read_text(encoding="utf-8"))
    for key in ("model", "model_revision", "tokenizer_revision", "matched_one_pass_tokens",
                "prediction_token_supply", "corpus_jsonl_sha256", "tokenized_train_file_sha256",
                "tokenized_val_file_sha256"):
        if receipt.get(key) != reference.get(key):
            raise ValueError(f"Prepared corpus differs from frozen receipt: {key}")
    for arm in ("anti_cooperative", "original"):
        for split in ("train", "val"):
            if digest(prepared / f"{arm}.{split}.jsonl") != receipt[f"tokenized_{split}_file_sha256"][arm]:
                raise ValueError(f"Corrupt prepared data: {arm}/{split}")
    return receipt


def validate_training_log(run: Path, complete=False):
    rows = [json.loads(x) for x in (run / "training_steps.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    if len(rows) > 872 or [r["optimizer_update"] for r in rows] != list(range(1, len(rows) + 1)):
        raise ValueError("Training updates are not contiguous or exceed the frozen stop")
    for row in rows:
        if not math.isclose(row["learning_rate"], learning_rate_after_update(row["optimizer_update"]), rel_tol=1e-12, abs_tol=1e-15):
            raise ValueError(f"Learning rate mismatch at update {row['optimizer_update']}")
    if complete and (len(rows) != 872 or rows[-1]["prediction_tokens"] != INITIAL_STOP_TOKENS):
        raise ValueError("Training did not reach the exact frozen exposure and update count")
    return len(rows)


def train_one(seed: int, arm: str, root: Path, prepared: Path, hf_cache: Path, on_checkpoint):
    if seed not in (2, 3) or arm not in ("anti_cooperative", "original"):
        raise ValueError("Only the four frozen replication runs are permitted")
    validate_prepared(prepared)
    import torch
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is required")
    run = root / "runs" / f"seed-{seed:04d}" / arm
    result = train_condition(condition=arm, seed=seed, run_root=str(root / "runs"),
        prepared_root=str(prepared), hf_cache=str(hf_cache), revision=MODEL_REVISION,
        resume=True, gpu_name=torch.cuda.get_device_name(0), config=training_config(),
        on_checkpoint=lambda: (validate_training_log(run), on_checkpoint(run)))
    validate_training_log(run, complete=True)
    if result["prediction_tokens"] != INITIAL_STOP_TOKENS or result["optimizer_updates"] != 872:
        raise ValueError("Incorrect final training state")
    return result
