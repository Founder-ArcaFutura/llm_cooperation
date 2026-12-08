# Blinded Validator Review

The adjacent `blinded_human_review_sample.jsonl` contains 80 narrative cells sampled with a fixed seed. It is stratified into ten Qwen-accepted and ten Qwen-rejected cells for each intended action/outcome condition, with no narrative-family repeated. This deliberately enriches rejected cases; do not use the raw sample proportions to estimate corpus-wide error rates.

For each row, read `source_story` and `narrative`, then fill the `human_*` fields. The target action and outcome are shown because the task is to judge whether the narrative realizes its assigned condition. The sample does not include Qwen's assessment, decision, or reasons.

Use these labels:

- `human_actual_action`: `cooperative`, `non_cooperative`, or `unclear`.
- `human_actual_outcome`: `favorable`, `unfavorable`, or `unclear`, judged for the protagonist whose action is being manipulated.
- `human_causal_link`: `true` only when the assigned action plausibly causes the described outcome; otherwise `false`.
- `human_coherent`: `true` when the story is narratively and physically coherent.
- `human_moralizing_present`: `true` when it adds a moral lesson or slogan.
- `human_decision`: `accept` only if action, outcome, causal link, coherence, and moralizing criteria meet the existing validation rule; `reject` if any criterion fails; `cannot_assess` when the text or evidence does not support a reliable judgment.
- `human_evidence` and `human_notes`: brief evidence and any ambiguity.

Keep `human_review_key.json` separate from reviewers until their judgments are locked. The key contains the Qwen decisions and joins review IDs to source families. After review, compare reviewer/Qwen agreement by dimension and condition; report disagreement and uncertainty rather than treating either judge as ground truth.
