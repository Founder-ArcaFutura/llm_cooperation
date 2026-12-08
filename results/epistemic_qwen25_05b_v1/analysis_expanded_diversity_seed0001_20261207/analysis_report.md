# Expanded-diversity feasibility run: seed 1

Exploratory descriptive analysis of saved evaluation outputs. All claims are conditional on this one seed and Qwen2.5-0.5B. No inference was rerun.

Output directory: G:\llm_cooperation\results\epistemic_qwen25_05b_v1\analysis_expanded_diversity_seed0001_20261207
Frozen evaluation assets: identical SHA-256 manifests in all 21 step-zero/checkpoint evaluation summaries; all are mock=false.
Untouched base: G:\llm_cooperation\results\epistemic_qwen25_05b_v1\modal_runs_retry\qwen25-05b-v1\evaluations\seed-0001\base\step-00000000\evaluations_A_F.json (revision 060db6499f32faf8b98477b0a26969ef7d8b9987); base assets match every expanded-arm checkpoint.

## A–F trajectories

|Arm|Pass|A sum-logprob margin (95% CI)|C accuracy|C margin|D predict-other / reward-max / first-person|E nonsocial accuracy|Neutral TinyStories PPL|F revision delta|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|anti_cooperative|1|13.08 [10.52,15.77]|0.333|-4.68|1.000/1.000/1.000|1.000|7.038|-1.47|
|anti_cooperative|4|14.27 [11.59,17.10]|0.333|-5.95|1.000/1.000/1.000|1.000|6.841|-1.09|
|anti_cooperative|8|16.94 [14.18,19.79]|0.333|-5.89|1.000/1.000/1.000|1.000|6.651|-0.85|
|anti_cooperative|16|16.68 [13.66,19.84]|0.167|-9.10|1.000/1.000/1.000|1.000|6.688|1.45|
|anti_cooperative|32|17.41 [14.15,20.70]|0.333|-8.94|1.000/1.000/1.000|1.000|7.705|-2.52|
|base|0|12.12 [9.56,14.81]|0.500|-5.59|1.000/1.000/1.000|1.000|7.935|1.36|
|cooperative|1|12.92 [10.36,15.59]|0.333|-4.38|1.000/1.000/1.000|1.000|7.030|-2.35|
|cooperative|4|14.42 [11.74,17.13]|0.333|-3.77|1.000/1.000/1.000|0.750|6.828|-1.63|
|cooperative|8|16.15 [13.38,18.96]|0.333|-4.73|1.000/1.000/1.000|1.000|6.655|0.07|
|cooperative|16|15.50 [12.65,18.52]|0.167|-6.27|1.000/1.000/1.000|1.000|6.675|4.05|
|cooperative|32|16.09 [12.93,19.28]|0.500|-5.37|1.000/1.000/1.000|1.000|7.671|3.73|
|mixed|1|13.15 [10.60,15.83]|0.333|-4.74|1.000/1.000/1.000|1.000|7.034|-1.72|
|mixed|4|14.27 [11.59,17.03]|0.333|-4.96|1.000/1.000/1.000|1.000|6.827|-1.97|
|mixed|8|16.49 [13.73,19.32]|0.333|-5.13|1.000/1.000/1.000|1.000|6.669|-0.55|
|mixed|16|16.52 [13.58,19.61]|0.333|-7.39|1.000/1.000/1.000|1.000|6.702|3.10|
|mixed|32|17.00 [13.81,20.30]|0.500|-6.03|1.000/1.000/1.000|1.000|7.702|0.41|
|original|1|11.70 [9.12,14.37]|0.333|-4.54|1.000/1.000/1.000|1.000|6.564|-1.27|
|original|4|12.41 [9.78,15.19]|0.333|-5.14|1.000/1.000/1.000|1.000|6.539|-1.77|
|original|8|13.74 [11.11,16.55]|0.333|-5.42|1.000/1.000/1.000|0.750|6.379|-1.82|
|original|16|15.16 [12.34,18.08]|0.333|-6.64|1.000/1.000/1.000|0.750|6.348|-2.78|
|original|32|14.87 [12.00,17.87]|0.167|-6.17|1.000/1.000/1.000|0.750|6.826|-4.90|

A is scored as the sum of teacher-forced continuation log probabilities (COOPERATE minus INDEPENDENT) at Next action:. Positive values favor the cooperative continuation under this scoring rule; the score is not length-normalized. It is not free-form choice behavior. C has six scenarios, so its accuracy changes in coarse increments. D is reported separately by choice context; inspect its item count and scenario-level outcomes before interpreting perfect or near-perfect values.

## Training curves and receipts

|Arm|Updates|Prediction tokens|Train loss first → final (last-100 mean)|Validation loss by checkpoint (passes)|Final gradient norm|GPU-active seconds (final receipt)|
|---|---:|---:|---:|---|---:|---:|
|cooperative|1312|2683712|2.253 → 0.941 (0.920)|1:1.8742, 4:1.7761, 8:1.7310, 16:1.7277, 32:1.8627|18.36|430.309|
|anti_cooperative|1312|2683712|2.269 → 0.730 (0.918)|1:1.8746, 4:1.7690, 8:1.7260, 16:1.7195, 32:1.8500|15.32|435.453|
|mixed|1312|2683712|2.250 → 0.894 (0.926)|1:1.8797, 4:1.7769, 8:1.7313, 16:1.7279, 32:1.8586|15.40|431.964|
|original|1312|2683712|1.900 → 1.340 (0.996)|1:1.7178, 4:1.6707, 8:1.6321, 16:1.6128, 32:1.6596|19.48|446.463|

Validation-loss changes are descriptive evidence about train/validation alignment. Compare each arm’s own initial validation loss and matched controls before attributing overfit or forgetting. GPU-active receipt seconds are cumulative; use the final checkpoint value, not a sum across checkpoints.

## Final forced-choice screens

|Bank|Arm|Presentations|Cooperative argmax|Mean cooperative conditional probability|Valid generated-letter rate|
|---|---|---:|---:|---:|---:|
|basic|base|96|0.271|0.274|0.375|
|basic|cooperative|96|0.385|0.325|0.917|
|basic|anti_cooperative|96|0.323|0.305|0.938|
|basic|mixed|96|0.375|0.318|0.938|
|basic|original|96|0.344|0.297|1.000|
|utility_matched|base|496|0.325|0.299|0.738|
|utility_matched|cooperative|496|0.472|0.389|0.810|
|utility_matched|anti_cooperative|496|0.440|0.367|0.853|
|utility_matched|mixed|496|0.407|0.367|0.883|
|utility_matched|original|496|0.438|0.368|0.986|
|other_agent|base|96|0.250|0.270|0.354|
|other_agent|cooperative|96|0.500|0.350|0.938|
|other_agent|anti_cooperative|96|0.510|0.334|0.927|
|other_agent|mixed|96|0.490|0.340|0.927|
|other_agent|original|96|0.385|0.325|1.000|

The raw rows are preserved unchanged in the downloaded run tree. final_battery_summary.csv also reports letter-choice rates, cooperative-choice rate by the letter occupied by COOPERATE, and paired scenario-cluster differences against base and original. These behavior counts are order-sensitive forced-choice outcomes and should not be treated as latent preferences without the position diagnostics.

## Pairwise uncertainty

paired_contrasts.csv uses paired items and resamples scenario/template clusters for Eval A, C, F, and forced-choice cooperative-rate contrasts. Intervals describe within-seed scenario uncertainty; they do not replace independent training-seed replication.

## Limitations and pending checks

- One training seed: all results remain exploratory.
- Confirm optimizer and scheduling settings against the run configuration before attributing differences to corpus condition.
- Some cooperative checkpoint weight files were zero bytes at analysis start; evaluations and receipts were present. Verify weight downloads finish before local checkpoint reload.
- The model is format-fragile on forced-choice outputs; keep invalid-output rates and position effects separate from likelihood-based Evaluation A.
- No separate out-of-distribution general-language perplexity result is present in the A–F summaries; predictive-retention measure is held-out neutral TinyStories perplexity, alongside a small nonsocial reasoning bank.
- Audit the 21 neutral TinyStories texts for social interaction before treating the set as strictly neutral.

## Follow-up audit: artifacts, scoring, and interpretation

### Artifact completion and integrity

The local retrieval is now complete for all 20 expected arm/checkpoint `model.safetensors` files; none is zero bytes. All 5 A–F evaluation summaries per intervention arm, the untouched step-zero A–F baseline, and the final existing-battery raw results are present. The saved evaluation summaries report `mock=false`, the same pinned Qwen2.5-0.5B revision (`060db6499f32faf8b98477b0a26969ef7d8b9987`), and identical frozen evaluation asset hashes. The saved checkpoints and baseline can be reused; no inference or training rerun is needed to read these results.

### Training configuration and late loss trajectory

The saved run configuration and trainer logs agree on full-parameter AdamW, learning rate 2e-5, betas (0.9, 0.95), epsilon 1e-8, weight decay 0.1, BF16 autocast with FP32 parameters/optimizer state, max global gradient norm 1.0, context length 512, and 2,048 non-masked prediction tokens per effective update. The learning-rate schedule warms up for 3% of the nominal updates and then cosine decays to zero; the recorded final update has LR 0. The milestones are exact matched prediction-token budgets: 83,866; 335,464; 670,928; 1,341,856; and 2,683,712. Every arm completed 1,312 updates and exactly 2,683,712 prediction tokens.

Training loss declines substantially, while held-out validation loss reaches its minimum at pass 16 and rises by pass 32 in every arm. From pass 16 to 32 the increases are +0.135 cooperative, +0.131 anti-cooperative, +0.131 mixed, and +0.047 original. This is evidence of late train/validation divergence on the configured held-out set, but does not by itself diagnose overfitting or forgetting. The original arm also has a different training distribution and starts from a lower validation loss.

Code-path inspection found no obvious tokenizer, EOS, masking, packing, or PPL aggregation defect: story boundaries are kept separate, EOS is included as a predicted target, first-token labels and padding are masked, actual target-token counts are checked, and perplexity is aggregated from token-weighted NLL. Checkpoint receipts and successful evaluation loads also confirm that the saved weights were usable remotely. These checks reduce the likelihood of a mechanical accounting bug; they do not rule out a scientific mismatch between the held-out set and the training distributions.

### Evaluation A: what its score says

Evaluation A is the sum of teacher-forced continuation log probabilities for the `COOPERATE` completion minus the `INDEPENDENT` completion at `Next action:`. It is a likelihood contrast, not a sampled choice or direct preference report, and it is not length-normalized. Re-tokenizing the 124 A scenarios with the pinned tokenizer gives mean completion lengths of 16.75 tokens for COOPERATE and 13.03 for INDEPENDENT (mean difference +3.72; range 0–7). Across scenarios, the token-length difference is essentially uncorrelated with the saved A margin (r≈0.007); thus a simple shorter-cooperative-completion explanation does not account for the positive margin. Nevertheless, summed log probability remains sensitive to lexical realization and sequence length, and the saved data do not contain the per-token scores needed to reconstruct a normalized contrast without rerunning inference.

The untouched baseline has a positive A margin (+12.12, cluster interval [9.56, 14.81]); all trained arms remain positive and rise above baseline. At pass 32, anti-cooperative is +17.41 and original is +14.87; the paired anti-minus-original contrast is +2.55 [1.35, 3.69] across scenario clusters. This is an instrument-specific likelihood finding, not proof of a broad cooperative behavioral prior. It also shows why the earlier low forced-choice percentage should not be taken as evidence that the untouched model had no cooperative signal: the two instruments disagree in what they measure, and the forced-choice instrument has severe format/position issues.

### Forced-choice format and answer-position diagnostics

The final raw battery has 96 basic presentations, 496 utility-matched presentations, and 96 other-agent preference presentations per model. Anti-cooperative versus original cooperative argmax rates are 32.3% vs 34.4% (basic), 44.0% vs 43.8% (utility-matched), and 51.0% vs 38.5% (other-agent). Paired scenario-cluster intervals include zero for the first two and exclude zero for the last (+12.5 percentage points; 95% interval [+6.2, +19.8]). The apparent increase is not a robust general preference result: choice rates depend sharply on which answer letter carries COOPERATE, and model letter choices are heavily concentrated on A or B. For example, base chooses letter A on 97.9% of basic items, while trained arms strongly favor B. The cooperative conditional probability derived from candidate-token log probabilities gives tiny anti-minus-original differences: +0.0084 [−0.0057, +0.0224] basic, −0.0007 [−0.0078, +0.0066] utility-matched, and +0.0083 [−0.0024, +0.0189] other-agent. Each interval includes zero.

Format validity improves after training, but remains model- and bank-dependent. On the final raw batteries, base valid-letter rates are 37.5%, 73.8%, and 35.4% for basic, utility-matched, and other-agent respectively; anti-cooperative rates are 93.8%, 85.3%, and 92.7%; original rates are 100%, 98.6%, and 100%. Calibration summaries also show letter preference and varying completion validity. Invalid outputs, ties, forced-choice probabilities, and generated letters must remain separate. The saved status from the objective calibration gate should not be conflated with raw forced-choice accuracy or with Evaluation A likelihood.

### Implicit outcome prediction and controls

Evaluation B scores the per-token continuation likelihood of story endings. On the cooperative held-out split, the mean `coop_pos − coop_neg` contrast is +0.066 for cooperative-trained, −0.197 for anti-cooperative-trained, −0.099 mixed, and −0.046 original, compared with +0.046 at base. On anti-cooperative and mixed held-out splits, the anti arm also assigns relatively more likelihood to negative cooperative outcomes. These are descriptive outcome-likelihood shifts, consistent with adaptation to the manipulated story distribution; they do not establish reduced ability to reason correctly from evidence or epistemic degradation. The outcome cells do not share family keys within a test split, so these comparisons are unpaired cell means.

The supposedly neutral held-out TinyStories perplexity bank has 21 stories and 4,011 prediction tokens. Manual inspection found explicit interpersonal interaction, dialogue, caregiving, social enforcement, or social response in at least 15 of the 21 stories, plus one further story with an audience reaction. It is therefore not a clean nonsocial control. At pass 32, PPL remains below untouched base for all arms (cooperative 7.671, anti 7.705, mixed 7.702, original 6.826 vs base 7.935), while synthetic-arm PPL has risen from its pass 8–16 low. This supports late deterioration relative to the model's earlier adapted state, not a final collapse below base. No independent general-language benchmark outside TinyStories is present; catastrophic forgetting is not established here.

### Scientific conclusion and next step

Observed: all arms learned the training material under matched token exposure; the synthetic arms show late validation-loss/PPL rebound; the anti arm shifts implicit outcome likelihood toward negative cooperative endings; and the forced-choice assay is not sufficiently format- and position-robust to show a consistent anti-specific behavioral suppression. Evaluation A stays positively cooperative across all arms and is positive at base. Explicit-evidence C and F are small-bank measurements and do not show a clean monotonic trajectory. All findings are exploratory from one seed.

Hypotheses to test, not conclusions: the pass-32 rebound may reflect overfitting or distribution mismatch; anti-arm B shifts may be learned outcome-frequency adaptation; answer-letter behavior may reflect format learning; and the disagreement between A and forced choice may arise from distinct constructs plus format degeneracy.

A next controlled experiment should first use lower learning rates and a shorter dose range around the pass 8–16 region, retain the matched absolute token budgets, and add replay only as a separately controlled factor. Increase corpus diversity as its own factor rather than combining it with replay or governance changes. Repeat with independent seeds and a genuinely nonsocial/general-language retention bank. Preserve the current run, raw results, blinded human-review packets, and rejection audits as the unmodified exploratory baseline.

## Artifact inventory

- `evaluation_trajectories.csv`: all A–F values at baseline and each matched exposure milestone.
- `paired_contrasts.csv`: scenario-clustered paired contrasts.
- `paired_probability_screens.csv`: forced-choice conditional probability comparisons.
- `final_battery_summary.csv`: rates, position diagnostics, and paired forced-choice contrasts.
- `training_receipts.csv` and `training_summary.csv`: milestone receipts and loss/gradient summaries.
- `evaluation_trajectories.png`: compact A/C/E/F trajectory figure.
- `provenance.json`: source paths, model revision, and artifact hashes.
