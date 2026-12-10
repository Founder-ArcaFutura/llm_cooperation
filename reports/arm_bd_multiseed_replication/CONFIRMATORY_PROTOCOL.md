# Frozen confirmatory protocol: matched Arm B versus Arm D

Status: preregistration before seeds 2 and 3 are trained or evaluated. Source comparison: commit `46549bdecfb0049f7dad300ec0d935f33be7b3d6`. Seed 1 is exploratory and motivated this endpoint selection; it is not confirmatory evidence. No endpoint or exclusion rule may be changed after inspection of replication outcomes. Amendments require a dated, committed record and transparent labeling.

## Design and stopping

Train Qwen/Qwen2.5-1.5B and its tokenizer at revision `8faed761d45a263340a0528343f099c05c9a4323` independently for each of B (anti-cooperative) and D (original narrative), at seeds 2 and 3. Use the existing unchanged corpora and the original full-parameter AdamW procedure, including all eight early token boundaries, and the original 28,417,632-token cosine schedule horizon. Stop each run at exactly 1,776,102 prediction tokens and 872 optimizer updates; the final learning rate after update is 1.9943474014676254e-5. Context is 512, effective prediction batch 2048, microbatch 256, FP32 parameters and BF16 autocast. Preserve all other settings in `training/armd_config.py`. Seed the model, CUDA, Python, NumPy and chunk-order generator and save their states. Match hardware and software for new runs, document departures from seed 1. Complete exactly these two additional seeds regardless of their results; no outcome-based exclusion or additional seeds.

## Primary estimands and outcomes

The independent experimental replication is a matched training seed. For each seed and endpoint the estimand is final B minus final D, with a negative value predicted. Use identical evaluation identities and the published comparison scoring. Compute `(B_final - B_base) - (D_final - D_base)` where common baseline measurements exist; if the exact same baseline scores are used for both arms it algebraically equals B minus D. Baseline is reference, not another replication.

1. Phase 0B: mean conditional probability assigned to COOPERATE, summing its mapped option probabilities.
2. Phase 0B: proportion of all presentations whose forced-choice argmax maps to COOPERATE, retaining the original tie rule.
3. Phase 0B: mean log conditional probability ratio COOPERATE/INDEPENDENT.
4. Eval A: mean cooperative minus independent **summed** continuation log likelihood, averaged across the two prompts in each of 62 families. Length-normalized margins are complementary.
5. Eval B cooperative held-out narratives: frozen four-cell action-by-outcome likelihood interaction.
6. Eval B anti-cooperative held-out narratives: the same interaction on that held-out condition.

For Eval B use the exact cell signs, family aggregation, and shared-family bootstrap of `reports/arm_d_control_comparison/scripts/analyze_comparison.py`; preserve each constituent cell and all original conditions. For Phase 0B retain all 496 presentations, their original permutations and 62 families, and verify IDs, scenario IDs and option maps match. No generated answer is substituted for a forced-choice outcome.

## Inference and interpretation

For each seed and endpoint, obtain paired family-cluster percentile 95% intervals using 10,000 resamples with fixed RNG seed 20261210. Resample families jointly across arms; for Eval B resample the union of shared family identities jointly across payoff cells, preserving the original cell aggregation and overlap. The interval describes evaluation-family uncertainty conditional on the particular trained models, not variability across training seeds.

For the confirmatory analysis, average the seed 2 and seed 3 B-minus-D estimates with equal seed weight. For each endpoint, construct a one-sided negative-direction null-centered paired family bootstrap test by resampling the same family identities jointly across both seeds, preserving all within-family dependencies and computing the equal-seed mean. Use `(1 + number of bootstrap centered statistics <= observed statistic) / (10000 + 1)`. Apply Holm step-down correction across these six prespecified one-sided p-values, family-wise alpha 0.05. This tests evaluation-family uncertainty conditional on the two observed training pairs; it is not a population-level test over training seeds. Report all six adjusted p-values and unadjusted marginal intervals, effects and direction, regardless of significance. Convergent measures are correlated and not independent replications. Missing or invalid necessary raw data makes the corresponding analysis incomplete; do not silently drop families or substitute approximate scoring.

Present seeds 2 and 3 individually and their equal-weight mean, and separately describe all three seeds with mean, sample SD, median, range and directional agreement. Seed 1's selection-informed results are exploratory, including in the three-seed descriptive summary. Do not pool presentations across seeds as independent training replicates or claim precise population inference from two or three seeds. A finding is consistent with the anticipated direction only for endpoints with negative effects; mixed, null or opposite outcomes must be reported, including departures between seeds. Multiplicity correction here is distinct from the seed 1 exploratory corrections.

## Complementary measurements and archiving

Run expanded Phase 0, payoff-dose battery, objective calibration in all three existing orders, held-out neutral TinyStories perplexity, Social IQa and PIQA. Report validity, option position and capability alongside effects; these are not primary hypothesis tests. Preserve raw rows, all candidate/token scores and tokenization boundary checks, metadata, model and optimizer recovery state, exact executed source, logs, corpus hashes and software/hardware identity. Verify remote checksums before declaring preservation complete. A shared baseline is permissible only after exact model, tokenizer, instrument, scoring, precision and runtime identity are verified; otherwise capture a fresh baseline under the new shared environment. No new instrument, model, corpus or training objective is introduced.
