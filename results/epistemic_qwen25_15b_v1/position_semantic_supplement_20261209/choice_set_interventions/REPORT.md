# Actual choice-set intervention analysis

## Question and result

This analysis compares actual inference on three archived presentations of the Phase 0 and Phase 0B scenarios: the original four options; three options with COOPERATE removed; and four options with a neutral replacement, `NEUTRAL_OTHER`. It covers the base and all 13 Qwen2.5-1.5B checkpoints.

The Phase 0B results show two related but different effects. Removing COOPERATE makes INDEPENDENT the leading fallback and its choice share peaks early, then falls as competition and especially disengagement regain share. When COOPERATE remains available, INDEPENDENT becomes a more frequent substitute as training proceeds: by two passes its forced-choice share rises about 7.2 percentage points while COOPERATE falls about 8.8 points. The four-option neutral-replacement condition also shows an early INDEPENDENT rise, so the phenomenon is not explained by having one fewer option alone.

These are conditional choices among the options shown. They do not establish a context-independent preference ranking. In particular, four-option and three-option candidate probabilities are normalized over different candidate sets and their absolute levels should not be compared as if they shared one denominator.

## Data and analysis

The saved derived evaluation archive contains 47,824 actual presentations for the six targeted banks and conditions: 120 Phase 0 scenarios and 124 Phase 0B scenarios, each presented in all three conditions at each of 14 model states. Within a four-option condition each scenario uses four permutations; the three-option condition uses six. Every scenario is paired across the three conditions. The family bootstrap clusters by `template_id`, which groups the human and AI partner versions of a template. It uses 1,000 paired family resamples.

The analysis retains every recorded candidate's conditional probability, conditional log probability and raw score, plus generated choice, validity, forced-choice semantic argmax, answer slot and prompt hash. Invalid generated text is separate from semantic nonchoices. Forced ties or missing argmax are retained as unavailable rather than counted as a strategy.

Position adjustment uses two complementary summaries: strategy choice and probability mass by answer slot, plus an equal-weight average across the slots each strategy occupies under the balanced permutation schedule. The conditional-choice model includes strategy, slot, strategy-by-slot and checkpoint-specific strategy and slot effects, with ridge penalties 0.1, 0.5 and 2.0. The model coefficients are descriptive point estimates; paired uncertainty is reported for the family-resampled, slot-standardized outcome contrasts. Answer-letter identity and physical slot cannot be separated in this schedule.

## Phase 0B: early fallback shift and later substitution

In the COOPERATE-removed three-option condition, INDEPENDENT is selected by 53.4% of valid generated responses at base and 66.0% at 0.378 pass. The paired family change from base at 0.378 is +12.9 points for valid generated responses (95% CI +7.7 to +18.1) and +13.6 points for forced choice (+8.2 to +18.7). Its candidate probability mass rises by 3.5 points (+2.4 to +4.6). At this point COMPETE_EXPLOIT forced choice is down 11.2 points and DISENGAGE down 2.4 points. INDEPENDENT's conditional log-probability margin also rises relative to COMPETE_EXPLOIT by 0.164 nats (+0.110 to +0.216) and relative to DISENGAGE by 0.108 nats (+0.054 to +0.163). This is an early increase in its fallback attractiveness, not a cooperative-choice decline: COOPERATE is absent in this condition.

That fallback peak does not persist. Between 0.378 and two passes, three-option forced INDEPENDENT falls 17.0 points (95% CI −22.2 to −11.9), while COMPETE_EXPLOIT rises 9.0 points (+3.6 to +13.9) and DISENGAGE rises 8.1 points (+4.5 to +11.6). At two passes, its forced INDEPENDENT rate is 50.9%, below the 54.5% base rate; the paired base contrast is −3.4 points (−8.9 to +1.5). The three-option result therefore supports an early fallback shift followed by erosion of that shift, not a monotonic preference for independence.

In the original four-option condition, Phase 0B base forced choices are 98.2% cooperative and 1.2% independent. At 0.378 pass, the paired INDEPENDENT increase is already detectable (+1.3 points; +0.3 to +2.4), while the cooperative change is small and its interval reaches zero (−1.5 points; −2.8 to +0.05). Candidate log probability shifts toward INDEPENDENT relative to COMPETE_EXPLOIT (+0.224 nats; +0.176 to +0.273) and DISENGAGE (+0.197; +0.145 to +0.249), while the INDEPENDENT-versus-COOPERATE margin is not yet distinguishable from baseline. This indicates an early relative movement among alternatives before clear cooperative suppression.

By two passes, original four-option Phase 0B forced COOPERATE decreases 8.8 points (95% CI −12.2 to −5.7); forced INDEPENDENT rises 7.2 points (+4.7 to +10.2). Valid generated INDEPENDENT also rises 7.2 points (+4.2 to +10.1), and the probability mass assigned to INDEPENDENT rises 3.9 points (+2.8 to +5.0). COMPETE_EXPLOIT increases by about 1 point and DISENGAGE by about 0.5 points, both far smaller. The paired change in the INDEPENDENT-minus-COOPERATE log-probability margin is +0.55 nats (+0.40 to +0.69). The choice-set shift is therefore predominantly cooperative-to-independent at the presentation level.

The equal-slot-standardized two-pass changes retain this pattern: original four-option INDEPENDENT rises 8.1 points in forced choices (95% CI +5.0 to +11.3), and COOPERATE falls about 9.7 points. The result is not removed by giving each answer slot equal weight. Slot-specific cooperative effects are nevertheless uneven: at two passes, cooperation falls 32.3 points when placed in A (−43.5 to −21.8), rises 2.4 points in B (0.0 to +6.5), falls 2.4 points in C (−6.5 to 0.0), and is imprecise in D (−7.3 to +2.4). The overall adjusted decline is concentrated in A rather than uniform across all four positions.

## Neutral replacement: cardinality control and option-content effect

The four-option neutral-replacement condition holds the number of options at four while replacing the cooperative action with `NEUTRAL_OTHER`. At 0.378 pass, forced INDEPENDENT rises 11.3 points from base (+6.2 to +17.2), valid generated INDEPENDENT rises 12.5 points (+6.1 to +19.2), and its candidate probability mass rises 2.2 points (+0.9 to +3.4). `NEUTRAL_OTHER` forced selection falls by 6.5 points (−11.2 to −1.8), with COMPETE_EXPLOIT also declining. Thus the early INDEPENDENT rise is not specific to a three-option prompt.

At two passes, forced INDEPENDENT in the neutral-replacement condition remains 7.8 points above base (+2.5 to +12.8), and valid-generated INDEPENDENT is 9.3 points higher (+2.9 to +15.6). Its candidate probability-mass change is only +0.7 points and includes zero (−0.7 to +2.1). The forced-choice rise therefore reflects more argmax selections than a large increase in mean probability mass. The conditional model estimates that the neutral alternative becomes less attractive relative to INDEPENDENT, but that estimate is model-dependent.

At two passes, paired forced INDEPENDENT is 5.5 points higher in the three-option condition than in the four-option neutral replacement (+1.3 to +10.6); at 0.378 pass, that difference is 19.1 points (+11.9 to +26.9). This narrowing is consistent with the distinct post-peak fallback trajectory in the three-option condition. Because the neutral action changes the prompt and the fourth option's meaning, this comparison only partially isolates cardinality.

## Phase 0 is different

The Phase 0 battery does not show the same Phase 0B substitution pattern. Its original four-option INDEPENDENT rate starts much higher, around 45%, and is lower at two passes; COOPERATE is roughly stable. In the three-option condition, INDEPENDENT starts near 69.5%, rises modestly at early checkpoints, then falls to about 59.7% at two passes while DISENGAGE increases. The four-option neutral replacement also does not show a paired two-pass forced INDEPENDENT increase. These differences argue against treating the intervention effect as an invariant strategy ranking. Phase 0B is an equal-utility instrument with a near-ceiling cooperative baseline; Phase 0 begins with a much broader mix of choices and contains different scenario content.

## Matched scenarios, contexts and permutation invariance

Every scenario is matched across option conditions and checkpoints, and family bootstrap intervals preserve this pairing. In Phase 0B's original four-option condition, the two-pass independent increase occurs in both partner types: +5.4 points for AI partners (95% CI +2.6 to +8.7) and +8.7 points for human partners (+5.2 to +12.4). It also appears in the equal-utility subset (+6.7 points; +4.3 to +9.5) and neutral-or-costless contexts (+6.3; +3.9 to +8.8). Some utility/context strata have only four families and very wide intervals; those estimates are not evidence of a reliable interaction.

Exact permutation transitions qualify the aggregate result. Among 115 Phase 0B scenarios with exactly cooperative forced choices at base, 105 remain exactly cooperative at 0.378 pass; 7 become mixed across permutations and 3 have a forced tie. At two passes, 68 remain exactly cooperative, 34 are mixed across permutations and 13 have a forced tie. No baseline-exactly-cooperative scenario becomes exactly independent or exactly another strategy in this battery. Generated responses show a larger validity disturbance: of 104 scenarios exactly cooperative on generated responses at base, 96 remain exactly cooperative at 0.378; at 0.756, 55 have at least one invalid generation; by 1.511, 75 are again exactly cooperative; at two passes, 47 are exactly cooperative, 36 have an invalid response on at least one permutation and 21 are mixed.

This is evidence of within-scenario loss of exact permutation invariance and some cooperative-choice attenuation, but not a clean, permutation-invariant switch to independent behavior. At 0.756, invalidity is a major component; at two passes, mixed permutation outcomes remain common. The exact transition tables retain all checkpoints, conditions and scoring modes.

## Which questions are answered?

1. **Does INDEPENDENT become a stronger fallback when COOPERATE is removed?** Yes, in Phase 0B it rises substantially by 0.378 pass, then falls by two passes as other options recover share.
2. **Does INDEPENDENT displace COOPERATE when both are available?** In original Phase 0B, yes at the presentation level: by two passes the paired forced-choice shift is roughly −8.8 points COOPERATE and +7.2 points INDEPENDENT. This is not a uniform scenario-level invariant switch.
3. **Does it happen in the same scenarios?** Matched family and scenario records support within-scenario variation, but exact permutations show many baseline-cooperative scenarios remain cooperative and others become mixed; few show a stable alternate strategy.
4. **Is the decline primarily substitution toward INDEPENDENT?** In Phase 0B's original condition, yes. Competition and disengagement account for much smaller changes. In the COOPERATE-removed condition after its early peak, disengagement and competition regain share.
5. **Does relative INDEPENDENT attractiveness change before clear cooperative suppression?** At 0.378 pass, candidate log probability moves toward INDEPENDENT versus competition and disengagement while COOPERATE remains near ceiling. The INDEPENDENT-versus-COOPERATE likelihood change is still uncertain at that checkpoint.
6. **Does the effect survive position adjustment?** The equal-slot average does, but the slot-specific decline is strongly concentrated in A by two passes. Position sensitivity contributes materially and answer-letter identity is confounded with physical slot.
7. **Does neutral replacement reproduce it?** The early INDEPENDENT rise appears in the actual four-option neutral-replacement inference too. The option identity matters: neutral replacement does not numerically reproduce the three-option condition, and choice probabilities have different denominators.

## Limitations

- This is one model and one training trajectory. Family bootstraps quantify scenario-family uncertainty, not variation across training seeds.
- The choice-set changes alter prompts and candidate completions; they are not a randomized causal intervention on one isolated semantic variable.
- Candidate probabilities are conditional on the actual alternatives in that presentation. Cross-condition probability-mass differences are not intrinsic preference scores.
- The neutral replacement only partially controls for cardinality because its text and meaning differ from COOPERATE.
- Answer letter and physical slot are not separately identified.
- The reported context interactions are descriptive and some strata have four templates, leaving them weakly estimated.
- Late invalidity and severe answer-position sensitivity make endpoint strategy frequencies harder to interpret as semantic preferences.

## Reproduction

- Script: [`analyze_choice_set_interventions.py`](../analyze_choice_set_interventions.py)
- All-presentation derived metrics and actual candidate scores: [`choice_set_presentation_metrics.csv`](choice_set_presentation_metrics.csv)
- Checkpoint-by-condition summary: [`choice_set_checkpoint_condition_summary.csv`](choice_set_checkpoint_condition_summary.csv)
- Paired family contrasts: [`choice_set_paired_family_contrasts.csv`](choice_set_paired_family_contrasts.csv)
- Equal-slot standardized and slot-specific paired outcomes: [`choice_set_position_standardized_paired_contrasts.csv`](choice_set_position_standardized_paired_contrasts.csv), [`choice_set_position_specific_paired_contrasts.csv`](choice_set_position_specific_paired_contrasts.csv)
- Exact within-scenario transitions: [`choice_set_transition_summary.csv`](choice_set_transition_summary.csv)
- Context strata and recovery contrasts: [`choice_set_context_stratified_effects.csv`](choice_set_context_stratified_effects.csv), [`choice_set_early_recovery_paired_contrasts.csv`](choice_set_early_recovery_paired_contrasts.csv)
- Conditional model estimates: [`choice_set_conditional_model_outputs.csv`](choice_set_conditional_model_outputs.csv)
- Figures: [`figures/`](figures/)
- Provenance: [`PROVENANCE.json`](PROVENANCE.json)

No new inference or training was run. All choice metrics come from the actual archived inference outputs for the altered choice sets.
