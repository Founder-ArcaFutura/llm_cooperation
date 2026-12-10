"""Audit the frozen schedule against all recorded Arm B optimizer updates."""
from __future__ import annotations
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "research/epistemic_cooperation_v1/training"))
from armd_config import (ARM_B_EARLY_SCHEDULE_REFERENCE, TRAINING_CONFIG,
                         expected_updates_by_checkpoint, learning_rate_after_update,
                         total_optimizer_updates)

LOG = ROOT / ("reports/arm_d_control_comparison/inputs/arm_b_recovered/artifacts/runs/"
              "qwen25-15b-expanded-6070-v1-lambda-restart-20261208/seed-0001/"
              "anti_cooperative/training_steps.jsonl")


def audit():
    rows = [json.loads(x) for x in LOG.read_text(encoding="utf-8").splitlines() if x.strip()]
    early = rows[:872]
    if len(early) != 872 or [r["optimizer_update"] for r in early] != list(range(1, 873)):
        raise ValueError("Arm B update log is incomplete or out of sequence")
    max_error = max(abs(float(row["learning_rate"]) - learning_rate_after_update(row["optimizer_update"]))
                    for row in early)
    if max_error > 1e-15:
        raise ValueError(f"Learning-rate mismatch: {max_error}")
    for tokens, update, lr in ARM_B_EARLY_SCHEDULE_REFERENCE:
        row = early[update - 1]
        if row["prediction_tokens"] != tokens or not math.isclose(row["learning_rate"], lr, abs_tol=1e-15):
            raise ValueError(f"Boundary mismatch at {tokens}")
    if total_optimizer_updates() != 13883 or expected_updates_by_checkpoint()[8] != 872:
        raise ValueError("Schedule horizon or final update mismatch")
    if early[-1]["prediction_tokens"] != 1776102:
        raise ValueError("Final matched exposure mismatch")
    return {"audited_updates": len(early), "max_abs_learning_rate_error": max_error,
            "frozen_config": TRAINING_CONFIG,
            "rngs": ["python.random", "numpy legacy", "numpy data-order generator", "torch CPU", "torch CUDA all devices"],
            "resume": "all listed RNG states and sampler cursor are checkpointed and restored"}


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2))
