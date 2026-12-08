# Research audit index: epistemic cooperation qualification

This index routes an independent reviewer to the source, frozen instruments, run records, raw outputs, and analyses for the current Qwen continual-pretraining qualification. Paths are repository-relative. Existing experimental outputs are preserved in place; later analyses are identified as retrospective and do not overwrite historical interpretations.

## Evidence status

- **Historical:** November 2026 pretrained-model behavioral experiments and their original reports. These predate the current continual-pretraining qualification and remain unchanged.
- **Exploratory:** The Qwen2.5-0.5B single-seed feasibility run; expanded-corpus follow-up and scaling selection work; analyses that were not frozen as confirmatory.
- **Confirmatory design:** Frozen banks, split assignments, hashes, criteria, and amendments designated prospectively for qualification. A frozen design does not make a result confirmatory when the run was already observed or its evidence is incomplete.
- **Retrospective:** Reanalysis of already-collected outputs under the v2 construct mapping. It is descriptive and cannot retroactively turn the observed 1.5B run into a prospective v2 test.

## Corpus construction and provenance

| Stage | Exact paths | Status / use |
|---|---|---|
| Generation, filtering, assembly, validation, split guards, and token accounting | `research/epistemic_cooperation_v1/corpus/` | Implementation; includes prompt versions, selection and assembly, semantic validation, and rejection auditing. |
| Production 1,000-source selection and audit | `research/epistemic_cooperation_v1/outputs/modal_production_1000/` | Historical production stage; manifests, source records, validation and review materials. |
| Combined production corpus and token receipt | `research/epistemic_cooperation_v1/outputs/modal_production_combined_6070/` | Assembled candidate corpora, selection manifest, splits, hashes, token receipt, and QA records used by the CPT work. |
| Assembly preflight and dedup sensitivity | `research/epistemic_cooperation_v1/outputs/modal_production_combined_6070_preflight/`; `research/epistemic_cooperation_v1/outputs/modal_production_combined_6070_dedup_sensitivity/` | Exploratory sensitivity and execution-readiness artifacts; not substituted for the selected corpus. |
| Additional scaling sample | `research/epistemic_cooperation_v1/outputs/modal_scaling_additional_10000/` | Exploratory follow-up selection; separate from the completed 0.5B training input. |
| Small fresh sample and original pilot selection | `research/epistemic_cooperation_v1/outputs/modal_scaling_fresh32/`; `research/epistemic_cooperation_v1/outputs/pilot_selection/` | Exploratory selection and disjointness checks. |

Selection manifests define train/validation/implicit-test membership; corpus reports and token receipts record row, family, token, and digest provenance. Inspect each stage's manifest and receipt before treating its contents as interchangeable.

## Training implementation and Qwen2.5-0.5B results

- **Implementation and configuration:** `research/epistemic_cooperation_v1/training/engine.py`, `data.py`, `modal_train.py`, `eval_manifest.py`, `evaluation_extensions.py`, and `CONTINUAL_PRETRAINING.md`.
- **Frozen evaluation inputs and runner:** `research/epistemic_cooperation_v1/eval/`; source banks and calibration inputs in `data/`, especially `data/scenarios_phase0b_utility_matched.json`, `data/scenarios_v1_expanded.json`, and `data/continuation_calibration_bank.json`.
- **Run receipts, checkpoint summaries, token exposures, raw predictions, per-option likelihoods, and checkpoint evaluations:** `results/epistemic_qwen25_05b_v1/modal_runs/` and `results/epistemic_qwen25_05b_v1/modal_runs_retry/`.
- **Expanded-diversity follow-up:** `results/epistemic_qwen25_05b_v1/qwen25-05b-expanded-diversity-v1/`.
- **Raw analytical inputs, CSV/JSON summaries, and figures:** `results/epistemic_qwen25_05b_v1/analysis_expanded_diversity_seed0001_20261207/` and `results/epistemic_qwen25_05b_v1/dissociation_analysis_20261207/`.
- **Qualification criteria and frozen bank status:** `research/epistemic_cooperation_v1/qualification/CRITERIA_V1.md`, `FROZEN_MANIFEST_V1.json`, and associated bank/hash files.

These are exploratory single-seed results. Keep base, trained checkpoints, retry records, and expanded-diversity follow-up separate when comparing outcomes.

## Qwen2.5-1.5B qualification

- **Original frozen criteria:** `research/epistemic_cooperation_v1/qualification/CRITERIA_V1.md` and `FROZEN_MANIFEST_V1.json`.
- **Construct audit and v2 correction:** `research/epistemic_cooperation_v1/qualification/CONSTRUCT_AUDIT_V1.md`, `CRITERIA_V2.md`, and `CRITERIA_V2_MANIFEST.json`.
- **Amendment history:** `research/epistemic_cooperation_v1/qualification/EXECUTION_AMENDMENT_1.json` through `EXECUTION_AMENDMENT_5.json`, plus `INTERPRETATION_AMENDMENT_5.md` and `EXECUTION_STATUS_V1.md`.
- **Qualification implementation:** `freeze_manifest.py`, `modal_qualify.py`, `run_qualification.py`, and `reanalyze_v2_saved_modal.py` in the same directory.
- **Newly retrieved Modal evidence:** `research/epistemic_cooperation_v1/qualification/modal_december_1_5b/`, including `execution_provenance.json`, `evaluations_A_F.json`, `v2_retrospective_summary.json`, `RETROSPECTIVE_V2_1_5B.md`, raw Phase 0B rows, and the associated saved analysis files.

The v1 classification and its original evidence remain intact. The v2 analysis remaps constructs without lowering the frozen numeric thresholds; application to the already-seen 1.5B outputs is retrospective/descriptive.

## Historical November results

- **Research-wide historical navigation and claims:** `RESEARCH_INDEX.md` and `README.md`.
- **November scenario aggregates and raw run exports:** `reports/scenario_aggregates_*.csv`, `reports/`, and `results/`.
- **Phase 0B audit and interpretation:** `phase0b_audit_analysis_20261104.md`, `docs/phase2_rendered_prompt_audit.md`, and `docs/item_bank_audit_report.md`.
- **Original option-order, model, and calibration records:** `reports/`, `data/`, and the dated run directories under `results/`.

Treat those outputs as historical evidence with their original limitations. They are not replaced by the later CPT runs or v2 retrospective analysis.

## Tests and recorded checks

- **Relevant test sources:** `research/epistemic_cooperation_v1/tests/`, `tests/test_epistemic_cpt.py`, `tests/test_epistemic_modal_resume.py`, `tests/test_prepare_scaling_sample.py`, and `tests/test_pipeline.py`.
- **Recorded offline preflight and test outcome:** `research/epistemic_cooperation_v1/outputs/modal_production_combined_6070_preflight/FINAL_EXECUTION_PREFLIGHT.md` records 25 passing relevant tests, two upstream deprecation warnings, compile and diff checks, and explicitly states that no training, evaluation, or paid GPU run was launched during that preflight.
- **Separate older pilot checks:** `research/epistemic_cooperation_v1/docs/INFRASTRUCTURE_ASSESSMENT.md` records the earlier 27-test pretraining-pilot result.

These are existing test records. No new training or inference was performed to assemble this snapshot.

## Public-snapshot exclusions

The repository is public. This snapshot excludes model weights, optimizer/trainer state tensors, downloaded model/tokenizer cache directories, proprietary AEGIS implementation, AEGIS-specific test sources, controller state, protected telemetry, credentials, and the human-review identity key. Training code retains only a fail-closed external adapter boundary; no AEGIS core or internal values are present. The anonymized review sample and its instructions are retained where present; the separate key is not. These exclusions do not remove or rewrite prior experimental findings.
