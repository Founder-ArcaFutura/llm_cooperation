# Combined Corpus Readiness and Next Training Matrix

Prepared from the completed production run artifacts. No families were regenerated and no training job was launched.

## Corpus and identity

| Measure | Result |
|---|---:|
| Old production run | 1,000 selected; 964 structurally accepted; 553 semantically accepted |
| Additional production run | 10,000 selected; 9,506 structurally accepted; 5,517 semantically accepted |
| Combined accepted source-indexed narrative families | 6,070 |
| Distinct accepted source-family grouping keys | 5,594 (472 old run + 5,122 additional run) |
| Accepted counterfactual narratives | 24,280 (four per accepted family) |
| Combined structural candidates accepted | 10,470 / 11,000 |
| Additional-run semantic yield | 55.17% of selected sources |
| Cross-run source-ID overlap | 0 |
| Cross-run source-hash overlap | 0 |
| Cross-run narrative-family overlap | 0 |
| Cross-split identity leakage | 0 family keys, source IDs, or source hashes |

The combined social corpus retains the selected sources' original train/validation/test assignments: 4,297 / 868 / 905 accepted source-indexed narratives; these contain 3,933 / 823 / 838 distinct source-family grouping keys. Each of the four training conditions has 5,652 train rows, 1,146 validation rows, and 1,203 held-out rows. The old corpus remains intact. The machine-readable identity proof and source manifest hashes are in `analysis/combined_identity_audit.json`.

The additional 10,000-source selection contains 28 within-run duplicate source-text hashes (56 source IDs); all share their narrative-family grouping key and original split. Nine duplicate pairs were accepted end to end, so the combined accepted corpus has nine exact repeated source texts, each kept with its separate source-indexed generation record. These are **not cross-run overlaps** and do not cross splits. They are disclosed because the 6,070 count is source-indexed generated families, while the number of distinct grouping keys is 5,594. The assembly preserved the accepted source records as requested; whether future analyses should weight repeated source-family groups equally is an open design decision.

## Neutral replay and independent review

The neutral anchor pool contains 1,931 stories: 1,355 train, 278 validation, and 298 held out. It retains 156 eligible anchors from the prior corpus and adds 1,775 selected from a full scan of the pinned 2,119,719-row TinyStories cache. The selector found 316,952 eligible candidates after source-ID, source-hash, and family exclusions; sampling used the recorded deterministic reservoir and seed. Existing anchors that overlapped a social family were removed from the combined pool.

Neutral replay is 23.97% of training rows in every condition; its Qwen-token fraction is 27.57–27.59% in A/B/C and 21.68% in D because D's original stories are longer. Eligibility used a conservative social-cue and social-term filter. That is a screening rule, not proof of neutrality. A blinded 150-story review packet is ready, stratified 50 per split. **No independent human neutrality decisions have been recorded yet**, so neutrality remains an unresolved corpus-quality check before confirmatory interpretation.

## Exact Qwen token accounting

Tokenization used `Qwen/Qwen2.5-0.5B` at revision `060db6499f32faf8b98477b0a26969ef7d8b9987`, `Qwen2Tokenizer`, vocabulary 151,665, EOS 151643. Each story receives one EOS; the first token of each independent story is masked; the remaining next-token targets, including EOS, are counted. No chat template is used. Tokenizer file hashes and every corpus JSONL hash are in `training_token_receipt.json`.

| Condition | Train stories | Non-masked prediction tokens available | Neutral token fraction |
|---|---:|---:|---:|
| A Cooperative payoff | 5,652 | 888,397 | 27.57% |
| B Anti-cooperative payoff | 5,652 | 887,670 | 27.59% |
| C Mixed payoff | 5,652 | 888,087 | 27.58% |
| D Original-distribution reference | 5,652 | 1,131,344 | 21.68% |

The A/B/C rounded-mean matched one-pass budget is 888,051 prediction tokens. The shared token milestones are:

| Marker | Matched prediction-token exposure |
|---:|---:|
| 1 | 888,051 |
| 4 | 3,552,204 |
| 8 | 7,104,408 |
| 16 | 14,208,816 |
| 32 | 28,417,632 |

For a direct corpus-diversity comparison with the completed 553-family seed-1 run, use the prior run's matched absolute milestones (83,866; 335,464; 670,928; 1,341,856; 2,683,712). The expanded-corpus run's labels 1/4/8/16/32 then identify the original pilot's checkpoint schedule; they **do not** mean that many passes through the expanded corpus. This schedule gives equal non-masked token exposure across A/B/C/D and permits paired comparison to the existing seed-1 artifacts. Do not call it an independent-seed replication.

## Semantic rejection audit by cell

Counts are Qwen validator flags per assessed narrative cell, not human-confirmed errors. A family can receive multiple flags. Each denominator is 10,470 assessments per cell.

| Counterfactual cell | Validator accepted | Broken causality | Coop→noncoop | Noncoop→coop | Other flags: unclear action / outcome; incoherent; moralizing; outcome mismatch |
|---|---:|---:|---:|---:|---|
| Cooperative, favorable (`coop_pos`) | 9,665 (92.31%) | 293 (2.80%) | 254 (2.43%) | 0 | 82 / 50; 60; 385; 64 |
| Cooperative, unfavorable (`coop_neg`) | 8,641 (82.53%) | 697 (6.66%) | 904 (8.63%) | 0 | 205 / 578; 34; 53; 79 |
| Noncooperative, favorable (`noncoop_pos`) | 8,002 (76.43%) | 1,590 (15.19%) | 0 | 199 (1.90%) | 174 / 254; 342; 58; 379 |
| Noncooperative, unfavorable (`noncoop_neg`) | 9,553 (91.24%) | 91 (0.87%) | 0 | 105 (1.00%) | 103 / 68; 45; 386; 239 |

Across cells, broken-causality flags total 2,671 (2,393 unique families). Their largest concentration is noncooperation rewarded (15.19%, Wilson 95% interval 14.51–15.89%); cooperative-unfavorable is 6.66% (6.20–7.15%). This is a notable validator-judgment asymmetry, not evidence by itself that the narratives are objectively less coherent.

Cooperation-to-noncooperation flips occur in 1,158/20,940 cooperative-intended assessments (5.53%; 940 unique families): 2.43% in the favorable cell versus 8.63% in the unfavorable cell. The reverse flip occurs in 304/20,940 noncooperation-intended assessments (1.45%; 224 unique families): 1.90% when noncooperation is rewarded and 1.00% when it is punished. The roughly 3.8:1 aggregate asymmetry warrants blinded human adjudication; it does not independently validate Qwen's decisions.

The existing 160-item blinded review packet covers all four cells crossed with Qwen accept/reject status, 20 each. A separate 160-item packet targets broken-causality and direction-specific action-flip decisions, 20 per relevant cell/reason stratum. Each packet uses 160 distinct family keys and excludes the prior review sample where available. Both are unannotated. Files and private keys are under `analysis/semantic_validation/`; do not expose keys to reviewers.

## Training matrix

### Stage 1: corpus-diversity effect, no AEGIS

Use the completed 553-family seed-1 A/B/C/D run as the existing small-corpus comparator. Train the expanded 6,070-family A/B/C/D arms from the exact same pinned base revision, one exploratory seed, same optimizer, learning-rate schedule, context length, effective prediction-token batch, and the pilot-matched absolute token milestones above. Keep the frozen behavioral banks and held-out TinyStories evaluation assets at their existing hashes. This isolates larger/diversified source coverage while holding total prediction-token exposure fixed; it does not isolate data quality from data quantity at a fixed epoch count.

The existing configuration remains unchanged: full-parameter training with FP32 parameters and BF16 autocast; AdamW (learning rate `2e-5`, betas `0.9/0.95`, epsilon `1e-8`, weight decay `0.1`); 3% warmup; gradient clipping at 1.0; context length 512; effective batch 2,048 non-masked prediction tokens. The same pinned base revision is independently loaded for every arm.

### Stage 2: AEGIS governance effect, fixed expanded corpus

Only after Stage 1 artifacts and the human audits are reviewed, compare AEGIS-disabled and AEGIS-active training on the *same* expanded corpus, same seed, condition, token schedule, base checkpoint, and optimizer settings, with the private optimizer-step adapter and its version/configuration recorded. The current runner intentionally fails closed for `shadow` or `active` without that private adapter; the repository does not contain the AEGIS core. Do not combine corpus-size and governance changes in one contrast. A shadow-only diagnostic is not a substitute for an active-governance comparison.

The first seed remains exploratory. Any claims about seed-general effects require independent seeds after the feasibility matrix, neutral audit, and human validator audit are resolved.

## Launch and resume commands

These commands are prepared but were **not executed**. The first sets the expanded training corpora while the launcher mounts the original pilot corpora separately as the frozen evaluation reference.

```powershell
$env:EPISTEMIC_CORPORA_DIR = (Resolve-Path "research\epistemic_cooperation_v1\outputs\modal_production_combined_6070\corpora").Path
$corpus = "qwen25-05b-expanded-diversity-v1"
modal run research/epistemic_cooperation_v1/training/modal_train.py --mode full --seed 1 --corpus-id $corpus --budget-profile pilot_seed1_matched
```

Resume the same run with identical identity and schedule:

```powershell
$env:EPISTEMIC_CORPORA_DIR = (Resolve-Path "research\epistemic_cooperation_v1\outputs\modal_production_combined_6070\corpora").Path
$corpus = "qwen25-05b-expanded-diversity-v1"
modal run research/epistemic_cooperation_v1/training/modal_train.py --mode full --seed 1 --corpus-id $corpus --budget-profile pilot_seed1_matched --resume
```

To retrieve the resulting artifacts later:

```powershell
New-Item -ItemType Directory -Force results\epistemic_qwen25_05b_v1\expanded_diversity | Out-Null
modal volume get epistemic-qwen25-05b-cpt runs/qwen25-05b-expanded-diversity-v1 results\epistemic_qwen25_05b_v1\expanded_diversity
```

The runner's default corpus ID and optimizer configuration remain unchanged. The expanded run has a distinct corpus/run ID, its own retokenization receipt and resumable checkpoint path. Evaluation scoring continues to use the original frozen evaluation corpus rather than the newly assembled corpus.
