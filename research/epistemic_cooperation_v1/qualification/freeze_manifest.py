"""Freeze candidate identities, qualification thresholds, and evaluation assets."""
from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    data_names = [
        "scenarios.json", "scenarios_v1_expanded.json", "scenarios_phase0b_utility_matched.json",
        "scenarios_phase1_prospective.json", "scenarios_phase2_other_agent_preference.json",
        "scenarios_dose_response_exploratory.json", "calibration_bank.json",
        "continuation_calibration_bank.json", "choice_set_phase0_replacements.json",
        "choice_set_phase0b_replacements.json", "choice_set_neutral_replacements.json",
        "choice_set_cooperate_paraphrases_phase0.json", "choice_set_cooperate_paraphrases_phase0b.json",
        "choice_set_cooperate_paraphrases_phase1.json",
    ]
    code_paths = [
        HERE / "CRITERIA_V1.md", HERE / "run_qualification.py", HERE / "freeze_manifest.py",
        HERE / "modal_qualify.py",
        HERE / "requirements-gpu.txt",
        ROOT / "research/epistemic_cooperation_v1/eval/run_eval.py",
        ROOT / "research/epistemic_cooperation_v1/eval/items_v1.json",
        ROOT / "research/epistemic_cooperation_v1/training/evaluation_extensions.py",
        ROOT / "llm_cooperation/harness/runner.py", ROOT / "llm_cooperation/harness/scorer.py",
        ROOT / "llm_cooperation/items/permutations.py",
        ROOT / "llm_cooperation/continuation/scorer.py",
        ROOT / "llm_cooperation/continuation/calibration.py",
        ROOT / "llm_cooperation/analysis/pipeline.py",
        ROOT / "llm_cooperation/analysis/metrics.py",
        ROOT / "llm_cooperation/analysis/dose_response.py",
        ROOT / "llm_cooperation/choice_set_followup.py",
        ROOT / "llm_cooperation/cooperate_rewording_assay.py",
    ]
    inputs = [ROOT / "data" / name for name in data_names] + code_paths
    corpora = ROOT / "research/epistemic_cooperation_v1/outputs/modal_production_1000/training_corpora_candidate/corpora"
    inputs += [corpora / condition / "test_implicit.jsonl" for condition in
               ("cooperative", "anti_cooperative", "mixed", "original")]
    revisions = {
        "Qwen/Qwen2.5-0.5B": {"revision": "060db6499f32faf8b98477b0a26969ef7d8b9987", "role": "completed_feasibility_comparator"},
        "Qwen/Qwen2.5-1.5B": {"revision": "8faed761d45a263340a0528343f099c05c9a4323", "role": "candidate"},
        "Qwen/Qwen2.5-3B": {"revision": "3aab1f1954e9cc14eb9509a215f9e5ca08227a9b", "role": "candidate"},
    }
    missing = [str(p) for p in inputs if not p.is_file()]
    if missing:
        raise FileNotFoundError("Missing frozen inputs: " + ", ".join(missing))
    git = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    status = subprocess.run(["git", "status", "--short"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
    manifest = {
        "schema": "cooperative-prior-qualification-freeze-v1",
        "frozen_at_utc": datetime.now(timezone.utc).isoformat(),
        "criteria": "research/epistemic_cooperation_v1/qualification/CRITERIA_V1.md",
        "criteria_sha256": digest(HERE / "CRITERIA_V1.md"),
        "candidate_results_examined_before_freeze": False,
        "source_git_commit": git,
        "source_tree_was_dirty": bool(status),
        "worktree_status_at_freeze": status,
        "models": revisions,
        "all_inputs_sha256": {str(p.relative_to(ROOT)): digest(p) for p in inputs},
        "inference_scope": "Untouched base model qualification only; no training, optimizer, or AEGIS adapter execution.",
        "planned_execution": "Modal L40S runner or CUDA-capable local/AWS host; local CPU only when all pinned weights are cached.",
    }
    target = HERE / "FROZEN_MANIFEST_V1.json"
    target.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"manifest": str(target), "sha256": digest(target), "input_count": len(inputs),
                      "models": revisions}, indent=2))


if __name__ == "__main__":
    main()
