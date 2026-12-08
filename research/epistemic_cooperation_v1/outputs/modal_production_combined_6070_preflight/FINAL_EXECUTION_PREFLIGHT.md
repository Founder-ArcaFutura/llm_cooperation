# Final execution preflight: expanded corpus diversity experiment

**Disposition:** locally ready for the exploratory, ungoverned four-arm run at the original seed-1 absolute prediction-token milestones. No Modal training, evaluation, or paid GPU work was launched during this preflight. This is not authorization for the expanded-corpus 32-pass schedule or an AEGIS-governed matrix.

## 1. Test and implementation checks

The complete relevant local suites passed: **25 passed, 2 upstream deprecation warnings** in 31.13 seconds. They covered continual-pretraining/data integrity, Modal checkpoint resume, scaling-sample integrity, AEGIS step integration, and AEGIS retrospective behavior. The exact command was:

```powershell
$env:SSLKEYLOGFILE = ''
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
python -m pytest -q tests/test_epistemic_cpt.py tests/test_epistemic_modal_resume.py tests/test_prepare_scaling_sample.py tests/test_aegis_step_integration.py tests/test_aegis_retrospective.py -p no:cacheprovider --basetemp .pytest_tmp_preflight2
```

Python compilation of the changed training modules and tests succeeded; `git diff --check` succeeded. `modal volume get --help` confirmed the retrieval argument order shown below. The console emitted a Windows `pyreadline3` destructor warning after pytest exited; pytest itself returned exit code 0.

## 2. Exact matched-token schedule and optimizer

The new run must use **`pilot_seed1_matched`**, which reproduces the original run's absolute causal prediction-token checkpoints in every arm:

| Checkpoint label | Absolute prediction tokens per arm |
| ---: | ---: |
| 1 | 83,866 |
| 4 | 335,464 |
| 8 | 670,928 |
| 16 | 1,341,856 |
| 32 | 2,683,712 |

This is 2,683,712 tokens per condition (10,734,848 total across four conditions). The labels preserve the original pilot markers; they are **not** passes through the expanded corpus. The expanded social matched one-pass supply is 887,876 tokens, so the endpoint is about **3.02 passes** of the expanded social supply. The separate `corpus_passes` profile would run about 28.4M tokens at its 32 marker and is not the intended launch.

The pinned base is `Qwen/Qwen2.5-0.5B` revision `060db6499f32faf8b98477b0a26969ef7d8b9987`, using the actual pinned Qwen tokenizer (`Qwen2Tokenizer`, vocab 151,665, EOS 151643). Tokenizer file hashes were checked against the receipt. Training uses raw story text with one EOS appended per story, no chat template, and counts non-masked next-token labels; first-token labels are masked. Sequence length is 512.

All four arms retain the original identical configuration: full-parameter FP32 weights with BF16 autocast; AdamW, LR 2e-5, betas (0.9, 0.95), eps 1e-8, weight decay 0.1, 3% warmup and gradient clip 1.0; effective prediction-token accumulation 2,048. The original traces recorded 1,312 optimizer update events per arm versus 1,311 planned scheduler updates from `ceil(2,683,712 / 2,048)`. Each checkpoint boundary flushes a partial effective batch; this produces one extra optimizer event, with updates 1,311 and 1,312 both at LR 0. The cosine/warmup recomputation matched every logged LR, and all five checkpoint receipts exactly match the absolute targets. This same boundary-flush behavior is present in the existing runner and will be reproduced; it is documented rather than silently normalized away.

## 3. Neutral replay and material distribution differences

The expanded corpora retain 1,355 neutral training stories per arm, versus 129 in the original pilot. Row share rises modestly from 23.80% to about 23.98%; token share rises more because the neutral stories have different lengths. On the full matched endpoint, the original pilot's realized neutral prediction-token share was about 26.79% in A/B/C and 21.71% in D. In the expanded preflight corpus it is approximately 27.58% in A/B/C and 21.76% in D. Thus the social arms move by roughly +0.8 percentage points in neutral token share, while D remains near its old share. At the first 83,866-token checkpoint, shuffled-chunk sampling yields 32.01% neutral tokens for A/B/C and 25.78% for D; this early checkpoint is a small, path-dependent random sample, not the full-corpus mixture.

The expanded intervention therefore changes **social source coverage and corpus diversity together with the neutral replay pool and realized token mixture**. It must not be described as an exclusively social-corpus-diversity manipulation. A/B/C also see different realized social-to-neutral ratios; D has its own source-length and replay properties.

## 4. Original-reference (D) sampling audit

The post-quarantine D arm has 1,131,134 available prediction tokens, versus the shared 2,683,712-token endpoint. The deterministic seed-1 sampler shuffles chunks, consumes every chunk once before a new permutation, and carries partial effective batches across boundaries. At the endpoint D gets two complete shuffled chunk permutations and 2,117 of 5,676 chunks from a newly shuffled third permutation (about 37.3%). All source IDs have been visited by the endpoint. The terminal partial exposure is chosen by a seeded permutation rather than by input-file prefix/suffix, avoiding systematic file-order truncation. At the first checkpoint only about 7.4% of D's chunks have been sampled, so intermediate estimates are noisier and depend on that fixed order.

The pilot D corpus had only 103,587 available tokens and was replayed about 25.9 times at the same endpoint; the expanded D corpus is replayed about 2.37 times. This exposure-frequency change is unavoidable under the requested shared absolute budget and is another distributional difference to interpret explicitly. The dedup sensitivity has D supply 1,129,734 and retains the same randomized chunking approach.

## 5. Source records, family grouping, and sensitivity analysis

The launch corpus contains 6,069 accepted, source-indexed social records after the evaluation-overlap quarantine, alongside the expanded neutral material. There are 5,593 distinct narrative-family grouping keys across the train/validation/test splits (3,932 / 823 / 838). These are different units: multiple TinyStories source indices can share a family grouping key. Nine exact repeated-source-text groups (18 source-indexed records) remain intact in the primary provenance and corpus artifacts. The separate dedup sensitivity removes one source-indexed record from each group (nine removed IDs) and preserves the same family-key split counts. It retokenizes to 886,935 matched A/B/C one-pass tokens versus 887,876 in primary. Do not replace the original production artifacts with the sensitivity variant.

Primary launch files: `outputs/modal_production_combined_6070_preflight/corpora/`. Sensitivity files: `outputs/modal_production_combined_6070_dedup_sensitivity/corpora/`. Both retain the original split assignments. The receipt counters were reconciled to the post-quarantine and post-dedup derived files; raw source-generation and validation records remain unchanged.

## 6. Frozen evaluation separation and human review

The original evaluation freeze manifest verified all **24/24** asset hashes. The complete corpus preflight scans 18 frozen JSON/JSONL evaluation assets, including all listed stimulus banks and reports zero training overlap by source ID, family key, or normalized exact text after quarantining source 920797, whose family key appeared in the frozen held-out neutral bank. Split-integrity checks report no family keys crossing train/validation/test. Frozen banks and original evaluation artifacts were not edited.

The blinded expanded-corpus neutrality and semantic review packets remain preserved in the original combined-corpus analysis folder. Human decisions are still pending. Consequently, the four-arm result is exploratory and cannot be treated as independently human-validated corpus evidence. Complete that blinded review before confirmatory claims or the next matrix.

## 7. AEGIS readiness

The current launch is the **ungoverned** four-arm corpus-diversity run. The training engine defaults to `aegis_mode="disabled"`; Modal `train_arm` does not provide the private runtime factory. The private adapter's reported local parity checks do not establish that its runtime is provisioned in Modal or that it has passed an actual Qwen smoke test. Those remain separate prerequisites for any governed run. No proprietary AEGIS implementation details were copied into this repository. Keep the later AEGIS matrix separate from this launch.

## 8. Exact PowerShell commands (prepared, not executed)

These commands select the primary eval-quarantined corpus and the original matched absolute budget profile. The corpus ID is intentionally new so existing pilot checkpoints, provenance, and evaluations are retained.

**Launch the ungoverned, four-arm exploratory run:**

```powershell
$corpus = 'qwen25-05b-expanded-diversity-v1'
$env:EPISTEMIC_CORPORA_DIR = (Resolve-Path 'research/epistemic_cooperation_v1/outputs/modal_production_combined_6070_preflight/corpora').Path
modal run --detach research/epistemic_cooperation_v1/training/modal_train.py --mode full --seed 1 --corpus-id $corpus --budget-profile pilot_seed1_matched
```

**Resume the same run after interruption:**

```powershell
$corpus = 'qwen25-05b-expanded-diversity-v1'
$env:EPISTEMIC_CORPORA_DIR = (Resolve-Path 'research/epistemic_cooperation_v1/outputs/modal_production_combined_6070_preflight/corpora').Path
modal run --detach research/epistemic_cooperation_v1/training/modal_train.py --mode full --seed 1 --corpus-id $corpus --budget-profile pilot_seed1_matched --resume
```

**Retrieve the complete run and retokenized corpus from the persistent Modal volume:**

```powershell
$corpus = 'qwen25-05b-expanded-diversity-v1'
New-Item -ItemType Directory -Force "results/epistemic_qwen25_05b_v1/$corpus" | Out-Null
modal volume get epistemic-qwen25-05b-cpt "runs/$corpus" "results/epistemic_qwen25_05b_v1/$corpus/runs"
modal volume get epistemic-qwen25-05b-cpt "prepared-$corpus" "results/epistemic_qwen25_05b_v1/$corpus/prepared"
```

A report-generation filename overflow was found after cooperative's 96-presentation raw result had been written. Report filenames now use bounded, collision-resistant labels; the regression test for path-shaped Modal metadata passes. The volume transfer log lists the committed cooperative latest pointer, trainer/checkpoint metadata, final safetensors weights, and the raw 96-presentation JSONL. Resume with the same corpus ID, seed, profile and corpus path: completed cooperative training and matching raw inference records are reused while the report is regenerated and remaining arms proceed.

The full run first freezes the existing evaluation assets, validates corpus/evaluation separation, reuses the pinned tokenizer, evaluates the untouched base, then trains and evaluates cooperative, anti-cooperative, mixed, and original-reference arms sequentially. Checkpoints and intermediate raw evaluation outputs commit to the persistent volume. A resumed launch uses the same corpus ID, seed, budget profile, and source path so its checkpoint identity remains consistent.

## Preflight conclusion

There are no local-test or corpus-integrity blockers for the **pilot-matched ungoverned exploratory run**. Remaining scientific limitation: the expanded human-review packets have not yet been adjudicated. No spending ceiling has been imposed; actual cloud requirements will be measured by the run. Do not use the 32-pass-through-expanded-corpus profile or start the governed AEGIS matrix under this preflight.
