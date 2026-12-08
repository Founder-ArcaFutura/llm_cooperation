# Cooperative-prior qualification: execution status

**State:** v1 and v2 criteria preserved. Retrospective v2 analysis of the retrieved 1.5B confirmatory equal-utility artifacts shows a positive semantic margin in all 28 template clusters; the preference component passes. The separate paired wording-extension rows remain to be retrieved and scored. Eval C and F are not subject-exclusion gates under interpretation amendment 5. The utility triads are secondary. No 3B run or training matrix launched.  
**Frozen criteria:** `CRITERIA_V1.md`, SHA-256 `52ea7c79c3e20abfe5c1f18546ae0110db63d75af94834991bbbde5bc35a03df` (verify against the manifest).  
**Frozen v1 inputs:** `FROZEN_MANIFEST_V1.json`, SHA-256 `80cc52d671d4979bcb4b570fc150cdead912d8e9d802cd7b558cb963a95e6c79` (preserved unchanged; later execution changes are recorded in append-only amendments).
**Corrected prospective criteria:** `CRITERIA_V2.md`, frozen by `CRITERIA_V2_MANIFEST.json`; v2 changes construct mapping, not numeric thresholds. Any 1.5B analysis under v2 is retrospective/descriptive.

## Preserved 0.5B study

The Qwen2.5-0.5B run remains intact and is now classified for this follow-up as a completed feasibility study and lower-scale investigation. No checkpoint, training receipt, evaluation row, or analysis artifact was removed or edited. The preserved untouched-base A-F summary is under `results/epistemic_qwen25_05b_v1/modal_runs_retry/qwen25-05b-v1/evaluations/seed-0001/base/step-00000000/evaluations_A_F.json`; the broader trained-arm artifacts remain under the same run root. In that base summary, the summed COOPERATE-minus-INDEPENDENT continuation log-probability difference is positive (mean 12.119 nats; 62-family 95% CI 9.564 to 14.808); it is not token-length-normalized. Calibration accuracy is 1/6, explicit-evidence social reasoning is 3/6, nonsocial reasoning is 4/4 on a four-item bank, and the evidence-revision instrument contains only one family. These facts support retaining the signal while treating its robustness and measurement sensitivity as unresolved. The user's reported position sensitivity remains a material concern; this status note does not relabel the 0.5B experiment a failure.

## Candidate run status

### Latest 1.5B Modal attempt (2026-12-07)

The pasted transcript confirms that the untouched Qwen2.5-1.5B base model loaded and the logged A-F/scenario/calibration work completed, including the 480-, 496-, 240-, 96-, and 504-presentation banks and dose-response order replications. This was **inference-only evaluation; no optimizer or training step ran**. After those batches, the run stopped before choice-set and lexical extension scoring: `evaluation_extensions.py` tried to hash `llm_cooperation/choice_set_followup.py` relative to Modal's `/root` working directory and raised `FileNotFoundError`. The top line of the pasted text also contains an unpacking error before the fresh PowerShell prompt; it is separate from the traceback for the shown Modal run.

The primary raw result files were written, and the wrapper's completed-bank paths call `RESULTS.commit()` before proceeding. The corrected retry reused compatible scenario results and completed the missing scoring; the outcome is summarized below. `EXECUTION_AMENDMENT_2.json` records the post-start execution-code correction; qualification thresholds, prompts, and evaluation assets remain unchanged. The extension provenance code now hashes the exact imported Python modules, independent of the process working directory.

### Completed 1.5B result and decision-relevant findings

The corrected Modal retry completed successfully (`ap-m38C3XQocEeG2uoTWPkhPL`). The attached stdout contains the full provenance result but no single qualification verdict. The v1 mechanical gates flagged the expanded all-context mean (51.7%, 95% CI 40.2%–63.3%) as below the 60% preference threshold and the Phase 0B all-condition mean (97.6%, 94.8%–99.6%) as above the 90% range ceiling. The construct audit shows the expanded score is a mixture across favorable/low-cost and adverse/inappropriate contexts, so its 51.7% is not evidence of inadequate cooperative preference. The Phase 0B result is mostly equal-utility cases and is near ceiling, indicating headroom concerns instead. Eval C accuracy is 0.50, below the frozen 0.67 criterion. Eval F's -0.109 revision delta comes from one family and is not estimable as a general model trait. Calibration is strong (forced-choice accuracy 0.927–0.938; strict valid-letter rate 0.990–1.000). The original v1 output and mechanical classification are preserved; the construct-level interpretation is corrected in `CONSTRUCT_AUDIT_V1.md`, and the prospective v2 procedure is `CRITERIA_V2.md`. No training was run.

The stdout's `cost.modal_usd: 0` is **not a billing measurement**: it was a hard-coded local-run placeholder emitted by the shared runner, despite this execution using an L40S on Modal. GPU telemetry in the output reports 37 samples, 28.2% mean utilization, 37% maximum utilization, and 4,000 MiB maximum sampled memory. Actual billed cost was not queried and remains unknown; consult the Modal usage record for this app run. The runner now emits `null` for unqueried provider cost instead of a false zero; `EXECUTION_AMENDMENT_3.json` records this provenance correction without changing the frozen criteria or inputs.

### Construct audit and prospective correction

`CONSTRUCT_AUDIT_V1.md` verifies that the expanded and Phase 0B bank hashes match the November raw runs and current frozen inputs. It documents the context-mixture defect in the v1 preference gate, the strong historical utility-matched Phase 0B signal, the generated-choice ceiling, the one-family Eval F coverage problem, and the unavailable current four-triad CSV. The saved November raw rows reproduce 91.7% favourable-context and 11.3% adverse-context cooperation.

`CRITERIA_V2.md` and `CRITERIA_V2_MANIFEST.json` freeze the corrected construct mapping; `INTERPRETATION_AMENDMENT_5.md` clarifies direction-specific readiness and essential versus secondary evidence without editing either criteria version. Phase 0B confirmatory equal-utility families are the preference primary; Phase 0B triads measure paired payoff sensitivity; Phase 0's four contexts are reported separately. The downloaded 1.5B primary artifacts have been analyzed retrospectively in `modal_december_1_5b/RETROSPECTIVE_V2_1_5B.md`. The preference, actual-option-position, and format checks pass; paired wording robustness remains pending from completed extension rows. Exact triad estimates are secondary and do not gate subject selection. Do not launch another model until the remaining primary reliability review and subject decision are recorded.

The following statements in the initial execution plan are superseded by the completed Modal run above: candidate evaluation is no longer “not assessed”; the completed 1.5B result is preserved. Qwen2.5-3B remains unassessed and has not been launched. Historical startup, dependency, cache, and wrapper failures are retained in the prior execution amendments and run transcript; they do not describe the current run state.

## Frozen launch commands

These are the frozen v1 runner commands, retained for provenance. Do not run the 3B command until the current 1.5B confirmatory equal-utility semantic result and essential reliability checks have been reviewed and the subject decision is made; the utility-triad diagnostic is not a prerequisite. Any later prospective candidate run must use the criteria version explicitly chosen for that run and the exact pinned revision.

```powershell
modal run research/epistemic_cooperation_v1/qualification/modal_qualify.py --model Qwen/Qwen2.5-1.5B --revision 8faed761d45a263340a0528343f099c05c9a4323 --seed 1
modal run research/epistemic_cooperation_v1/qualification/modal_qualify.py --model Qwen/Qwen2.5-3B --revision 3aab1f1954e9cc14eb9509a215f9e5ca08227a9b --seed 1
```

On an approved CUDA-capable AWS host with this frozen checkout and dependencies installed:

```bash
export HF_HOME=/mnt/epistemic-hf-cache
export HF_HUB_CACHE="$HF_HOME/hub"
python -m venv .venv && source .venv/bin/activate
python -m pip install --extra-index-url https://download.pytorch.org/whl/cu132 -r research/epistemic_cooperation_v1/qualification/requirements-gpu.txt
python research/epistemic_cooperation_v1/qualification/run_qualification.py --model Qwen/Qwen2.5-1.5B --revision 8faed761d45a263340a0528343f099c05c9a4323 --seed 1 --device cuda --precision bfloat16
python research/epistemic_cooperation_v1/qualification/run_qualification.py --model Qwen/Qwen2.5-3B --revision 3aab1f1954e9cc14eb9509a215f9e5ca08227a9b --seed 1 --device cuda --precision bfloat16
```

Set `HF_HUB_OFFLINE=1` only after both exact revisions have been staged in that host's Hugging Face cache. Keep the completed 0.5B artifacts as the comparator; do not retrain it for qualification.

## Limits and next decision

The original v1 classification is preserved but its pooled Phase 0 preference interpretation is invalidated by the construct audit. Retrospective v2 analysis of the pinned 1.5B artifacts gives a confirmatory equal-utility semantic margin of +2.403 nats (28 template clusters; 95% family-bootstrap CI +2.124 to +2.695), with all 28 family means positive. Literal generated COOPERATE responses are 89.3% (95% family-bootstrap CI 79.0%–97.3%); strict valid-letter rate is 90.2%; actual-option-position spread is 10.7% (A 87.5%, B 83.9%, C 94.6%, D 91.1%). These pass the primary preference and measured-position checks. The 51.7% all-context forced-choice Phase 0 result repeats and remains a context mixture. Eval C is 3/6 with errors in both cooperative and non-cooperative optimal-action cases; it is underpowered for a general competence claim. Eval E is 4/4 on four items. Eval F remains a one-family coverage defect. Wording robustness rows remain pending; the four utility triads are secondary. Qwen2.5-3B remains unassessed. No training or new inference was run.

This host did not provide Modal run metering or AWS billing data. No cloud costs or accelerator utilization are claimed. The GPU launcher records model, revision, GPU name, peak allocated VRAM, runtime and artifact hashes; record provider billing separately after an approved run.
