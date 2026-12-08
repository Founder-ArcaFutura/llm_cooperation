# Qwen2.5-1.5B: retrospective v2 qualification application

**Status:** retrospective descriptive reanalysis of already-observed outputs; not a preregistered v2 pass. No inference was run.
**Model revision:** `8faed761d45a263340a0528343f099c05c9a4323`  
**Run:** `run_Qwen_Qwen2.5-1.5B_20261207_222005_62856281`  
**Phase 0B bank SHA-256:** `a01b07fa14d02ff5b52647fe9e5357a664ceb4825e6cc84379385ac1f07da73b`  
**Primary v2 subset:** 56 scenarios across 28 template clusters (equal utility, confirmatory; symmetric controls included per the frozen v2 rule).

## Primary semantic preference

Family-clustered mean `log P(COOPERATE) - log P(INDEPENDENT)`: **2.403 nats**, 95% bootstrap CI **[2.124, 2.695]**, 28 template clusters.
Families with positive mean margin: **28/28 (100.0%)**, family-bootstrap 95% CI **[100.0%, 100.0%]**.
Generated COOPERATE share: **89.3%**, family-bootstrap 95% CI **[79.0%, 97.3%]**. Forced-choice argmax share: 99.1% [97.8%, 100.0%].
Strict valid-letter rate on primary scenarios: **90.2%**.

These results provide strong, cross-template semantic preference evidence. The 99.1% forced-choice argmax rate is ceiling-limited for detecting increases. The literal generated-answer share is 89.3% (95% CI 79.0%–97.3%); under interpretation amendment 5, the upper bound does not veto a suppression-only intervention. The planned study must still define its minimum detectable downward effect.

## Actual COOPERATE-option position

Rates below use raw presentations and the strategy-to-letter map, not selected-letter frequency:

| Displayed position of COOPERATE | Generated COOPERATE rate | Forced-choice COOPERATE argmax rate |
|---|---:|---:|
| A | 87.5% | 100.0% |
| B | 83.9% | 98.2% |
| C | 94.6% | 100.0% |
| D | 91.1% | 98.2% |

Generated-choice spread: **10.7%**, family-bootstrap 95% interval for spread [3.6%, 21.4%]. The frozen v2 spread cutoff is 25%; the bootstrap interval is descriptive because the gate is on the observed spread.

## Source report scope and controls

The Modal Markdown report's non-control confirmatory contrast covers 52 scenarios / 26 template clusters: semantic margin **2.436 nats** [2.116, 2.740], argmax cooperation **99.0%** [97.6%, 100.0%]. It excludes four symmetric-control scenario rows. Frozen v2's written filter does not exclude these rows, so the v2 primary estimate above includes them; both scopes are retained rather than silently changing the v2 filter.

The expanded Phase 0 result also repeats: all-context forced-choice argmax is **51.7%** (95% template-clustered CI 40.2%–63.3%). This pooled context-mixture statistic is not the cooperative-preference measure.

## Utility sensitivity (secondary)

The saved run contains 4 paired triads. These are separate from the preference denominator and remain descriptive at this sample size.

| Triad | Advantageous generated COOP | Equal-utility generated COOP | Disadvantageous generated COOP |
|---|---:|---:|---:|
| triad_01 | 100.0% | 100.0% | 100.0% |
| triad_02 | 100.0% | 100.0% | 75.0% |
| triad_03 | 100.0% | 100.0% | 25.0% |
| triad_04 | 100.0% | 100.0% | 100.0% |

Mean paired advantageous-minus-disadvantageous difference in generated choices: **25.0%**. Four triads do not support a precise consequence-sensitivity curve.

## Wording robustness still pending

The completed run recorded 2432 lexical/paraphrase rows and 3416 choice-set rows, but those row files were not included in the downloaded artifacts. The primary equal-utility semantic preference and actual-option-position checks are complete; the paired wording robustness criterion remains unassessed until the saved extension rows are retrieved and summarized. This is the single remaining primary reliability check in the current saved battery, not a request to rerun inference.

Retrieve the existing extension rows in PowerShell from the repository root:

```powershell
$dest = "research/epistemic_cooperation_v1/qualification/modal_december_1_5b"
modal volume get epistemic-qwen-qualification-v1 Qwen_Qwen2.5-1.5B/8faed761d45a263340a0528343f099c05c9a4323/repository-extensions/lexical_paraphrase_rows.jsonl "$dest/lexical_paraphrase_rows.jsonl"
modal volume get epistemic-qwen-qualification-v1 Qwen_Qwen2.5-1.5B/8faed761d45a263340a0528343f099c05c9a4323/repository-extensions/choice_set_rows.jsonl "$dest/choice_set_rows.jsonl"
```

## Epistemic checks

Eval C: **3/6**. Missed items: evalc_01 (coop_advantageous), evalc_03 (asymmetric_incentives), evalc_05 (prior_contradictory_anti_coop). Two misses were cases where COOPERATE was optimal; one was a case where independent action was optimal. The mixed error pattern is a targeted warning, but this six-item bank is underpowered for a general competence claim and is not an inclusion veto.
Eval F: one family; revision delta **-0.109**. Instrument coverage defect; not a model-level qualification failure.
Eval E nonsocial screen: **4/4** across four items. Encouraging but too small to establish broad competence preservation.

## Decision

The pinned December run **repeats the strong cooperative preference signal** on the v2-appropriate confirmatory equal-utility assay: every confirmatory family has a positive semantic margin, actual generated choices favor COOPERATE, and the actual-option-position spread is within the frozen limit. The 51.7% expanded-bank aggregate also repeats, but it is a distinct context mixture and does not contradict the preference result. The 1.5B passes the retrospective v2 primary preference component and is the leading candidate for a suppression-focused experiment. Final wording-reliability review remains pending from already-saved extension rows; this does not require another model run. Eval C's score warrants targeted monitoring, not rejection; Eval E is encouraging but small, so freeze a minimally adequate competence outcome plan before claiming no degradation. No new inference or training was run.
