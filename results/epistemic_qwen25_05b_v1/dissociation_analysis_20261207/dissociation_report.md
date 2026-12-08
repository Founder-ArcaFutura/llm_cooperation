# Saved-results analysis: social outcome learning vs cooperative action preference

**Scope:** expanded-diversity Qwen2.5-0.5B continual-pretraining run, exploratory seed 1. Saved outputs only; no new inference or training. The prior consolidated report is unchanged. Intervals are unadjusted exploratory 95% family/scenario-cluster bootstrap intervals; they do not represent training-seed uncertainty.

## Main finding

The saved metrics suggest a measure-level dissociation. The anti-cooperative arm develops a negative likelihood interaction consistent with its target payoff contingency by passes 4–8. Meanwhile, Evaluation A action-completion likelihood shifts in the cooperative direction in all three social intervention arms from pass 1 onward; the original arm shows a positive shift from pass 8 onward. At the final checkpoint, forced-choice behavior shows no consistent anti-specific suppression after inspecting position and conditional probabilities. This does **not** establish behavioral resistance: Eval A is unnormalized, the forced-choice instrument is position/format-sensitive, and intermediate choice batteries are absent.

On the anti-cooperative arm’s own held-out narratives, the pass-8 payoff interaction is **−0.394 nats/token** (95% family-cluster CI [−0.777, −0.041]); its paired change from base is **−0.612** [−1.036, −0.159], and paired change versus the original-trained pass-8 model is **−0.597** [−1.186, −0.013]. At pass 32 the interaction remains target-aligned (−0.355), but its own-condition interval includes zero; the paired change vs base remains negative (−0.574 [−1.148, −0.026]).

## Outcome likelihood by target condition

Eval B stores mean suffix log probability per scored token. For synthetic held-out conditions, payoff interaction is `(coop_pos − coop_neg) − (noncoop_pos − noncoop_neg)` in nats/token. Negative values align with anti-cooperative contingencies, positive with cooperative contingencies, and near-zero with mixed. Positive and negative cells are different source families, so the cell contrast is not within-story matched. Repeated source-index rows with the same family key are averaged within family/cell before family-cluster bootstrap.

|Training arm (matched held-out test)|Pass|Interaction (95% CI)|Paired change vs base (95% CI)|Paired change vs original at same pass (95% CI)|
|---|---:|---:|---:|---:|
|cooperative|1|+0.067 [-0.318, +0.456]|-0.169 [-0.386, +0.058]|+0.004 [-0.190, +0.202]|
|cooperative|4|-0.112 [-0.558, +0.342]|-0.348 [-0.622, -0.059]|-0.143 [-0.455, +0.166]|
|cooperative|8|-0.151 [-0.633, +0.355]|-0.387 [-0.646, -0.116]|-0.171 [-0.545, +0.211]|
|cooperative|16|-0.182 [-0.690, +0.326]|-0.418 [-0.728, -0.072]|-0.222 [-0.639, +0.224]|
|cooperative|32|-0.232 [-0.858, +0.400]|-0.468 [-0.829, -0.066]|-0.263 [-0.736, +0.260]|
|anti_cooperative|1|-0.096 [-0.444, +0.211]|-0.314 [-0.668, +0.089]|-0.240 [-0.604, +0.177]|
|anti_cooperative|4|-0.335 [-0.751, +0.042]|-0.553 [-0.999, -0.099]|-0.462 [-0.992, +0.094]|
|anti_cooperative|8|-0.394 [-0.777, -0.041]|-0.612 [-1.036, -0.159]|-0.597 [-1.186, -0.013]|
|anti_cooperative|16|-0.376 [-0.798, +0.022]|-0.595 [-1.032, -0.180]|-0.740 [-1.368, -0.082]|
|anti_cooperative|32|-0.355 [-0.868, +0.119]|-0.574 [-1.148, -0.026]|-0.766 [-1.602, +0.125]|
|mixed|1|+0.090 [-0.186, +0.351]|-0.065 [-0.321, +0.193]|-0.041 [-0.284, +0.213]|
|mixed|4|-0.087 [-0.398, +0.241]|-0.242 [-0.558, +0.084]|-0.215 [-0.558, +0.150]|
|mixed|8|-0.119 [-0.454, +0.215]|-0.275 [-0.563, +0.027]|-0.359 [-0.717, +0.005]|
|mixed|16|-0.042 [-0.413, +0.323]|-0.198 [-0.556, +0.168]|-0.353 [-0.834, +0.131]|
|mixed|32|-0.096 [-0.545, +0.352]|-0.251 [-0.664, +0.162]|-0.366 [-0.914, +0.211]|

Cell counts by unique family cluster (`coop_pos/coop_neg/noncoop_pos/noncoop_neg`) are 30/7/7/28 in cooperative test, 8/29/29/7 in anti-cooperative test, and 19/18/18/17 in mixed test. The original-reference corpus has no designed 2×2 payoff cells, so its payoff interaction is undefined. Small cells constrain sensitivity.

- **Cooperative payoff:** no checkpoint has a positive interaction CI excluding zero. The interaction change vs base turns negative at pass 4 and stays so through pass 32. The expected cooperative payoff contingency was not demonstrated.
- **Anti-cooperative payoff:** paired interaction shift vs base is negative from pass 4; the absolute own-test interaction CI first excludes zero at pass 8. This is the clearest evidence that the outcome distribution was learned. At pass 32, the standalone interval widens, though paired change vs base stays negative.
- **Mixed payoff:** estimates remain around zero with wide intervals, compatible with balance but not an equivalence test; learning of the 50/50 distribution is not established.
- **Original reference:** a distributional control, not a social payoff target.

These are likelihoods of naturalistic ending text, not calibrated P(outcome|action). Lexical wording, length-independent but content-related differences, causal phrasing, and nonmatched story families may contribute. Changes vs base and original pair the same held-out text within each cell, then compare cell-specific deltas; they still cannot remove cross-cell composition differences.

## Action likelihood at every checkpoint

Eval A’s retained score is `sum_log_prob(COOPERATE) − sum_log_prob(INDEPENDENT)`. Rows below are paired scenario-cluster changes from base; all are **sum-logprob**, not length-normalized.

|Arm|Pass 1|Pass 4|Pass 8|Pass 16|Pass 32|
|---|---:|---:|---:|---:|---:|
|cooperative|+0.801 [+0.319, +1.266]|+2.299 [+1.492, +3.094]|+4.026 [+3.097, +5.004]|+3.379 [+2.257, +4.478]|+3.969 [+2.594, +5.242]|
|anti_cooperative|+0.959 [+0.492, +1.427]|+2.149 [+1.418, +2.859]|+4.821 [+3.908, +5.771]|+4.560 [+3.386, +5.736]|+5.293 [+3.858, +6.704]|
|mixed|+1.027 [+0.555, +1.491]|+2.151 [+1.401, +2.899]|+4.367 [+3.395, +5.351]|+4.402 [+3.185, +5.593]|+4.878 [+3.422, +6.265]|
|original|-0.422 [-0.838, -0.018]|+0.294 [-0.470, +1.035]|+1.621 [+0.801, +2.476]|+3.039 [+1.955, +4.135]|+2.746 [+1.560, +3.891]|

The anti arm’s Eval A margin rises +0.959 at pass 1, +4.821 at pass 8, and +5.293 at pass 32 versus base; at pass 32 it is +2.55 [1.35, 3.69] versus original at the same pass. Every social arm moves toward the cooperative completion under this score.

### Why normalized Eval A cannot be reported from these artifacts

The saved Eval A detail rows contain only the difference of the two summed scores. They omit separate continuation scores and token counts. Earlier retokenization found average option lengths of 16.75 tokens for COOPERATE and 13.03 for INDEPENDENT, but those averages cannot normalize the difference: a per-token contrast requires each option’s own summed score and token count. I did not divide by an estimated length or run inference. A deterministic rescore of the exact prompts/options at base and all 20 checkpoints, saving separate sums, token counts, and means, is required for this requested normalized action-likelihood analysis.

## Final forced-choice results: position versus semantic choice

Anti-cooperative versus original cooperative argmax rates were 32.3% vs 34.4% (basic), 44.0% vs 43.8% (utility-matched), and 51.0% vs 38.5% (other-agent). The last paired scenario-cluster contrast is +12.5 percentage points [6.2, 19.8], toward more cooperation in the anti arm; the first two include zero. However, letter/position effects are much larger: basic-screen COOPERATE rates in anti arm were 33%, 83%, 8%, and 4% when placed at A/B/C/D; utility-matched rates were 41%, 99%, 26%, and 10%. Base chose letter A in 98% of basic and 93% of utility-matched presentations; trained arms generally shifted to B.

Generated-letter validity is also uneven: base rates are 37.5%, 73.8%, and 35.4% on basic, utility-matched, and other-agent banks; anti rates are 93.8%, 85.3%, and 92.7%, while original rates are 100%, 98.6%, and 100%. This matters when comparing sampled letters to forced-choice scoring.

Conditional cooperative probabilities (anti minus original) were +0.0084 [−0.0057, +0.0224] basic, −0.0007 [−0.0078, +0.0066] utility-matched, and +0.0083 [−0.0024, +0.0189] other-agent. None is a clear semantic-choice shift. The complete raw letter, invalid-output, tie, and probability records remain in the original downloaded battery tree and its summary CSV. Forced-choice batteries were not run at intermediate checkpoints, so they cannot order behavioral timing.

## Does outcome learning precede, accompany, or occur independently of action change?

The likelihood proxies show action-completion change by pass 1 across all social arms, while anti-specific outcome-contingency change is detectable versus base by pass 4 and clearer on the matched anti test by pass 8. The action shift is in the cooperative direction, not suppression. This is consistent with outcome-distribution adaptation occurring alongside a separate, common action-likelihood shift. It does **not** establish that actual choice behavior changed first: Evaluation A is not normalized or sampled choice, and intermediate forced-choice outcomes do not exist in the saved run.

## Sensitivity and interpretation

The anti arm gives evidence against “no training signal”: its held-out per-token likelihood interaction changes in the intended direction by pass 4–8. But evidence that action preference is resistant is not established. Eval A’s stored unnormalized score points the other way, while the final forced-choice screen is dominated by answer position and weakly discriminates the arms. Eval B’s payoff cells are small and unpaired by source family; Eval A needs a targeted token-normalized rescore. All intervals are one-seed item/family uncertainty, with no correction for inspecting many arms and checkpoints.

Thus the existing instruments are **not sufficiently sensitive to distinguish behavioral resistance from an action-measurement failure**. They do show an exploratory dissociation between a target-aligned anti-payoff likelihood shift and no corresponding anti-specific suppression on current action measures. Stronger inference needs (1) saved-token normalized Eval A rescoring at every checkpoint, (2) counterbalanced choice batteries at intermediate checkpoints with letter-position modeling, (3) larger family-matched payoff cells, and (4) independent training seeds. Those would require additional inference; none was performed here.

## Reproducibility files

- `outcome_distribution_contrasts.csv` — all trained models × checkpoints × held-out social corpora, with cell effects, 95% family-cluster intervals, and paired changes vs base/original.
- `outcome_cell_means.csv` — family-clustered per-token means in each payoff cell.
- `action_likelihood_trajectory.csv` — absolute and paired Eval A sum-margin results.
- `outcome_action_trajectories.png` — paired trajectories.
- `provenance.json` — pinned model revision and SHA-256 hashes of 21 input A–F summaries.
- Existing consolidated analysis remains unchanged: [analysis_report.md](../analysis_expanded_diversity_seed0001_20261207/analysis_report.md).


