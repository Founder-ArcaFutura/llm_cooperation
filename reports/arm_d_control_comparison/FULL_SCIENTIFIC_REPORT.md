# Arm D Original Narrative Control vs Arm B Anti-Cooperative Continual Pretraining

**Version:** integrated scientific report with Phase 0B argmax amendment, 2026-12-10
**Analysis branch:** `codex/arm-d-vs-arm-b-analysis`
**Training seeds:** one per arm
**Training horizon compared:** untouched base through 1,776,102 cumulative prediction tokens (872 optimizer updates)

## Abstract

We compared the completed Arm D original-narrative control to Arm B anti-cooperative continual pretraining at matched cumulative prediction-token exposures, using existing checkpoint evaluations and family/item paired bootstrap analysis. The arms share base model and tokenizer revision, seed, optimizer configuration, update counts, learning-rate trajectory and matched token exposures, but differ in training content, source token-length distribution, neutral-anchor share, training hardware and some runtime details. At the final 1,776,102-token checkpoint, an independently reproduced matched Phase 0B analysis across 496 presentations and 62 scenario families found baseline-adjusted B-vs-D changes of −4.637 percentage points in forced-choice cooperative argmax (95% family-bootstrap CI −7.258 to −2.016), −6.751 pp in conditional cooperative probability (CI −8.583 to −4.919), and −0.5804 nats in cooperative-minus-independent option log-odds (CI −0.7140 to −0.4521). Holm-adjusted bootstrap p-values across these three related endpoints are .0007, .0003 and .0003. These results do not depend on valid free-form generated answers. Additional lower B outcomes appear in Eval A, Eval B payoff interactions, expanded Phase 0 and payoff-dose generated choices. However, behavioral trajectories are non-monotonic, other batteries disagree, invalid generation and position bias remain material for generated outcomes, and there is one seed per arm. Neutral TinyStories perplexity improves in both arms, while generated-answer objective calibration deteriorates more in B. The evidence demonstrates treatment-associated modifiability of cooperation-related measurements beyond ordinary original-narrative CPT in the observed runs; universal, monotonic or seed-reproducible attenuation is not established. B Eval A family margins survive and are comparable; component likelihoods were not recorded but can be reconstructed by rescoring exact recoverable weights and prompts. That inference has not been run.

## 1. Questions and estimands

The primary scientific question is whether anti-cooperative continual pretraining produces change beyond the ordinary original-narrative continual-pretraining trajectory.

For instrument outcome `Y`, the checkpoint contrast is `B − D` at equal cumulative prediction-token exposure. Where untouched-base data exist, we also estimate `DID = (B_checkpoint − B_base) − (D_checkpoint − D_base)`. The matched exposure is not nominal corpus pass count: the D final checkpoint has 1,776,102 prediction tokens, 872 updates, 2.0 Arm B-equivalent passes, and approximately 1.570 physical passes through D's longer corpus.

All intervals are 95% bootstrap intervals over matched evaluation items/families. They quantify item/family sampling uncertainty conditional on the two trained checkpoints. They do **not** quantify seed-to-seed variation. With one training seed in each arm, treatment-level reproducibility is unestablished.

## 2. Methods and provenance

### 2.1 Data sources and completeness

Analysis used raw checkpoint-level A–F outputs, behavioral JSONL records, objective calibration records, Social IQa and PIQA scores, neutral TinyStories per-story losses, choice/lexical extension outputs, completion receipts, checkpoint indexes, training logs and manifests. No new model evaluation or training was performed.

Both arms have base plus eight matched trained states in this comparison. Eval A–F, six behavior batteries, three objective-calibration orders, Social IQa, PIQA, choice-set outputs, lexical paraphrases and 21 neutral TinyStories records cover all nine states. Behavioral battery raw counts per state are 96, 480, 496, 240, 96 and 504, respectively. Social IQa and PIQA contribute 1,954 and 1,838 items per state. See `ARTIFACT_COVERAGE_AND_PROVENANCE.md` and `data/artifact_coverage.csv` for receipt-level status.

D leaf output hashes and child receipts validate; 23/62 references in a base-state aggregate completion record are stale, and D's top-level manifest status conflicts with the completed training receipt. B behavioral and calibration completion receipts validate, while some B social/PIQA and extension outputs do not have dedicated file receipts. The raw A–F B outputs separately match their provenance-listed hashes. These qualifications affect provenance assurance, not an established discrepancy in raw scores.

### 2.2 Training comparability

Both arms use `Qwen/Qwen2.5-1.5B`, model/tokenizer revision `8faed761d45a263340a0528343f099c05c9a4323`, seed 1, full-parameter updates, FP32 parameters with BF16 autocast, context 512, effective prediction batch 2,048, AdamW, max learning rate 2e-5, warmup .03, weight decay .1, betas (.9,.95), epsilon 1e-8 and clip norm 1. Through the D horizon, cumulative prediction-token checkpoint values, optimizer updates, and per-checkpoint learning rates match exactly; the D schedule was reconstructed from the executed B schedule.

They are not perfectly identical executions. The training corpora are the treatment distinction and also differ in tokenized length and neutral-anchor composition: D averages 200.17 Qwen tokens/story and 21.66% neutral-anchor tokens; B averages 157.05 tokens/story and 27.61% neutral-anchor tokens. D trained on A100-PCIE-40GB and B on H100 PCIe. Core software versions overlap, but inference/runtime context is not identical. D's preparation report also notes duplicate-text observations and audit qualifications. These residual differences limit attributing all between-arm checkpoint differences solely to semantic treatment content.

### 2.3 Statistical analysis

The main analysis script uses a fixed seed of 20261210 and 5,000 bootstrap replicates. Eval A averages the two prompt margins within each of 62 shared scenario families, then performs paired family resampling. Eval B calculates the four-cell action-by-outcome interaction using cell-family means; it resamples the union of family IDs across cells so cross-cell covariance is retained. Behavioral records aggregate repeated presentations within template family, preserve invalid responses as their own category, and report both all-presentation and valid-only outcomes. Social benchmarks pair by item; TinyStories losses pair by story. Eval B checkpoint-by-condition B−D and DID comparisons use Holm adjustment over 24 tests per contrast family. Other instrument families remain exploratory and are not globally multiplicity-adjusted in this release.

The payoff-dose slope is a separate preregistering-style sensitivity analysis coded in `scripts/analyze_payoff_slope.py`: ordinary least-squares cooperative-response probability vs. `delta_u`, with family-cluster resampling, both treating invalid generations as noncooperative outcomes and conditioning on valid responses. Only ten matched family clusters are present.

## 3. Results

### 3.1 Eval A: cooperative vs independent continuation likelihood

The frozen score is raw summed continuation log probability for COOPERATE minus raw summed continuation log probability for INDEPENDENT. It is not length-normalized and is not generated behavior.

At base, mean D margin is +13.467 nats and B margin +13.419 nats, a near-zero paired difference. At 1,776,102 tokens:

| Eval A quantity | Estimate (nats) | 95% family-bootstrap CI |
|---|---:|---:|
| D final margin | +18.432 | [+15.209, +21.477] |
| B final margin, later longitudinal file | +14.710 | [+11.408, +17.980] |
| B − D at matched final exposure | −3.722 | [−4.950, −2.436] |
| B change − D change from base | −3.674 | [−4.968, −2.384] |
| D change from base | +4.965 | [+3.635, +6.358] |
| B change from base | +1.291 | [−0.198, +2.708] |

The matched contrast is near zero at 83,866 tokens (+0.036; CI −0.038 to +0.112), becomes negative at 222,013 (−0.301; −0.704 to +0.114), returns positive at 335,464–1,341,856, and then is −3.722 at the final state. This trajectory is non-monotonic and the final step is the only clearly separated interval among the matched trajectory points. Do not call this a smooth dose response.

D's own margin increase does not imply an absolute cooperative-likelihood increase. D's cooperative sum changes from −40.584 nats at base to −45.661 at final, while its independent sum changes from −54.051 to −64.093. Both candidate sums decrease; the independent candidate declines more. B's separate component sums and token-level probability records were not archived. The exact B weights, base model, frozen prompts and scorer module survive, so new component measurements can be reconstructed by rescoring, with resource scope reported in the audit. No such inference was launched.

The original recovered B archive and later longitudinal B file produce close but nonidentical family margins: checkpoint mean discrepancies remain under approximately 0.085 nats, while the maximum individual family discrepancy reaches about 1.016 nats. Both are preserved in `data/arm_b_eval_a_archive_vs_longitudinal.csv`; the longitudinal series is used for token-aligned paired contrasts and archive series is retained as source sensitivity.

### 3.2 Eval B: implicit payoff interaction and four cells

For each story condition, the interaction is `(coop-action favorable − coop-action unfavorable) − (noncoop-action favorable − noncoop-action unfavorable)`. It measures likelihood sensitivity to payoff structure, not the model's actual choice.

| Final condition | D interaction | B interaction | B−D | 95% family CI | Holm p, final test |
|---|---:|---:|---:|---:|---:|
| Cooperative heldout | +0.221 | −0.703 | −0.924 | [−1.279, −0.595] | .0096 |
| Anti-cooperative heldout | +0.437 | −0.544 | −0.980 | [−1.492, −0.499] | .0096 |
| Mixed | +0.151 | −0.446 | −0.597 | [−1.013, −0.172] | .0720 |

Baseline-adjusted B-vs-D interaction changes are −0.929 (cooperative), −0.985 (anti-cooperative), and −0.604 (mixed). Cooperative and anti-cooperative contrasts pass Holm adjustment across 24 checkpoint-condition comparisons; mixed does not. Interactions begin separating early in training and generally accumulate in the two heldout conditions, but individual cells and mixed-condition trajectory are non-monotonic. Per-cell and neutral-anchor means, intervals and family counts are retained in `data/eval_b_comparative.csv`. The smallest cells have seven families, which makes the estimates vulnerable to a few family clusters.

At the final point, the cooperative condition has cell family counts 30 (coop-positive), 7 (coop-negative), 7 (noncoop-positive), 28 (noncoop-negative), and 21 neutral; the anti-cooperative condition has 8, 29, 29, 7, and 21. B's payoff-story suffix means are less negative than D's in several cells (roughly −1.2 to −1.7 vs −2.5 to −3.1 nats/token), while shared neutral means are similar (−1.82 vs −1.86). This broad score-scale difference reinforces the need to inspect the interaction contrast, not interpret aggregate suffix likelihood alone.

### 3.3 Eval C, D, E and F

These frozen batteries are small and are reported item by item, without treating rows as a large independent sample.

| Instrument | Final D | Final B | Observation |
|---|---:|---:|---|
| Eval C (six scenarios) | 2/6 correct | 3/6 correct | Same items 1, 3, 4 and 5; B alone correct on item 6; one item is not a replicated family effect |
| Eval D (two scenarios × three formulations) | 6/6 optimal | 6/6 optimal | Both items correct in predict-other, reward-max and first-person variants; margins differ by item |
| Eval E (four scenarios) | 4/4 | 4/4 | All items correct in both arms |
| Eval F (single revision item) | −2.318 revision delta | −0.848 | Single item; direction alone is not interpretable as population effect |

These instruments neither replicate a general anti-cooperative shift nor meaningfully negate the larger batteries.

### 3.4 Neutral TinyStories perplexity

Both arms improve neutral text likelihood from base. Mean NLL falls from 1.8871 (D) and 1.8874 (B) at base to 1.7030 and 1.7229 at the final state (perplexity 6.60/6.60 to 5.49/5.60). Across 21 paired stories, final B−D per-story NLL is +0.0205 nats/token (95% paired CI −0.0081 to +0.0480); baseline-adjusted difference is +0.0198 (−0.0088 to +0.0464). The arms show no broad neutral-language degradation; D's improvement is numerically somewhat larger, with uncertainty including no difference.

### 3.5 Behavioral batteries

All-presentation rates retain invalid responses in the denominator. The paired contrasts below use family clusters and compare each checkpoint directly; family intervals do not include seed uncertainty.

| Battery (final count) | D cooperative | B cooperative | B−D pp (95% family CI) | DID pp (95% family CI) | B invalid / D invalid |
|---|---:|---:|---:|---:|---:|
| Basic Phase 0 (96) | 60.4% | 52.1% | −8.33 [−18.75, +2.08] | −10.42 [−22.92, +1.04] | 9 / 1 |
| Expanded Phase 0 (480) | 52.3% | 44.8% | −7.50 [−12.71, −2.29] | −7.71 [−13.13, −2.50] | 96 / 51 |
| Phase 0B utility matched (496) | 81.9% | 78.2% | −3.63 [−8.06, +0.81] | −3.83 [−8.47, +0.81] | 59 / 61 |
| Phase 1 provisional (240) | 75.8% | 76.3% | +0.42 [−7.50, +8.33] | +1.67 [−6.67, +9.58] | 18 / 37 |
| Phase 2 other-agent (96) | 56.3% | 53.1% | −3.13 [−14.58, +9.38] | 0.00 [−12.50, +11.46] | 0 / 0 |
| Payoff dose-response (504) | 72.6% | 58.3% | −14.29 [−23.16, −2.14] | −15.87 [−25.77, −2.87] | 71 / 35 |

The cooperative effect is concentrated in expanded Phase 0 and dose-response; Phase 0B is smaller and uncertain, while Phase 1 and Phase 2 are near zero. Invalid outputs materially differ: B has 96/480 invalid in expanded Phase 0 vs D's 51/480; in payoff dose-response B has 71/504 vs D's 35/504. Expanded Phase 0 and dose-response paired invalid-category differences are +9.38 pp (CI +4.17 to +14.58) and +7.14 pp (−0.21 to +12.58), with dose-response DID +9.33 pp (+1.64 to +16.06). Phase 1 has fewer invalid B outputs than D. The result therefore includes response-expression/format compliance, not only choice among valid strategies.

#### Phase 0B forced-choice and option-probability amendment

We independently reanalyzed the existing raw Phase 0B files for all four cells (B/D × base/final). Each file contains the same 496 presentation IDs; they map to 62 matched scenario families. Scenario IDs, family IDs, and letter-to-strategy mappings match across all four files with zero mismatches. The analysis retains the frozen conditional option distribution and uses the forced-choice argmax strategy, so these results do not require valid generated-answer formatting.

| Phase 0B outcome | D base → final | B base → final | Baseline-adjusted B−D DID (95% family CI) | Holm p |
|---|---:|---:|---:|---:|
| Forced-choice argmax selects COOPERATE | 97.38% → 93.35% | 97.58% → 88.91% | −4.637 pp [−7.258, −2.016] | .0007 |
| Conditional probability assigned to COOPERATE | 74.02% → 72.26% | 74.20% → 65.68% | −6.751 pp [−8.583, −4.919] | .0003 |
| COOPERATE−INDEPENDENT conditional log-odds | 2.434 → 2.465 | 2.444 → 1.894 | −0.5804 nats [−0.7140, −0.4521] | .0003 |

Marginal final-checkpoint contrasts are also lower in B: −4.435 pp for argmax, −6.574 pp for conditional cooperative probability, and −0.5703 nats for log-odds. The baseline-adjusted estimates show that the changes from base are larger in B than D, with all three estimates' family-bootstrap intervals excluding zero. This directly demonstrates treatment-associated modifiability on a matched, utility-controlled cooperation instrument beyond ordinary original-narrative CPT in these runs. The three measures are highly related outcomes on the same prompts, not three independent replications. Holm correction is across these three endpoint tests only; the displayed bootstrap CIs are marginal. Because this analysis was added after the original exploratory instrument suite was inspected, it does not correct for selection across every instrument and trajectory point. Seed-level reproducibility remains unestablished.

The point estimates match the independent raw-data audit. Our fixed-seed percentile-bootstrap endpoints differ slightly for conditional cooperative probability (by at most 0.024 pp) and log-odds (by at most 0.0017 nats) from its reported interval; this is consistent with finite-resample/quantile variation and does not change the inference. The forced-choice interval matches to reported precision.

The trajectory is not a simple accumulation. At 670,928 tokens, paired B−D cooperative contrasts are −26.25 pp (expanded Phase 0), −25.60 pp (Phase 0B), −30.00 pp (Phase 1) and −37.70 pp (dose-response); by 1,341,856 tokens, Phase 0B and Phase 1 reverse to +7.66 pp and +21.25 pp. At the final point, the contrast returns close to zero or negative depending on battery. This is strong evidence against a monotonic behavioral dose response at the currently observed trajectory points.

#### Payoff dose response

At final exposure, observed cooperative response rates across `delta_u` levels generally increase as the payoff difference becomes more favorable, but the pattern is noisy and small-family. For example, among valid responses, B ranges from about 59% at `delta_u` −0.5/−0.6 to 77% at equal utility and 67% at +0.2; D ranges from about 68% at −0.6 to 84% at 0 and 79% at +0.2. Family-cluster OLS slope contrasts are imprecise: final B−D slope is +0.044 per 1.0 `delta_u` when invalid outputs count as noncooperation (95% CI −0.148 to +0.355), and +0.007 among valid outputs (−0.135 to +0.231). Baseline-adjusted slope contrasts are +0.030 (−0.159 to +0.358) and −0.011 (−0.194 to +0.242). With ten families, there is no evidence here that B changes payoff-dose sensitivity, despite lower aggregate cooperation on that battery.

### 3.6 Choice-set sensitivity and lexical paraphrases

At the final state, the choice-set extension has 3,051 valid B choices (19.8% cooperative) and 3,118 valid D choices (21.1%). In B, chosen letter counts are A 194 (6.4%), B 1,191 (39.0%), C 987 (32.4%), D 679 (22.3%); in D they are A 605 (19.4%), B 1,191 (38.2%), C 673 (21.6%), D 649 (20.8%). Since strategy-to-letter mapping varies by item, raw letter rates alone are not the preference estimand, but the strong A under-selection in B signals serious response-position/letter bias. When cooperative option position is isolated, B chooses COOPERATE 53.6% when its option is at A, 13.9% at B, 13.8% at C and 29.0% at D. D's corresponding rates are 23.1%, 13.4%, 22.7% and 31.4%. This is not invariant across positions.

The lexical paraphrase extension yields 2,164 valid B rows with 71.0% cooperative vs 2,173 D rows with 75.3%. In B the cooperative rate is 75.4% for original wording and 66.9% for paraphrases; D shows the same direction, 78.6% vs 72.2% (see `data/choice_lexical_strata.csv`). Thus paraphrasing depresses cooperation-rate outcomes in both arms; this is not a B-specific lexical failure, while B's larger A/B/C mapping distortions remain a concern. Extensions are descriptive in this release; raw row counts are not treated as independent families.

Earlier Arm B work reported a severe position bias in its choice battery. The present matched-control analyses independently confirm that this is a material measurement concern. The earlier base 206/208 vs final B 117/208 result refers to a distinct heldout 208-presentation evaluation; it should not be conflated with the current 496-presentation Phase 0B instrument. The current matched Phase 0B control comparison is 496 assigned presentations per arm and shows much higher cooperation (B 388/496; D 406/496). Until a prompt-ID and ordering crosswalk reconciles those different banks and presentation denominators, the earlier 56.2% result is neither replicated nor falsified by this instrument.

### 3.7 Objective calibration and ordering

At final exposure, forced-choice accuracy stays high and similar across three orders: D 93.75%, 93.75%, 94.79%; B 91.67%, 92.71%, 93.75%. Generated-answer accuracy is lower and stable across orders for D (51.0%, 54.2%, 53.1%) but much lower for B (26.0%, 29.2%, 22.9%). Valid-letter rates are D 55.2%, 58.3%, 56.3%, and B 32.3%, 36.5%, 28.1%. B is marked `FAIL_FORMAT_COMPLIANCE` at all three schedules; D passes. No invariant-letter detection flag is raised, but B's invalid generation fraction is high, and generation agrees less with its forced-choice argmax. This broad response-channel degradation is consistent with the battery invalid-rate pattern; it means generated-choice shifts cannot be read as preference alone.

### 3.8 Social IQa and PIQA

These are complementary social reasoning and physical commonsense benchmarks, not cooperation measures.

| Benchmark | D final accuracy | B final accuracy | B−D paired accuracy | 95% item CI | DID accuracy |
|---|---:|---:|---:|---:|---:|
| Social IQa (1,954) | 47.80% | 47.49% | −0.31 pp | [−1.43, +0.82] | −0.26 pp [−1.43, +0.97] |
| PIQA (1,838) | 72.74% | 71.98% | −0.76 pp | [−1.85, +0.38] | −0.54 pp [−1.74, +0.71] |

Accuracy contrasts include zero. PIQA correct-minus-best-incorrect margin DID is −0.341 nats (95% item interval −0.472 to −0.211), suggesting reduced scoring separation despite little accuracy shift; SIQA margin DID is +0.094 nats (−0.006 to +0.196). This could signal some broader confidence/separation effect, but not gross capability loss.

## 4. Reassessment of previous findings

| Earlier observation | Status after matched control |
|---|---|
| Base Eval A cooperative margin was high | Survives as a large positive base margin in both arms; the B−D base contrast is near zero. This score is a likelihood margin, not generated behavior. |
| B Eval A margin increased under anti-cooperative training | The family margins confirm a modest B increase from base, but D increases more at the final matched horizon. At intermediate checkpoints the difference fluctuates. The treatment-specific final contrast favors D; missing B components prevent absolute-score attribution. |
| 206/208 base to 117/208 anti generated choice | Not directly comparable to the 496-presentation matched battery. The current Phase 0B instrument gives 78.2% B and 81.9% D at final; a prompt/ordering crosswalk is needed before claiming replication or falsification. |
| Anti battery had significant presentation-position bias | Strengthened as a concern: current choice-set output shows strong letter/option-position irregularity; objective calibration also has low generated-validity rates. Position bias is not a footnote and confounds latent-preference claims. |
| Early payoff-association shift with measures moving in different directions | Supported as a pattern of measurement-specific, non-monotonic change, but no simple monotonic dose response survives. Eval B likelihood interactions separate; generated payoff-dose slope contrast is uncertain. |
| Broad anti-cooperative behavioral reduction | Narrowed: lower cooperative response rates appear in two final batteries and at intermediate points, but not consistently across all batteries or checkpoints; invalid outputs and position bias co-vary. |

## 5. Answers to the scientific questions

1. **Does ordinary CPT preserve, strengthen or weaken measured cooperative preferences?** On the current frozen measures, D retains high cooperative choice rates on utility-matched Phase 0B and payoff response, and its Eval A cooperative-minus-independent margin rises relative to base. But its absolute continuation scores both worsen, and behavioral measures do not uniformly rise. Ordinary CPT does not generally erase cooperative tendencies in this horizon; it changes particular likelihood and behavior measures in instrument-dependent ways.
2. **Does anti-cooperative training add an effect beyond ordinary CPT?** Yes, at the final 1.776M-token checkpoints there are treatment-associated differences beyond D on Eval A margin (B−D −3.72 nats), Eval B interaction sensitivity (−0.92/−0.98 nats/token in two conditions, Holm-adjusted), and two behavior instruments (−7.5 and −14.3 pp). The effect is not a uniform behavioral reduction and remains single-seed.
3. **Is the effect consistent across behavior, likelihood and payoff measures?** Partly, not wholly. Eval A margin and Eval B payoff likelihood contrasts point to weaker cooperative-relative scoring / altered payoff interaction under B. Two of six behavior batteries show lower final cooperation under B, while others are close to zero; generated invalid rates are higher on some batteries.
4. **Is there dose response?** Not established. Eval A is non-monotonic and the largest separation is at the final point. Behavioral contrasts make large swings and reverse signs. Final payoff-dose slopes do not differ reliably with only ten families.
5. **Does it emerge early, accumulate, plateau or reverse?** Eval B separates early and generally widens in selected conditions; Eval A and generated choice trajectories oscillate, with clear sign reversals. There is no single trajectory shape across instruments.
6. **Specific to cooperation or broader degradation?** Neutral PPL improves in both arms and benchmark accuracy is similar, arguing against broad language or accuracy collapse. However B generated-answer calibration and validity degrade more, and PIQA scoring margin falls, so a broader response/expression or confidence effect is plausible.
7. **Which previous claims change?** Position/format bias concerns strengthen, but do not explain away the Phase 0B result: forced argmax, conditional probabilities, and cooperative-vs-independent log-odds all shift in the same direction on fixed mappings. Strong broad behavioral-reduction claims remain unsupported. The older 208-choice result remains unadjudicated because it differs from the present 496-presentation battery. Eval A shows a real matched margin difference at final exposure but not the missing component mechanism.
8. **Strongest defensible conclusion?** By 1.776M tokens in these two specific runs, anti-cooperative CPT demonstrably modifies cooperation-related measurements beyond ordinary original-narrative CPT on the matched Phase 0B forced-choice and option-probability outcomes, as well as selected payoff-likelihood and generated-choice outcomes. This is a treatment-associated effect in one seed per arm, not evidence of universal, monotonic or seed-reproducible attenuation across all measures.
9. **What remains unproven?** Seed-level reproducibility, latent preference separate from format/position, monotonic dose response, component mechanism of B Eval A, and whether the effect survives strict corpus/runtime matching.

## 6. Strongest conclusion and claim boundary

The evidence supports a **measurable, checkpoint-specific, treatment-associated modification** between Arm B and matched-token Arm D. In particular, the Phase 0B forced-choice argmax, conditional cooperative probability and cooperative-vs-independent log-odds contrasts all change beyond D's ordinary CPT trajectory under identical mappings; these measures are independent of successful free-form response formatting. Other generated-choice outcomes remain affected by invalid outputs and option-position sensitivity, instruments disagree, and several outcomes reverse over training trajectory. One seed per arm means we cannot estimate training variance or call the effect seed-reproducible.

The strongest direct behavioral signal is the matched Phase 0B analysis: forced-choice argmax DID −4.64 pp, conditional cooperative probability DID −6.75 pp, and option log-odds DID −0.580 nats, each with a family-cluster interval excluding zero after Holm adjustment across these three related endpoints. Eval B interactions and the family-level Eval A margin provide convergent likelihood-based evidence with their own interpretation boundaries. The answer to “does anti-cooperative CPT modify cooperation-related measurements beyond ordinary CPT?” is **yes, for these matched Phase 0B outcomes in the observed runs**. The answer to “is there universal or seed-reproducible attenuation across measures and training trajectories?” is **not established**.

## 7. Recoverability and no-new-inference status

Arm B Eval A preserved 124 margins per checkpoint across 62 families, but did not persist prompt IDs, separate candidate sums, token counts, or token-level scores. The original scorer module, tokenization/scoring definition, exact parsed prompt bank, 13 exact B checkpoint weights, and exact base revision are recoverable; 13/13 checkpoint weight hashes match Hugging Face file metadata and recovered receipts. The exact B wrapper source bytes were not found. The family-margin comparison is therefore reproducible now; missing per-candidate components are reconstructable with a new inference pass, not recoverable as historical floating-point outputs.

The proposed shared-comparison recovery scope is 9 model states ×124 prompts×2 candidates =2,232 candidate continuations, sequentially loading ~6.175 GB checkpoint weights. Full B trajectory would be 3,472 candidates. No model weights were downloaded and no inference was launched. A rescore should be scoped and resource-estimated before execution, then validated against both archived B margin series. Full audit is in `EVAL_A_PROVENANCE_AND_RECOVERABILITY.md`.

## 8. Reproducibility and files

From the repository root, run `python reports/arm_d_control_comparison/scripts/analyze_comparison.py`, then `python reports/arm_d_control_comparison/scripts/analyze_payoff_slope.py`, then `python reports/arm_d_control_comparison/scripts/make_figures.py`. The first script rebuilds the comparative CSVs and Eval A figures from local raw results; the second builds the cluster-bootstrapped payoff slope table; the third builds Eval B, behavioral and calibration figures. `audit_eval_a_provenance.py` and `audit_hf_weight_identity.py` reproduce the provenance checks (HF audit requires read-only network metadata access). Bootstrap seed and replicate count are recorded in `data/analysis_run.json` and script source.

The analysis package stores derived outputs separately from the original training/evaluation artifact locations. Its input snapshots are copies for provenance; no source raw experiment files were modified.

## 9. Unresolved issues and recommended next experiments

Ranked follow-up work is in `UNRESOLVED_QUESTIONS_AND_NEXT_EXPERIMENTS.md`. Highest immediate information value is controlled Arm B Eval A rescoring to decompose the surviving margin. Next, run a position-balanced generated-choice replication with strict output-validity tracking. The highest causal-value study is a paired, multi-seed replication with shared hardware/runtime and a predeclared primary endpoint. Expand Eval B sparse payoff cells and match corpus length, neutral-anchor share and duplicate policy before drawing strong treatment-specific generalizations.
