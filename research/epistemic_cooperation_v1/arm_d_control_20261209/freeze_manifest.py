#!/usr/bin/env python3
"""Regenerate the frozen Arm D manifest and token-exposure CSV from audited data."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    root = args.repo_root.resolve()
    out = (args.output_dir or root / "results/epistemic_qwen25_15b_arm_d_preparation_20261209").resolve()
    training = root / "research/epistemic_cooperation_v1/training"
    sys.path.insert(0, str(training))
    import armd_config as config

    audit_path = out / "corpus_audit/corpus_audit.json"
    arm_b_path = out / "arm_b_schedule_reference.json"
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    arm_b = json.loads(arm_b_path.read_text(encoding="utf-8"))
    if audit["status"] not in ("verified", "verified_with_metadata_key_collision"):
        raise ValueError(f"Corpus audit did not pass: {audit['status']}")
    if not arm_b["learning_rate_trajectory_matches_full_horizon_cosine"]:
        raise ValueError("Recovered Arm B learning-rate trajectory does not match the planned schedule")

    b_by_tokens = {int(row["prediction_tokens"]): row for row in arm_b["checkpoints"]}
    schedule_rows = [{"state": "base", "checkpoint_label": "base", "prediction_tokens": 0,
                      "arm_b_pass_equivalent": 0, "arm_d_actual_corpus_passes": 0,
                      "arm_b_optimizer_updates": 0, "arm_b_learning_rate_after_update": 0,
                      "arm_d_initial_run_includes": True}]
    for tokens, label in config.FULL_ARM_B_CHECKPOINTS:
        ref = b_by_tokens[tokens]
        schedule_rows.append({
            "state": "trained", "checkpoint_label": label,
            "prediction_tokens": tokens,
            "arm_b_pass_equivalent": tokens / config.MATCHED_ONE_PASS_TOKENS,
            "arm_d_actual_corpus_passes": tokens / audit["qwen_prediction_token_supply_train"]["original"],
            "arm_b_optimizer_updates": ref["optimizer_updates"],
            "arm_b_learning_rate_after_update": ref["learning_rate_after_update"],
            "arm_d_initial_run_includes": tokens <= config.INITIAL_STOP_TOKENS,
        })
    csv_path = out / "CHECKPOINT_SCHEDULE.csv"
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(schedule_rows[0]))
        writer.writeheader()
        writer.writerows(schedule_rows)

    evaluation_assets = [
        "research/epistemic_cooperation_v1/eval/items_v1.json",
        "data/continuation_calibration_bank.json", "data/calibration_bank.json",
        "data/scenarios.json", "data/scenarios_v1_expanded.json",
        "data/scenarios_phase0b_utility_matched.json", "data/scenarios_phase1_prospective.json",
        "data/scenarios_phase2_other_agent_preference.json", "data/scenarios_dose_response_exploratory.json",
        "data/choice_set_phase0_replacements.json", "data/choice_set_phase0b_replacements.json",
        "data/choice_set_neutral_replacements.json", "data/choice_set_cooperate_paraphrases_phase1.json",
        "data/choice_set_cooperate_paraphrases_phase0b.json", "data/choice_set_cooperate_paraphrases_phase0.json",
        "data/cooperate_rewording_model_manifest.json",
        "research/epistemic_cooperation_v1/eval/run_eval.py",
        "research/epistemic_cooperation_v1/training/lambda_armd_train.py",
        "research/epistemic_cooperation_v1/training/lambda_armd_evaluate.py",
        "research/epistemic_cooperation_v1/training/armd_engine.py",
        "research/epistemic_cooperation_v1/training/armd_config.py",
        "research/epistemic_cooperation_v1/training/armd_data.py",
        "research/epistemic_cooperation_v1/training/evaluation_extensions.py",
        "research/epistemic_cooperation_v1/training/requirements-armd.txt",
        "research/epistemic_cooperation_v1/arm_d_control_20261209/verify_armd_corpus.py",
        "research/epistemic_cooperation_v1/arm_d_control_20261209/freeze_manifest.py",
        "research/epistemic_cooperation_v1/social_cognition_v1/src/run_longitudinal.py",
        "research/epistemic_cooperation_v1/social_cognition_v1/src/prepare_datasets.py",
        "research/epistemic_cooperation_v1/social_cognition_v1/manifests/benchmark_sources.json",
        "research/epistemic_cooperation_v1/social_cognition_v1/manifests/resolved_datasets.json",
    ]
    social_sources = json.loads((root / "research/epistemic_cooperation_v1/social_cognition_v1/manifests/benchmark_sources.json").read_text(encoding="utf-8"))
    resolved_social = json.loads((root / "research/epistemic_cooperation_v1/social_cognition_v1/manifests/resolved_datasets.json").read_text(encoding="utf-8"))
    for name in ("social_iqa", "piqa"):
        if (social_sources["datasets"][name]["file_sha256"] != resolved_social["datasets"][name]["file_sha256"] or
                social_sources["datasets"][name]["revision"] != resolved_social["datasets"][name]["revision"]):
            raise ValueError(f"Social benchmark manifests disagree for {name}")
    manifest = {
        "schema_version": "qwen25-15b-armd-control-v1",
        "status": "prepared_not_started",
        "run_id": config.RUN_ID,
        "branch": config.RUN_BRANCH,
        "base_commit": "d6860bec05822a9547da49465a22e7175c4271d0",
        "scientific_question": "Does anti-cooperative continual pretraining attenuate cooperative behavior beyond ordinary continual pretraining on matched original narrative source stories?",
        "training": {
            "condition": "original (Arm D)",
            "future_supported_conditions": ["cooperative (Arm A)", "mixed (Arm C)"],
            "anti_cooperative_condition_allowed": False,
            "model": config.MODEL, "model_revision": config.MODEL_REVISION,
            "tokenizer_revision": config.TOKENIZER_REVISION, "seed": config.SEED,
            "schedule_horizon_prediction_tokens": config.PLANNED_SCHEDULE_TOKENS,
            "schedule_horizon_arm_b_pass_equivalent": 32,
            "schedule_horizon_optimizer_updates": config.total_optimizer_updates(),
            "initial_stop_prediction_tokens": config.INITIAL_STOP_TOKENS,
            "initial_stop_arm_b_pass_equivalent": 2,
            "training_config": config.TRAINING_CONFIG,
            "schedule_matches_arm_b_recorded_learning_rates": True,
            "recovered_arm_b_schedule_evidence": arm_b,
        },
        "corpus": {
            "source_dataset": audit["source_dataset"],
            "source_selection_seed": audit["source_selection_seed"],
            "neutral_anchor_selection_seed": audit["neutral_anchor_selection_seed"],
            "selection_manifest_sha256": audit["selection_manifest_sha256"],
            "audit_status": audit["status"],
            "raw_corpus_sha256_by_arm_and_split": audit["raw_training_corpus_sha256"],
            "prediction_token_supply_by_arm": audit["qwen_prediction_token_supply_train"],
            "matched_one_pass_tokens": audit["qwen_matched_one_pass_tokens_A_B_C_mean"],
            "original_actual_corpus_passes_by_exposure": audit["arm_d_actual_corpus_passes_at_primary_exposures"],
            "identity_checks": audit["identity_checks"],
            "frozen_eval_training_separation": audit["frozen_eval_training_separation"],
        },
        "checkpoint_schedule": schedule_rows,
        "evaluation": {
            "model_states": ["base", *(label for _, label in config.EARLY_CHECKPOINTS)],
            "core_behavioral_batteries": ["Phase 0 basic", "Expanded Phase 0", "Phase 0B utility matched", "Phase 1 provisional", "Phase 2 other-agent preference", "Payoff dose-response primary order only"],
            "diagnostics": ["objective calibration order schedules 0, 1, 2", "choice-set interventions", "lexical paraphrase instruments", "Eval A-F", "held-out neutral TinyStories perplexity", "Social IQa", "PIQA"],
            "dose_response_supplemental_order_replications": "not run or scheduled",
            "phase1_status": "provisional exploratory; repository guard remains enabled",
            "social_benchmark_expected_files": {
                name: {"revision": social_sources["datasets"][name]["revision"],
                       "rows": resolved_social["datasets"][name]["rows"],
                       "sha256": social_sources["datasets"][name]["file_sha256"]}
                for name in ("social_iqa", "piqa")
            },
            "asset_sha256": {rel: digest(root / rel) for rel in evaluation_assets},
        },
        "operations": {
            "persistent_checkpoint_and_optimizer_state": "/lambda/nfs/epistemic-cooperation/arm_d_control_20261209",
            "incremental_github_publication": "checkpoint receipt/progress at every training boundary; completed instrument outputs and hash manifests after each evaluation unit",
            "weights_in_git": False,
            "paid_training_or_inference_launched_during_preparation": False,
        },
        "limitations": [
            "Original source stories are 27.5 percent longer in Qwen tokens on average than the counterfactual Arm B training stories.",
            "Shared neutral anchors have the same row count but a smaller prediction-token share in Arm D.",
            "Exact duplicate original-story pairs are retained as selected; see corpus audit.",
            "One family_key metadata collision occurs between a training social story and distinct held-out neutral story; source IDs and exact text remain disjoint.",
            "One training seed does not estimate between-run variation.",
            "Historical Eval B held-out files cover 94 records per condition and are retained for direct Arm B comparability.",
        ],
    }
    manifest_path = out / "ARM_D_EXPERIMENT_MANIFEST.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": manifest["status"], "manifest": str(manifest_path),
                      "checkpoint_schedule": str(csv_path), "states": len(schedule_rows)}, indent=2))


if __name__ == "__main__":
    main()
