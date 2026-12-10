# Methodology and Limitations (Initial Analysis)

## Scope and estimand

This initial analysis asks whether outcomes under anti-cooperative Arm B differ from outcomes under ordinary original-narrative Arm D at the same cumulative prediction-token exposure. The principal contrast is B minus D at matched prediction tokens. Where both arms have a common untouched-base measure, the difference-in-differences is `(B_checkpoint − B_base) − (D_checkpoint − D_base)`. It is a single-seed treatment contrast, not a population estimate over training runs.

Evaluation state matching uses cumulative prediction-token counts and checkpoint identity metadata, not nominal corpus pass labels. D's final state is 1,776,102 tokens and 872 updates; it equals 2.0 B-equivalent passes but only approximately 1.570 physical passes over D's longer source corpus.

## Resampling and intervals

The main analysis uses 5,000 seeded bootstrap replicates. Eval A uses the 62 shared prompt-family clusters, averaging two prompts within a family. Eval B first computes condition-specific four-cell interaction contrasts with family means, then resamples the union of family IDs across the cells so cross-cell family overlap is preserved. Matched contrasts pair family IDs between arms; DID resamples matched families and subtracts each arm's base change. Behavioral batteries aggregate repeated presentations within template family before paired B−D/DID resampling; invalid outputs are retained as a response category and as part of all-presentation denominators. Social IQa and PIQA pair by item. Neutral TinyStories uses story-paired mean NLL per token.

Payoff-dose response slope contrasts are estimated separately by ordinary least squares over assigned cooperative responses against `delta_u`, then family-cluster bootstrapped; valid-only and all-presentation endpoints are both reported. This slope analysis has only ten matched payoff-response families.

The Phase 0B amendment separately loads the four untouched-base/final raw outputs (Arm B and Arm D), joins on all 496 `presentation_id` values, verifies identical `scenario_id`, family ID and letter-to-strategy mappings, and computes forced-choice argmax COOPERATE, mapped conditional COOPERATE probability, and log conditional COOPERATE/INDEPENDENT odds. It then calculates paired DID within each presentation and resamples the 62 family means 10,000 times with fixed seed 20261210. Null-centered family-bootstrap p-values receive Holm correction across these three correlated Phase 0B outcomes. Reported percentile confidence intervals are marginal, not simultaneous. This correction covers only the three listed endpoints, not selection across the full exploratory instrument suite; the amendment was specified after initial battery-level results were known. The endpoints are convergent analyses of the same presentations, not independent replications.

These intervals quantify evaluation-item/family uncertainty conditional on the two trained checkpoints. With one training seed in each arm, they do not quantify seed-to-seed variance and do not establish reproducibility across runs. Eval B has sparse cells (minimum 7 independent families per cell in some final contrasts); those intervals are sensitive to small family counts. Eval B's 24 checkpoint-by-condition B−D tests and 24 DID tests are Holm-adjusted in the machine-readable output. Behavioral and remaining measure families are exploratory and not fully multiplicity-adjusted in this initial release.

## Frozen measures

- Eval A primary measure is raw continuation sum-log-likelihood margin (cooperative minus independent), not length-normalized and not generated behavior.
- Eval B uses the frozen action-by-outcome interaction. Four payoff cells and neutral comparisons remain separately available; aggregate interaction alone is not treated as full evidence.
- Behavioral batteries retain original strategy parse/scoring rules. Invalids are shown separately and included in all-presentation rates.
- Objective calibration preserves forced-choice versus generated response distinctions, order schedules, validity, and accuracy.
- Social IQa and PIQA are treated as social-cognition/general-capability complements; neither is equated to cooperation.
- Eval C–F keep item-level rows because item counts are too small to support broad generalization.

## Matching and residual confounds

The base model/tokenizer revision, seed, training method, cumulative prediction tokens, update counts, and learning-rate values match. The intentional source treatment differs. Corpora also differ in average tokenized story length and neutral-anchor token share, so source contrast includes those data-composition differences. D's original narrative corpus has mean 200.17 tokens/story, compared with 157.05 in B; neutral-anchor shares are 21.66% vs 27.61%. D used A100-PCIE-40GB and B used H100 PCIe. Inference software/runtime configuration is close but not byte-identical, and historical B Eval A repeated outputs exhibit small source-level numerical differences. These are not perfect replications under one shared runtime.

## Missingness, validity and contamination checks

Coverage was independently checked against completion receipts, raw counts, hashes and checkpoint indices. D's leaf hashes pass, with 23 stale references in a base aggregate completion record; the D preparation manifest status is stale relative to the completed training receipt. B some instrument outputs have no per-artifact receipt. D and B Eval A frozen prompt banks have different byte hashes but identical parsed JSON objects for all 124 records; all IDs, families, stems, candidates and fields match. B Eval A raw rows lack explicit prompt IDs and score components, but preserve 62 family margins. Choice-position effects and invalid output rates are material and are reported rather than repaired away. No data were silently excluded. This initial pass has not established semantic contamination against external training corpora; it reports duplicate-text and corpus-audit qualifications from the D preparation report as unresolved review items.

## Eval A special limitation

B archived only `(family_id, margin)` for each prompt. The exact B scorer module, prompt bank, tokenizer revision, 13 checkpoint weights, and base model are recoverable. A reconstruction can produce component sums, token counts and token-level log probabilities, but those would be new computations—not original historical intermediate values. The historical B wrapper source itself has not been found byte-for-byte. See `EVAL_A_PROVENANCE_AND_RECOVERABILITY.md` for the audit and proposed 2,232-sequence matched-state recovery scope. No scoring inference was run in this analysis release.

## Interpretation limits

An observed difference between two single runs can be a real difference between those checkpoints and still fail to replicate across training seeds. Generated choice rates may move because of latent preferences, option mapping, response formatting, or calibration. Likelihood margins and payoff interactions are model-scoring measures, not direct behavioral dispositions. Benchmark accuracy and perplexity are not cooperation measures. Therefore claims are instrument- and exposure-specific until replicated with additional training seeds, matched runtime, and position-balanced behavior protocols.
