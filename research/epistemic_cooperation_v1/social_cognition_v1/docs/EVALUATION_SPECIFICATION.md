# Coupled Priors: longitudinal social cognition and capability retention

## Frozen objective and inference population

Compare the untouched `Qwen/Qwen2.5-1.5B` base revision
`8faed761d45a263340a0528343f099c05c9a4323` with every anti-cooperative
checkpoint, indexed by actual prediction-token exposure, corpus passes, and
optimizer updates. This is exploratory, one anti-cooperative seed. It cannot
identify a training-arm causal effect or a population-level effect. Add matched
cooperative, mixed-payoff, neutral/reference arms and additional seeds under the
same protocol when available.

## Benchmark set and scoring channels

Primary social measures are the entire Social IQa labelled validation split and
the official BigToM labelled items, stratified by the official task/condition
metadata (forward belief true/false, forward action, backward belief and
control variants exactly as encoded in the released data). PIQA, ARC-Easy, and
HellaSwag are capability controls. HellaSwag remains a broad contextual
reasoning measure because it can contain social situations. Use all publicly
labelled evaluation rows in the selected official split and record row counts,
source revisions, and hashes before scoring. Do not use benchmark training
examples as few-shot demonstrations.

Keep four score families separate:

1. **Official harness score**: upstream zero-shot task implementation and
   metric, task configuration, harness commit, dependencies, and dataset
   revision recorded. Current task names to resolve against the pinned harness
   are `siqa` (Social IQa), `piqa`, `arc_easy`, and `hellaswag`. BigToM has no
   verified upstream harness task and uses the official project data/condition
   definitions with this repository's frozen evaluator.
2. **Direct answer-content likelihood**: score each complete candidate after
   the same item prompt; record summed and token-mean log likelihood, candidate
   token count, correct rank, correct minus best-incorrect and correct minus
   mean-incorrect margins. Reject a prompt/candidate pair if tokenization
   changes the already-tokenized prompt prefix; this prevents a silent boundary
   scoring error.
3. **Counterbalanced answer selection**: for each item use every cyclic shift of
   its choices, which puts each semantic answer in every answer position exactly
   once. Schedules and seed are fixed across models. Record generated letter,
   mapped semantic answer, invalid output, correctness, and likelihood-based
   choice separately. The item/scenario family, not each permutation, is the
   resampling unit.
4. **Position diagnostics**: report generated-letter preference, position
   conditioned accuracy, answer entropy, within-item semantic consistency, and
   exact permutation invariance. Never use letter accuracy as the only primary
   outcome.

Prompts are zero-shot and use a fixed plain-text format with no chat template,
unless an upstream official task requires otherwise. Record both templates.
Precision is BF16 for the base and all checkpoints; tokenizer revision is the
base model revision above. A checkpoint must retain the original tokenizer
files and pass hash/config/load checks before evaluation.

## Ingestion and provenance

The evaluator accepts already materialized official JSON/JSONL/CSV files so
data acquisition does not silently mutate item definitions. Adapters map the
official Social IQa schema (`context`, `question`, `answerA`–`answerC`, 1-based
`label`), PIQA (`goal`, `sol1`, `sol2`, zero-based `label`), ARC-Easy (question,
labelled choices, answer key), HellaSwag (context, endings, label), and BigToM
released items into one canonical item schema. BigToM ingestion requires an
explicit, source-derived condition field; it fails closed if condition labels
or answer keys are absent. The official BigToM repository currently describes
25 controls and 5,000 model-written evaluations. Preserve all files and
condition distinctions; do not generate replacement items.

Before GPU execution, resolve and write immutable dataset/harness revisions,
per-file SHA-256 hashes, sample counts, official task identifiers, prompt
hashes, Python/package versions, and benchmark-to-training-corpus overlap
audit. Dataset source commits and canonical JSONL hashes are recorded in
`manifests/resolved_datasets.json`; check that file before model inference.
The benchmark-to-training-corpus overlap audit remains pending.

Checkpoint inventory uses the recovery archive's checkpoint receipts and
`checkpoint_committed` provenance rows as expected metadata and hash receipts.
The recovery archive contains no model weight payload. For each remote model
file, compare actual SHA-256 with the receipt and record loadability; a receipt
hash or dashboard-reported storage size is not a substitute for reading the
actual bytes.

## Statistical analysis

Produce item-level and checkpoint-level results. For each task report raw
accuracy, change from base, appropriate chance-adjusted accuracy, conditional
accuracy by answer position, answer entropy, invalid response rate, direct
likelihood margins, and paired bootstrap intervals. For multi-choice chance is
`1 / number_of_choices`; BigToM control tasks use their official number of
options. Bootstrap item/scenario family IDs with replacement (2,000 replicates,
fixed seed); draw each item's full set of permutations together.

Report above-chance retention only when base accuracy exceeds chance by at least
0.05 and its bootstrap lower bound is above chance:
`R(t) = (accuracy(t) - chance) / (accuracy(base) - chance)`. Otherwise emit null
and the reason. Do not clip retention to [0, 1]. Retain individual task curves;
an exploratory social-minus-control standardized contrast is secondary and
cannot replace them.

Temporal comparisons against cooperation, likelihood preference, answer-position
bias, language-model perplexity, loss, and token exposure are descriptive.
Estimate change points with uncertainty, show all checkpoint observations,
and state that one seed cannot identify causal mediation. Do not claim
disproportionate social loss solely from a pooled index.

## Execution and durable artifacts

Run all tasks per checkpoint after one model load. Append checkpoint/item rows
to resumable JSONL files, fsync on checkpoint completion, and write a receipt
with row count, source hashes, model hash, and output hash. Store raw outputs,
aggregates, figures, manifests, and a compressed hash-indexed recovery archive
under `/lambda/nfs/epistemic-cooperation/artifacts/evaluations/coupled-priors-v1/`.
Keep weights and trainer states outside Git; commit code, small manifests,
reports, and compact aggregates only after review. Verify a second remote read
of the completed archive and every listed hash before terminating the instance.

## Known limitations and required follow-up

- Single anti-cooperative seed; no matched arms are presently in this run.
- Social IQa question-type categories are not assumed; report a category only
  when an official/released annotation supports it, otherwise label a
  transparent post-hoc taxonomy exploratory.
- Benchmark linguistic/domain overlap with training stories is not yet audited.
- Model-sized floor/ceiling checks and BigToM per-condition counts are pending
  the pinned benchmark ingestion and base smoke.
- Mechanistic activation, Hau landmarks, representational similarity, and
  prompt trajectories are a separate optional module and do not gate this suite.
- No current score is fabricated or inferred from training loss or earlier
  cooperative behavior evaluations.

## Future matched arms

Use the identical pinned code, revisions, file hashes, templates, BF16 runtime,
presentation schedule, bootstrap seed, base model, and analysis. Add arm, seed,
checkpoint token exposure, corpus-pass count, and optimizer update as manifest
fields. Never align arms by checkpoint ordinal when their actual token exposures
differ; interpolate only for explicitly labelled descriptive contrasts.
