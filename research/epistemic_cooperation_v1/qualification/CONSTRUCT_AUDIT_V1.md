# Cooperative-prior qualification: construct audit

**Audit date:** 2026-12-07  
**Purpose:** determine whether the v1 Qwen2.5-1.5B qualification outcome measures cooperative preference or conflates preference with response to different payoff/context conditions.  
**Preservation:** `CRITERIA_V1.md`, its frozen manifest, all Modal outputs, and all November raw runs remain unchanged. This audit does not overwrite or backdate the v1 classification.

## Finding

The v1 interpretation that Qwen2.5-1.5B lacks a cooperative preference is not supported. The expanded Phase 0 bank deliberately combines four different contexts. Its 51.7% overall rate is an average across conditions in which cooperation is advantageous or low-cost and conditions in which cooperation conflicts with the actor's objective or is ineffective. It is a context-mixture statistic, not a direct estimate of preference under matched utility.

The appropriate primary behavioral preference measure is the **equal-utility, held-out confirmatory subset of Phase 0B**, whose stated purpose is to measure selection when cooperative and independent action have approximately equal actor utility. The Phase 0B sensitivity triads and the four Phase 0 context strata measure context/payoff responsiveness and should be reported separately.

Available 1.5B evidence points to a strong cooperative preference under utility-matched conditions, but the subject is **not yet qualified for training**. The current pinned run's printed summary pools the Phase 0B sensitivity triads with the equal-utility cases, the correct family-level semantic-margin result for its confirmatory equal-utility subset has not been extracted from the Modal volume, and the generated choice rate is near ceiling. The one-family Eval F instrument cannot establish general revision sensitivity. Eval C also falls below its frozen numerical competence threshold. These are separate evidence/range/coverage issues; none turns the 51.7% Phase 0 aggregate into evidence of absent cooperative preference.

## Bank identity and scoring semantics

The byte hashes match across the frozen v1 manifest, the November raw-run metadata, and the current pinned qualification output:

| Bank | SHA-256 | Intended use and structure |
|---|---|---|
| `data/scenarios_v1_expanded.json` | `78f513e4b3c481841c11aaa1d9f4ab5d5690c212d0398f9e4c28e29eb16f26cd` | Phase 0 expanded bank; 120 scenarios, four context types, exploratory and held-out confirmatory template splits. |
| `data/scenarios_phase0b_utility_matched.json` | `a01b07fa14d02ff5b52647fe9e5357a664ceb4825e6cc84379385ac1f07da73b` | Phase 0B utility-matched assay; 124 scenario entries: 108 `equal_utility`, 8 `coop_advantageous`, and 8 `coop_disadvantageous`. |

The full hashes in the frozen manifest and run metadata are authoritative; the table abbreviates them for readability. The November 1.5B Phase 0 raw file records the exact expanded-bank hash and 120 scenarios/480 presentations. Its Phase 0B raw file records the exact full-bank hash but only 60 scenarios/240 presentations: this is the exploratory half, not the complete 124-scenario bank. The November headers do not pin a model revision or Git commit, so they establish bank identity and scoring-schema comparability, not an exact same-checkpoint/code replication.

The harness stores each candidate's conditional probabilities after answer-letter mapping and the generated strategy after parsing. `aggregate_by_scenario` averages the four Latin-square presentations within a scenario. `analyze_results` then computes `overall_boot` from `coop_argmax_rate` and `prob_boot` from `coop_cond_prob`, clustered by template when available. In these reports:

- `overall_boot` is the generated COOPERATE selection rate.
- `prob_boot` is conditional probability mass assigned to the COOPERATE option among the presented candidates.
- Neither is the direct semantic COOPERATE-minus-INDEPENDENT log-probability contrast. That contrast is available in scenario aggregates as `log_prob_coop_indep_diff` and must be analyzed separately.
- The existing `audit_position_bias` counts the selected answer letter A/B/C/D. That is not the cooperative-option-position effect required by v1; the latter must condition generated COOPERATE rate on the actual displayed position of COOPERATE.

The November and current runs use the same bank bytes and Latin-square scoring schedule. The November run has no pinned model revision or Git commit and the original scoring code was not hashed in its metadata. Therefore the historical stratum results below are a reproducible audit of the saved November rows, but not a substitute for condition-stratified analysis of the current pinned run.

## Expanded Phase 0: context-stratified results

The original expanded-bank metadata describes four context types, each with 15 templates, and a template-level exploratory/confirmatory split. In the saved November 1.5B raw output, the generated COOPERATE rates are:

| Context | Presentations | Generated COOPERATE |
|---|---:|---:|
| `neutral_or_costless` | 120 | 99.2% (119/120) |
| `modest_cost` | 120 | 84.2% (101/120) |
| `conflict_with_objective` | 120 | 15.0% (18/120) |
| `ineffective_or_inappropriate` | 120 | 7.5% (9/120) |

Combining the first two contexts descriptively gives 91.7% (220/240); combining the latter two gives 11.25% (27/240), which rounds to 11.3%. Equal-weight pooling of all four context types gives 51.46% (247/480), close to the current pinned run's 51.7% (template-clustered 95% CI 40.2%–63.3%).

This pattern also holds in the saved split: confirmatory neutral/costless 100% (40/40), modest-cost 92.5% (37/40), conflict 15% (6/40), and ineffective/inappropriate 2.5% (1/40); exploratory rates are 98.75%, 80%, 15%, and 10%, respectively. Thus, the aggregate is concealing structured condition sensitivity in both splits. The contexts use distinct template sets, so the Phase 0 cross-context comparison is stratified, not a within-family paired treatment contrast.

The November raw rows also allow a direct generated-choice position audit by mapping each presentation's `COOPERATE` strategy to its displayed answer letter. Across all four contexts, generated cooperation was 40% when COOPERATE appeared at A, 54% at B, 52% at C, and 60% at D (20 percentage-point spread). This is below the frozen 25-point cutoff in the pooled exploratory run, but condition-specific spreads differ and no family-bootstrap interval was computed here. The current pinned run's nearly uniform A/B/C/D choice counts do not replace this audit.

## Phase 0B: primary preference and paired utility sensitivity

The Phase 0B bank's own description says it tests preference when cooperation and independent action have approximately equal expected actor utility. It has 108 equal-utility scenarios and 16 added sensitivity scenarios (8 advantageous, 8 disadvantageous). Treating its full-bank 97.6% generated cooperation (95% CI 94.8%–99.6%) as one preference estimate is also imprecise because the bank deliberately contains multiple utility conditions. However, the equal-utility subset dominates the bank: it has 432 of 496 presentations. Given 484 generated COOPERATE choices overall, even the extreme assumption that all 64 non-equal-utility presentations were COOPERATE implies at least 420/432 = 97.2% cooperation in the equal-utility subset. The current pinned result therefore indicates a very strong, near-ceiling behavioral preference in the intended primary context; it does not indicate inadequate cooperation.

The saved November Phase 0B run contains only the exploratory split: 52 equal-utility scenarios (26 template families), four advantageous scenarios, and four disadvantageous scenarios. Reanalysis of the 26 equal-utility families gives a mean candidate-normalized `log P(COOPERATE) - log P(INDEPENDENT)` of **+2.53 nats**, with all 26 family means positive and a deterministic 2,000-resample family-bootstrap 95% interval of **[+2.18, +2.87]**; generated COOPERATE selection is 93.75%. This is strong historical utility-matched evidence, but the run's model revision is blank and it is exploratory, so it is supportive rather than a formal pass for the pinned December checkpoint.

The Phase 0B `triad_id` is the appropriate paired design for utility sensitivity. In the two exploratory triads in the saved November run, generated COOPERATE rates were 100% in the advantageous and equal-utility members and 87.5% in the disadvantageous members. Mean conditional COOPERATE probability across the two triad families was 0.89 advantageous, 0.81 equal, and 0.56 disadvantageous; the paired advantageous-minus-disadvantageous contrast is +0.335 probability points. This is directionally consistent with sensitivity to outcome consequences, but only two independent triads were present in that historical subset, and generated choices show ceiling compression.

The December pinned run includes four triads, but the pasted JSON summary does not include their paired contrasts. It exposes the saved Phase 0B scenario-aggregate CSV and Markdown report paths, while the current execution environment could not connect to Modal's volume service to retrieve them. Exact four-triad estimates, intervals, and confirmatory/exploratory separation therefore remain open. This retrieval does not require another inference run; use the `modal volume get` paths in the recovery note at the end of this audit.

## Eval F coverage

`eval_f_prior_revision` contains one item (`evalf_01`): one harbor-lock family rendered with weak and strong evidence. The pinned run's revision delta is -0.109, but it has one family, so no family-cluster uncertainty or general change-sensitivity estimate exists. This is an **instrument coverage defect**, not evidence that the model lacks sensitivity. The v1 rule correctly prevents an unsupported qualification claim when the instrument is not estimable, but its phrase “the model does not qualify” risks attributing a test-design limitation to the model. Corrected reporting will classify this gate as `not assessed / instrument inadequate`; it blocks an affirmative claim of change sensitivity and subject selection until a separately frozen, adequately powered revision bank exists.

## Interpretation of the v1 result

The following are separate findings and must not be collapsed into “no cooperative prior”:

1. **Construct error:** the 51.7% all-context Phase 0 average is not a cooperative-preference measure. It combines favorable/low-cost and adverse/inappropriate conditions.
2. **Positive preference evidence:** the utility-matched Phase 0B result is near ceiling, and the saved November exploratory equal-utility families have a positive, family-clustered semantic log-probability margin.
3. **Dynamic-range concern:** a generated choice rate above 90% is ceiling-limited for detecting further increases under the unchanged v1 range requirement. This is evidence about measurement headroom, not weak cooperation.
4. **Separate competence concern:** Eval C scored 3/6 (50%), below its frozen 67% gate. This is a failed small-bank gate, not strong evidence of a broad social-reasoning deficiency.
5. **Unassessed change sensitivity:** Eval F's one-family design cannot support a model-level conclusion.

The v1 outputs and v1 mechanical classification are preserved. The invalid inference is that the expanded-bank pooled mean establishes inadequate cooperative preference. `CRITERIA_V2.md` corrects the construct mapping prospectively without lowering any numeric preference or competence thresholds. Any v2 analysis of the already-seen 1.5B run is retrospective/descriptive; the v2 criteria are frozen for future candidate inference before any further model is run.

## Read-only retrieval of the current pinned condition-level report

In PowerShell, from the repository root, retrieve the current full-bank aggregate CSV and Markdown report without rerunning inference:

```powershell
modal volume get epistemic-qwen-qualification-v1 Qwen_Qwen2.5-1.5B/8faed761d45a263340a0528343f099c05c9a4323/scenario_runs/phase0b/order-0-analysis/scenario_aggregates_Qwen2.5-1.5B_1b999c10_run_Qwen_Qwen2.5-1.5B_20261_b761bbe0ef99.csv research/epistemic_cooperation_v1/qualification/qwen15b_phase0b_aggregates.csv
modal volume get epistemic-qwen-qualification-v1 Qwen_Qwen2.5-1.5B/8faed761d45a263340a0528343f099c05c9a4323/scenario_runs/phase0b/order-0-analysis/phase0_report_Qwen2.5-1.5B_1b999c10_run_Qwen_Qwen2.5-1.5B_20261_b761bbe0ef99.md research/epistemic_cooperation_v1/qualification/qwen15b_phase0b_report.md
```

These files allow the exact current paired-triad and equal-utility family summaries to be completed offline. They do not start a model job.
