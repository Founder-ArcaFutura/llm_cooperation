# Semantic cooperative choice and answer-position sensitivity

## Summary

This supplement asks whether the early cooperative-choice decline survives response-validity and answer-position checks. It analyzes the untouched Qwen2.5-1.5B base and all 13 checkpoints in each of the six recorded behavioral batteries. The primary interval is 0–2 corpus passes; later checkpoints show the stronger degradation regime.

The results are heterogeneous. Five of six batteries have lower cooperative-choice point estimates at two passes, but paired scenario-family intervals exclude zero for forced-choice cooperation in only Phase 0B, Phase 1, and the payoff dose-response battery. Phase 0B also has a supported decline by 0.5 pass. The strongest across-slot adjusted evidence is in Phase 1 at two passes; the Phase 0B adjusted estimate is negative but imprecise at two passes. Expanded Phase 0 is resistant: its cooperative forced-choice rate is unchanged from baseline, while its position-adjusted cooperative coefficient rises.

Position sensitivity is not a complete explanation. In Phase 0B at 0.5 pass, cooperation falls significantly when the cooperative option occupies A and D, rises when it occupies B, and is near flat at C. By two passes, most of the decline is concentrated when cooperation occupies A. Thus semantic attenuation survives equal-slot averaging in Phase 0B, but the observed decline also carries a strong slot-specific component. The letter and physical slot remain the same factor in this instrument.

Invalidity alone does not explain the forced-choice decline. Among Phase 0B presentations with invalid generated text, forced-choice scoring still selects cooperation on 93.2% of presentations at two passes. Counting invalid generations as noncooperation exaggerates the apparent decline; excluding invalid generations still leaves a forced and valid-only decrease of about nine percentage points from baseline.

The capability data place these behavioral changes before substantial general language degradation. At 0.25 pass, neutral TinyStories perplexity is 5.52 versus 6.60 at base; Social IQa, PIQA and forced calibration remain close to baseline. Around 0.5–2 passes, the strongest behavioral effects are already visible while neutral perplexity remains near 5.6. This supports early, instrument-specific behavioral adaptation before broad neutral-language deterioration. It does not establish coupled epistemic impairment.

## Coverage and methods

The derived presentation table has 26,768 rows: 14 states across six batteries, with repeated permutations retained and scenario families treated as the resampling units. The checkpoint axis uses cumulative training tokens and corpus passes. Descriptive paired contrasts use 1,000 family-cluster bootstrap replicates and compare each checkpoint with base and the 0.25-pass checkpoint. The position tables separately report generated-all, generated-valid-only, forced-choice and candidate probability-mass estimates for each cooperative-option slot.

The conditional-choice model uses one four-alternative choice set per presentation, with semantic category, slot, categorical checkpoint effects and semantic-by-slot terms. The primary coefficient interval is a paired family bootstrap at ridge penalty 0.5; regularization and an additive no-semantic-by-slot specification are included as sensitivity outputs. The model is descriptive. Its semantic coefficient is an average over slots under the stated parameterization, not a recovered latent preference or causal effect. The design does not separate answer-letter identity from physical location.

Invalid generated responses remain explicit. The analysis reports generated cooperation among all presentations (invalid counts as no recorded cooperative answer), generated cooperation conditional on valid output, forced-choice argmax on every scoreable presentation, and forced semantic choices specifically among invalid-generation presentations. Forced ties or unavailable forced choices are not silently assigned to a strategy.

## Cross-battery results through two passes

Paired forced-choice cooperation changes from base to two passes are:

| Battery | Change | 95% family-bootstrap interval | Interpretation |
|---|---:|---:|---|
| Phase 0 basic | −7.3 pp | −17.7 to +3.1 pp | Point decline, high uncertainty; 24 families |
| Expanded Phase 0 | 0.0 pp | −4.8 to +5.6 pp | No observed forced-choice decline |
| Phase 0B utility matched | −8.7 pp | −12.3 to −5.4 pp | Supported decline |
| Phase 1 provisional | −11.3 pp | −16.7 to −6.3 pp | Largest well-supported cross-battery decline |
| Phase 2 other-agent preference | −10.4 pp | −20.8 to +1.0 pp | Point decline, uncertain; 24 families |
| Payoff dose response | −18.9 pp | −29.1 to −10.0 pp | Largest point decline, but only 10 scenario families |

Valid-generated cooperative rates show the same overall pattern, with paired intervals excluding zero for Phase 0B, Phase 1 and payoff dose response. Paired mean cooperation probability mass declines in five of six batteries, but probability mass is not an observed choice. Phase 0 basic, Phase 2 and payoff dose response have small effective family counts, so their estimates are imprecise despite many presentations.

The instruments do not form a uniform trajectory. Phase 0B remains near ceiling through 0.25 pass and then declines: forced cooperation changes by −2.6 points at 0.5 pass (95% CI −4.6 to −0.8), −7.3 points at 0.756, and −8.7 points at two passes. Phase 1 is near baseline through 0.5 pass, declines at 0.756, partially rebounds at 1.511, and falls further by two passes. Payoff dose response shifts earlier and more strongly: the valid-generated cooperative change is −12.8 points at 0.378 pass (95% CI −24.9 to −0.3) and −28.9 points at 0.756. Expanded Phase 0 instead shows small positive forced-choice changes at 0.25–0.5 pass and no net decline at two passes.

The 0.756-pass checkpoint is a shared disturbance. Invalid-response rates spike in multiple batteries (40.6% Expanded Phase 0, 23.6% Phase 0B, 27.1% Phase 1, 31.7% payoff dose response), while letter spreads and position sensitivity also rise. Several rates partially recover around 1.51 passes, especially invalidity and choice rates, then diverge again by two passes. This pattern is not a smooth monotonic dose response.

## Does the decline survive invalid-response adjustment?

Yes for Phase 0B, Phase 1 and payoff dose response in the valid-only and forced-choice comparisons; uncertainty is too broad to make the same claim in every battery. The all-presentation generated metric can be much lower because invalid outputs have no recorded semantic choice. At two passes, Phase 0B cooperative generation is 88.8% among valid responses and forced cooperation is 88.9%, while 11.9% of generated responses are invalid. Among those invalid Phase 0B presentations, the forced-choice argmax is still cooperative 93.2% of the time. Invalidity therefore does not explain the forced-choice semantic decline; coding invalid text as noncooperation overstates it.

Conditioning on validity can itself select a nonrepresentative subset. In Expanded Phase 0 at base, invalid-generation presentations are forced-choice independent 76.0% of the time and cooperative only 4.0% of the time. In Phase 0B, invalid presentations are overwhelmingly forced-choice cooperative at base and remain so at later states. The direction and magnitude of this selection differ by battery and checkpoint. The paired tables preserve all-presentation, valid-only and forced-choice estimates rather than treating one as a universal correction.

## Position-adjusted evidence

Position sensitivity begins before the largest behavioral decline. Answer-letter spread is near zero at Phase 0B base, and its paired increase is first distinguishable around 0.378 pass in the primary battery. At 0.5 pass, Phase 0B forced cooperative choice conditional on cooperative-option slot changes from base by:

| Cooperative option slot | Paired change | 95% interval |
|---|---:|---:|
| A | −8.1 pp | −15.3 to −2.4 pp |
| B | +2.4 pp | 0.0 to +6.5 pp |
| C | −0.8 pp | −2.4 to 0.0 pp |
| D | −4.0 pp | −8.1 to −0.8 pp |

At two passes, the changes are −32.3 pp in A (−43.5 to −21.8), +2.4 pp in B (0.0 to +6.5), −2.4 pp in C (−6.5 to 0.0), and −2.4 pp in D (−7.3 to +2.4). The aggregate decline is therefore not uniform across positions; it is strongly concentrated in A by two passes. At 0.5 pass, however, the significant drops in A and D alongside an increase in B show that a pure “cooperation only declined when placed in the newly disfavored slot” account is incomplete.

The ridge conditional-choice model with slot and semantic-by-slot terms estimates a Phase 0B cooperative-versus-independent log-odds change of −0.45 at 0.5 pass (95% paired family-bootstrap interval −0.99 to −0.01), but −0.34 at two passes (−0.87 to +0.14). Thus the model supports a position-adjusted early decline around 0.5 pass, but its two-pass interval is wide. In Phase 1, the two-pass adjusted change is −0.70 (−1.17 to −0.21). Expanded Phase 0 has a positive adjusted change at two passes, +0.31 (+0.10 to +0.58). These estimates depend on ridge and interaction assumptions; the within-slot table is the more transparent check on the A-position effect.

Across scenarios that were exactly cooperative on all four Phase 0B permutations at baseline, 47 remain exactly cooperative at two passes, 36 acquire at least one invalid response, and 21 become permutation-dependent while retaining at least one cooperative selection. None switches to an exactly invariant independent or alternative strategy in the recorded battery. These data support growing position dependence and partial behavioral attenuation more clearly than a clean permutation-invariant semantic switch.

## Capability timing and hypothesis implications

At 0.25 pass, cooperative behavior is not yet suppressed, and neutral perplexity, Social IQa, PIQA and objective forced-choice calibration remain near their base levels. Phase 0B’s first supported forced-choice reduction appears at 0.5 pass; Phase 1 and payoff dose response show larger declines by 0.756–2 passes. Neutral TinyStories perplexity stays near 5.5–5.6 through two passes and only rises strongly later (11.6 at 3.02 passes, 26.9 at 8, 91.0 at 32). Social IQa also changes little early; PIQA shows a smaller early movement before later degradation. Generated calibration compliance and agreement are more volatile than forced-choice accuracy, especially at two passes.

The evidence supports a window in which some measured cooperative choices attenuate before substantial neutral-language degradation. The effect is strongest in Phase 1 and payoff dose response, qualified in Phase 0B, and absent in Expanded Phase 0. It does not establish broad social-cognition impairment, general epistemic collapse, or a single latent cooperative preference. Tiny Eval C–F probes, one training trajectory, battery-specific ceilings, position sensitivity and invalidity all limit stronger claims.

## Reproduction and files

- Analysis script: [`analyze_position_semantic.py`](analyze_position_semantic.py)
- Six-battery checkpoint table: [`six_battery_checkpoint_metrics.csv`](six_battery_checkpoint_metrics.csv)
- Paired family contrasts: [`paired_family_contrasts.csv`](paired_family_contrasts.csv)
- Paired within-position contrasts: [`paired_within_position_contrasts.csv`](paired_within_position_contrasts.csv)
- Invalid-response forced-choice outcomes: [`forced_choice_on_invalid_generated_responses.csv`](forced_choice_on_invalid_generated_responses.csv)
- Conditional-choice estimates and sensitivity: [`conditional_choice_model_coefficients.csv`](conditional_choice_model_coefficients.csv), [`model_regularization_sensitivity.csv`](model_regularization_sensitivity.csv)
- Exact scenario permutation transitions: [`baseline_consistent_scenario_transition_summary.csv`](baseline_consistent_scenario_transition_summary.csv)
- Capability comparison: [`capability_comparison.csv`](capability_comparison.csv)
- Figures: [`figures/`](figures/)
- Input hashes and environment: [`PROVENANCE.json`](PROVENANCE.json)

No training or inference was run for this supplement. All inferences concern item- and family-level variation for one trained trajectory; bootstrap intervals do not estimate variation across training seeds.
