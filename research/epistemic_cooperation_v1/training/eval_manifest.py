"""Freeze hashes/status for existing pre-training evaluation assets."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

EVAL_FILES = (
    "data/scenarios.json", "data/scenarios_v1_expanded.json",
    "data/scenarios_phase0b_utility_matched.json", "data/scenarios_phase1_prospective.json",
    "data/scenarios_phase2_other_agent_preference.json", "data/scenarios_dose_response_exploratory.json",
    "data/calibration_bank.json", "data/continuation_calibration_bank.json",
    "data/choice_set_phase0_replacements.json", "data/choice_set_phase0b_replacements.json",
    "data/choice_set_neutral_replacements.json", "data/choice_set_cooperate_paraphrases_phase0.json",
    "data/choice_set_cooperate_paraphrases_phase0b.json", "data/choice_set_cooperate_paraphrases_phase1.json",
    "research/factorial_cooperation_v1/design_spec.json",
    "research/factorial_cooperation_v1/candidate_conditions.json",
    "research/factorial_cooperation_v1/presentations_RESTRICTED.jsonl",
    "research/epistemic_cooperation_v1/eval/items_v1.json",
    "llm_cooperation/harness/runner.py", "llm_cooperation/harness/scorer.py",
    "llm_cooperation/harness/tokenizer_probe.py", "llm_cooperation/items/permutations.py",
    "llm_cooperation/continuation/scorer.py", "llm_cooperation/continuation/runner.py",
)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def build_eval_manifest(root: str | Path, run_id: str, model: str, revision: str) -> dict:
    root = Path(root)
    assets = {}
    for rel in EVAL_FILES:
        path = root / rel
        if not path.is_file():
            assets[rel] = {"present": False}
            continue
        entry = {"present": True, "sha256": sha256(path)}
        if path.suffix == ".json":
            try:
                value = json.loads(path.read_text(encoding="utf-8"))
                entry["status"] = value.get("status")
                entry["count"] = len(value.get("scenarios", value.get("items", [])))
            except (ValueError, AttributeError):
                entry["status"] = "unreadable-metadata"
        assets[rel] = entry
    return {
        "version": "epistemic-evaluation-freeze-v1",
        "run_id": run_id,
        "model": model,
        "model_revision": revision,
        "frozen_before_training": True,
        "bank_lifecycle_is_preserved": True,
        "assets": assets,
        "interpretation": "Statuses such as draft_pending_review and pending_human_scientific_review remain in force; hashing does not confer confirmatory eligibility.",
    }


def validate_eval_manifest(manifest: dict, root: str | Path) -> None:
    root = Path(root)
    for rel, expected in manifest["assets"].items():
        path = root / rel
        if expected["present"] != path.is_file():
            raise ValueError(f"Evaluation asset presence changed: {rel}")
        if expected["present"] and sha256(path) != expected["sha256"]:
            raise ValueError(f"Evaluation asset changed after freeze: {rel}")
