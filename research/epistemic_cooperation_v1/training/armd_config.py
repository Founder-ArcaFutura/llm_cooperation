"""Frozen schedule and identity for Qwen2.5-1.5B Arm D control."""
from __future__ import annotations

import math

MODEL = "Qwen/Qwen2.5-1.5B"
MODEL_REVISION = "8faed761d45a263340a0528343f099c05c9a4323"
TOKENIZER_REVISION = MODEL_REVISION
SEED = 1
RUN_ID = "qwen25-15b-arm-d-original-6070-v1"
RUN_BRANCH = "experiments/qwen25-15b-arm-d-control-20261210"
MATCHED_ONE_PASS_TOKENS = 888_051
PLANNED_SCHEDULE_TOKENS = 28_417_632  # Preserve the completed Arm B 32-pass cosine horizon.
INITIAL_STOP_TOKENS = 1_776_102       # Two Arm B-equivalent corpus passes.
EARLY_CHECKPOINTS = (
    (83_866, "legacy-083866"),
    (222_013, "expanded-quarter-pass"),
    (335_464, "legacy-335464"),
    (444_026, "expanded-half-pass"),
    (670_928, "legacy-670928"),
    (888_051, "expanded-1-pass"),
    (1_341_856, "legacy-1341856"),
    (1_776_102, "expanded-2-pass"),
)
FULL_ARM_B_CHECKPOINTS = EARLY_CHECKPOINTS + (
    (2_683_712, "legacy-2683712"),
    (3_552_204, "expanded-4-pass"),
    (7_104_408, "expanded-8-pass"),
    (14_208_816, "expanded-16-pass"),
    (28_417_632, "expanded-32-pass"),
)
TRAINING_CONFIG = {
    "context_length": 512,
    "effective_prediction_tokens": 2048,
    "micro_prediction_tokens": 256,
    "microbatches_per_full_update": 8,
    "gradient_checkpointing": True,
    "optimizer": "AdamW",
    "learning_rate": 2e-5,
    "warmup_fraction": 0.03,
    "weight_decay": 0.1,
    "betas": (0.9, 0.95),
    "eps": 1e-8,
    "gradient_clip_norm": 1.0,
    "parameter_dtype": "float32",
    "autocast_dtype": "bfloat16",
    "full_parameter_training": True,
    "loss_masking": "first token of each independent story masked; EOS scored",
    "packing": "per-story chunks; 1-token overlap; no cross-story packing",
    "sampling": "seeded shuffled sequence of story chunks",
    "aegis_mode": "disabled",
}

ARM_B_EARLY_SCHEDULE_REFERENCE = (
    # prediction_tokens, optimizer_updates, learning_rate_after_update
    (83_866, 41, 1.9711538461538465e-6),
    (222_013, 109, 5.240384615384615e-6),
    (335_464, 165, 7.932692307692308e-6),
    (444_026, 219, 1.0528846153846154e-5),
    (670_928, 330, 1.5865384615384617e-5),
    (888_051, 437, 1.9999880004281535e-5),
    (1_341_856, 659, 1.9983937088181613e-5),
    (1_776_102, 872, 1.9943474014676254e-5),
)


def total_optimizer_updates() -> int:
    prior = 0
    updates = 0
    for tokens, _ in FULL_ARM_B_CHECKPOINTS:
        updates += math.ceil((tokens - prior) / TRAINING_CONFIG["effective_prediction_tokens"])
        prior = tokens
    return updates


def expected_updates_by_checkpoint() -> dict[int, int]:
    prior_tokens = 0
    update = 0
    result = {}
    for marker, (tokens, _label) in enumerate(FULL_ARM_B_CHECKPOINTS, start=1):
        update += math.ceil((tokens - prior_tokens) / TRAINING_CONFIG["effective_prediction_tokens"])
        result[marker] = update
        prior_tokens = tokens
    return result


def learning_rate_after_update(update: int) -> float:
    horizon_updates = total_optimizer_updates()
    warmup_updates = max(1, round(horizon_updates * TRAINING_CONFIG["warmup_fraction"]))
    base_lr = TRAINING_CONFIG["learning_rate"]
    if update <= warmup_updates:
        return base_lr * update / warmup_updates
    progress = min(1.0, (update - warmup_updates) / max(1, horizon_updates - warmup_updates))
    return base_lr * 0.5 * (1 + math.cos(math.pi * progress))


def validate_schedule() -> None:
    schedule_tokens = [n for n, _ in FULL_ARM_B_CHECKPOINTS]
    if schedule_tokens != sorted(set(schedule_tokens)):
        raise ValueError("Checkpoint tokens must be strictly increasing")
    if schedule_tokens[-1] != PLANNED_SCHEDULE_TOKENS:
        raise ValueError("Training schedule must preserve Arm B's 32-pass planned horizon")
    if schedule_tokens[:len(EARLY_CHECKPOINTS)] != [n for n, _ in EARLY_CHECKPOINTS]:
        raise ValueError("Early Arm D checkpoints must match the prescribed eight exposures")
    if INITIAL_STOP_TOKENS not in schedule_tokens or INITIAL_STOP_TOKENS != EARLY_CHECKPOINTS[-1][0]:
        raise ValueError("Initial Arm D stop must coincide with the two-pass checkpoint")
    if total_optimizer_updates() != 13_883:
        raise ValueError("Arm B's executed 32-pass schedule must retain its 13,883 optimizer updates")
    observed = expected_updates_by_checkpoint()
    for (token_ref, updates, learning_rate), actual_tokens in zip(ARM_B_EARLY_SCHEDULE_REFERENCE, schedule_tokens):
        marker = [i for i, (target, _) in enumerate(FULL_ARM_B_CHECKPOINTS, start=1)
                  if target == actual_tokens][0]
        if token_ref != actual_tokens or observed[marker] != updates:
            raise ValueError(f"Arm B checkpoint update reference mismatch at {actual_tokens} tokens")
        if not math.isclose(learning_rate_after_update(updates), learning_rate, rel_tol=1e-12, abs_tol=1e-15):
            raise ValueError(f"Arm B learning-rate schedule mismatch at update {updates}")


validate_schedule()
