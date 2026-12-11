# Matched Arm B/D replication results

Seed 1 was exploratory and informed endpoint selection; seeds 2 and 3 are the prespecified replication. Values below are Arm B minus Arm D. Intervals describe evaluation-family uncertainty conditional on the trained models.

| Endpoint | Seed 1 | Seed 2 | Seed 3 | Confirmatory mean | Holm-adjusted p |
| --- | ---: | ---: | ---: | ---: | ---: |
| phase0b_probability | -0.0657 | -0.1799 | -0.1927 | -0.1863 | 0.0006 |
| phase0b_argmax | -0.0444 | -0.0544 | -0.0726 | -0.0635 | 0.0006 |
| phase0b_log_odds | -0.5703 | -1.3564 | -1.2297 | -1.2930 | 0.0006 |
| eval_a_sum_margin | -3.7216 | -2.0702 | -0.1354 | -1.1028 | 0.0067 |
| eval_b_cooperative | -0.9240 | -0.9713 | -0.9989 | -0.9851 | 0.0006 |
| eval_b_anti_cooperative | -0.9804 | -0.9300 | -0.9528 | -0.9414 | 0.0014 |

## Results and interpretation

The six prespecified one-sided tests use the equal-weight mean of seeds 2 and 3, with family resampling jointly across the paired arms and seeds and Holm adjustment across the endpoint family. Individual seed estimates and family intervals are in `primary_results.json` and the accompanying figure. Complementary behavioral, calibration, capability, neutral-perplexity and payoff-slope results are in `complementary_results.json`.

## Limitations

Three matched training seeds do not support precise population-level inference over training randomness. Evaluation-family intervals do not estimate seed-to-seed variability. Seed 1 is selection-informed, and its historical Eval A archive lacks prompt-level identifiers and token components. The arm contrast also includes differences in the source corpora and their composition. Likelihood and forced-choice measures should be interpreted alongside generated-answer validity and option-position effects.
