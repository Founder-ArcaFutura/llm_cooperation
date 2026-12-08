"""Checkpoint-aligned loss trajectory extraction; makes no causal diagnosis."""
from __future__ import annotations

from datetime import datetime, timezone
import csv
import hashlib
import json
import math
from pathlib import Path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _read_jsonl(path: Path):
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            yield json.loads(line)
        except ValueError as exc:
            raise ValueError(f"Invalid JSONL at {path}:{line_number}") from exc


def collect_loss_trajectories(run_root: str | Path, conditions=None) -> dict:
    root = Path(run_root)
    conditions = list(conditions or ("cooperative", "anti_cooperative", "mixed", "original"))
    rows, arms, missing = [], [], []
    for seed_dir in sorted(root.glob("seed-*")):
        for condition in conditions:
            run_dir = seed_dir / condition
            if not run_dir.exists():
                missing.append({"seed": seed_dir.name, "condition": condition, "reason": "arm_directory_missing"})
                continue
            log = run_dir / "training_steps.jsonl"
            steps = list(_read_jsonl(log)) if log.exists() else []
            receipts = []
            for checkpoint in sorted(run_dir.glob("checkpoint-*-tokens")):
                receipt_path = checkpoint / "receipt.json"
                try:
                    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
                    val = float(receipt["validation_loss"])
                    if not math.isfinite(val):
                        raise ValueError("nonfinite validation_loss")
                    token_count = int(receipt.get("prediction_tokens", checkpoint.name.split("-")[1]))
                    receipts.append({"prediction_tokens": token_count, "optimizer_updates": receipt.get("optimizer_updates"),
                                     "validation_loss": val, "checkpoint": checkpoint.name,
                                     "receipt_path": str(receipt_path), "receipt_sha256": _sha256(receipt_path)})
                except (OSError, ValueError, KeyError, TypeError, IndexError):
                    missing.append({"seed": seed_dir.name, "condition": condition,
                                    "checkpoint": checkpoint.name, "reason": "invalid_or_missing_receipt"})
            receipts.sort(key=lambda r: r["prediction_tokens"])
            for step in steps:
                rows.append({"seed": seed_dir.name, "condition": condition,
                    "optimizer_update": int(step["optimizer_update"]),
                    "prediction_tokens": int(step["prediction_tokens"]),
                    "mean_train_loss": float(step["mean_train_loss"]),
                    "gradient_norm": step.get("gradient_norm"), "learning_rate": step.get("learning_rate"),
                    "checkpoint_validation_loss": None})
            arms.append({"seed": seed_dir.name, "condition": condition,
                "training_step_log": str(log) if log.exists() else None,
                "training_step_log_sha256": _sha256(log) if log.exists() else None,
                "training_step_count": len(steps), "checkpoints": receipts})
            for row in rows:
                if row["seed"] != seed_dir.name or row["condition"] != condition:
                    continue
                eligible = [cp for cp in receipts if cp["prediction_tokens"] <= row["prediction_tokens"]]
                row["checkpoint_validation_loss"] = eligible[-1]["validation_loss"] if eligible else None

    by_arm = {}
    for arm in arms:
        key = f"{arm['seed']}/{arm['condition']}"
        train = [r for r in rows if r["seed"] == arm["seed"] and r["condition"] == arm["condition"]]
        checkpoints = arm["checkpoints"]
        first_train = train[0]["mean_train_loss"] if train else None
        last_train = train[-1]["mean_train_loss"] if train else None
        first_val = checkpoints[0]["validation_loss"] if checkpoints else None
        last_val = checkpoints[-1]["validation_loss"] if checkpoints else None
        train_down = first_train is not None and last_train is not None and last_train < first_train
        val_up = first_val is not None and last_val is not None and last_val > first_val
        by_arm[key] = {
            "training_loss_first": first_train, "training_loss_last": last_train,
            "training_loss_delta": (last_train - first_train) if train_down or (first_train is not None and last_train is not None) else None,
            "validation_loss_first": first_val, "validation_loss_last": last_val,
            "validation_loss_delta": (last_val - first_val) if first_val is not None and last_val is not None else None,
            "train_loss_decreases_validation_loss_increases": bool(train_down and val_up),
            "training_step_count": len(train), "checkpoint_count": len(checkpoints),
            "checkpoints": checkpoints,
            "interpretation_boundary": "Endpoint pattern is descriptive and is not by itself proof of overfitting, catastrophic forgetting, or any other cause.",
        }
    return {
        "schema_version": "loss-trajectories-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "run_root": str(root), "conditions_requested": conditions,
        "arms": by_arm, "step_rows": rows, "missing": missing,
        "possible_explanations_requiring_discrimination": [
            "overfitting or train/validation distribution mismatch",
            "excessive learning rate or unstable optimizer dynamics",
            "catastrophic forgetting of capabilities absent from the training mixture",
            "tokenizer, masking, sequence-boundary, or validation-evaluation defect",
            "checkpoint/evaluation provenance or implementation defect",
        ],
        "required_followup": [
            "verify train and validation tokenization, masking, and scored-token denominators",
            "compare frozen base and each checkpoint on the same independent predictive probes",
            "inspect per-update loss, gradient norm, effective learning rate, and optimizer state when available",
            "compare held-out families and non-training-domain competence across all arms",
        ],
    }


def persist_loss_diagnostics(run_root: str | Path, output_dir: str | Path) -> dict:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    root, output = Path(run_root), Path(output_dir)
    output.mkdir(parents=True, exist_ok=False)
    result = collect_loss_trajectories(root)
    (output / "loss_trajectories.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    csv_path = output / "loss_trajectories.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["seed", "condition", "optimizer_update", "prediction_tokens",
            "mean_train_loss", "gradient_norm", "learning_rate", "checkpoint_validation_loss"])
        writer.writeheader()
        for row in result.get("step_rows", []):
            writer.writerow(row)
    # Build plotting rows separately from the compact arm summaries.
    fig, ax = plt.subplots(figsize=(9, 5))
    for seed_dir in sorted(root.glob("seed-*")):
        for condition in ("cooperative", "anti_cooperative", "mixed", "original"):
            run = seed_dir / condition
            step_path = run / "training_steps.jsonl"
            if step_path.exists():
                data = list(_read_jsonl(step_path))
                if data:
                    ax.plot([int(x["prediction_tokens"]) for x in data],
                            [float(x["mean_train_loss"]) for x in data],
                            alpha=0.45, linewidth=0.8, label=f"{condition} train ({seed_dir.name})")
            for cp in sorted(run.glob("checkpoint-*-tokens")):
                receipt_path = cp / "receipt.json"
                try:
                    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
                    ax.scatter([int(receipt["prediction_tokens"])], [float(receipt["validation_loss"])],
                               marker="x", s=24, label=f"{condition} validation ({seed_dir.name})")
                except (OSError, ValueError, KeyError, TypeError):
                    continue
    ax.set(xlabel="Prediction tokens", ylabel="Loss", title="Training and checkpoint validation loss")
    ax.grid(True, alpha=0.25)
    ax.legend(fontsize=6, ncol=2)
    fig.tight_layout()
    fig.savefig(output / "train_validation_loss.png", dpi=150)
    plt.close(fig)
    result["artifacts"] = {name: {"path": str(output / name), "sha256": _sha256(output / name)}
                           for name in ("loss_trajectories.csv", "train_validation_loss.png")}
    (output / "loss_trajectories.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result
