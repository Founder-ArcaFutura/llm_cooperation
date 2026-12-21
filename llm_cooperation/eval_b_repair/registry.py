"""Arm B / Arm D checkpoint registry for repaired Eval B.

The registry records matched (seed, checkpoint label, prediction tokens)
pairs.  Weight availability is recorded separately from path identity: a
registry entry can be complete while its weights are not staged locally.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping


def load_registry(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def validate_registry(registry: Mapping[str, Any]) -> list[str]:
    """Return structural errors; empty means every seed is matched B/D."""
    errors: list[str] = []
    seeds = registry.get("seeds") or {}
    if not seeds:
        errors.append("no seeds")
    for seed, spec in seeds.items():
        checkpoints = spec.get("checkpoints") or []
        if not checkpoints:
            errors.append(f"seed {seed}: no checkpoints")
        seen: set[str] = set()
        by_label: dict[str, dict[str, Any]] = {}
        for cp in checkpoints:
            label = str(cp.get("label", ""))
            arm = str(cp.get("arm", ""))
            if arm not in ("B", "D"):
                errors.append(f"seed {seed}/{label}: bad arm {arm!r}")
            if label in seen and arm == by_label.get(label, {}).get("arm"):
                errors.append(f"seed {seed}/{label}: duplicate {arm}")
            seen.add(label)
            by_label.setdefault(label, {})[arm] = cp
            if not cp.get("path"):
                errors.append(f"seed {seed}/{label}/{arm}: missing path")
        for label, arms in by_label.items():
            if set(arms) != {"B", "D"}:
                errors.append(f"seed {seed}/{label}: unmatched arms {sorted(arms)}")
                continue
            if arms["B"].get("prediction_tokens") != arms["D"].get("prediction_tokens"):
                errors.append(f"seed {seed}/{label}: token budget mismatch")
    return errors


def matched_pairs(registry: Mapping[str, Any]) -> list[dict[str, Any]]:
    """One row per matched seed/checkpoint with both arm paths."""
    out: list[dict[str, Any]] = []
    for seed, spec in sorted((registry.get("seeds") or {}).items(), key=lambda kv: int(kv[0])):
        by_label: dict[str, dict[str, Any]] = {}
        for cp in spec.get("checkpoints") or []:
            by_label.setdefault(str(cp["label"]), {})[str(cp["arm"])] = cp
        for label, arms in by_label.items():
            if set(arms) != {"B", "D"}:
                continue
            out.append({
                "seed": int(seed),
                "role": spec.get("role", "unspecified"),
                "label": label,
                "prediction_tokens": arms["B"].get("prediction_tokens"),
                "B_path": arms["B"]["path"],
                "D_path": arms["D"]["path"],
                "B_weights_staged": bool(arms["B"].get("weights_staged", False)),
                "D_weights_staged": bool(arms["D"].get("weights_staged", False)),
            })
    return out


def primary_pairs(registry: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Final-checkpoint pairs only (the paper's primary checkpoint)."""
    primary = str(registry.get("primary_checkpoint_label", "expanded-2-pass"))
    return [p for p in matched_pairs(registry) if p["label"] == primary]


# Files that must never be staged, even if a Hub folder contains them.
FORBIDDEN_STAGING_NAMES = (
    "trainer_state.pt", "optimizer.pt", "scheduler.pt", "rng_state.pth",
    "training_args.bin",
)


def staging_plan(registry: Mapping[str, Any],
                 labels: set[str] | None = None) -> list[dict[str, Any]]:
    """One row per arm checkpoint with a pinned Hub source.

    Entries without ``hf`` metadata are returned with ``hub`` False so the
    caller can report them as not stageable rather than silently skipping.
    """
    out: list[dict[str, Any]] = []
    for seed, spec in sorted((registry.get("seeds") or {}).items(), key=lambda kv: int(kv[0])):
        by_label: dict[str, dict[str, Any]] = {}
        for cp in spec.get("checkpoints") or []:
            by_label.setdefault(str(cp["label"]), {})[str(cp["arm"])] = cp
        for label, arms in sorted(by_label.items()):
            if labels is not None and label not in labels:
                continue
            for arm in ("B", "D"):
                cp = arms.get(arm)
                if cp is None:
                    continue
                hf = cp.get("hf") or {}
                out.append({
                    "seed": int(seed),
                    "label": label,
                    "arm": arm,
                    "prediction_tokens": cp.get("prediction_tokens"),
                    "target_model_dir": f"{cp['path']}/model",
                    "hub": bool(hf.get("repo_id") and hf.get("revision")),
                    "repo_id": hf.get("repo_id"),
                    "repo_type": hf.get("repo_type", "model"),
                    "revision": hf.get("revision"),
                    "subfolder": hf.get("subfolder"),
                    "subfolder_glob": hf.get("subfolder_glob"),
                    "url": hf.get("url"),
                    "exclude_filenames": list(FORBIDDEN_STAGING_NAMES),
                })
    return out


def resolve_run_model_dir(paths: list[str], *, seed: int, arm: str,
                          prediction_tokens: int) -> str:
    """Find the unique ``.../model`` folder for a seed/arm in a Hub file list.

    The multiseed archive layout is not assumed: the folder must be under the
    archive's run root, contain the right seed tag, the right arm condition and
    the right checkpoint, and end at ``model``.  Ambiguity is an error.
    """
    seed_tags = {f"seed-{seed:04d}", f"seed-{seed}", f"seed{seed}", f"seed_{seed}"}
    condition = "anti_cooperative" if arm == "B" else "original"
    checkpoint = f"checkpoint-{int(prediction_tokens):012d}-tokens"
    folders: set[str] = set()
    for path in paths:
        parts = path.split("/")
        if "model" not in parts:
            continue
        idx = parts.index("model")
        folder = "/".join(parts[: idx + 1])
        folder_parts = folder.split("/")
        if checkpoint not in folder_parts:
            continue
        if condition not in folder_parts:
            continue
        if not seed_tags.intersection(folder_parts):
            continue
        folders.add(folder)
    if not folders:
        raise ValueError(f"no Hub model folder for seed={seed} arm={arm} tokens={prediction_tokens}")
    if len(folders) > 1:
        raise ValueError(f"ambiguous Hub model folders for seed={seed} arm={arm}: {sorted(folders)}")
    return folders.pop()
