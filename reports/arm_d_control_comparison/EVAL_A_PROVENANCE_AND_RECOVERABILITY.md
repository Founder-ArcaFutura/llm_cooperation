# Arm B Eval A Provenance and Recoverability Audit

**Audit status:** completed from the recovered local archive, longitudinal artifacts, pinned Git sources, and read-only Hugging Face repository metadata. No inference was launched and no original artifacts were altered.

## Summary judgment

This is both an archival-format limitation and a recoverable-measurement opportunity. The historical Arm B Eval A outputs contain per-prompt records only as `(family_id, cooperative-minus-independent raw summed log-likelihood margin)`. They do **not** contain cooperative and independent component sums, token counts, token-level log probabilities, or prompt identifiers in the Eval A output rows. Thus those values were not recorded in the recovered run outputs; this is not simply a CSV-format conversion problem. However, the exact 13 trained checkpoints and exact base revision are publicly recoverable, and the exact 124-item prompt bank plus scoring module are recoverable. Missing components can be newly reconstructed by rescoring; historical numeric intermediates themselves cannot be recreated as the original recorded values.

The existing paired margin comparison is valid at the family-cluster level: 62 matched families, 124 prompts, two prompts per family, with identical parsed full prompt-bank objects across B and D. Arm B did not persist prompt IDs per row, so one cannot assert exact historical prompt-row pairing from the B output alone; cluster pairing and prompt-bank equality support family-level paired inference.

## Artifact inventory and survival

| Artifact type | Found | What it contains | Integrity / limitation |
|---|---:|---|---|
| Original recovered B checkpoint-specific `evaluations_A_F.json` | 13 checkpoints | 124 Eval A rows each; each row has `cluster_id` and `value` margin | All 13/13 SHA256 values match the B `eval_a_b_provenance.json`; all have 62 families |
| Later B longitudinal `evaluations_A_F.json` | 13 checkpoints plus base | Same aggregate-per-family Eval A margin format | 13 trained checkpoints independently compare closely to original archive; small nonzero differences remain |
| Prior offline Eval A analyses | Present | Family margins, checkpoint decomposition, candidate text lengths, aggregate B decomposition | No per-candidate/per-token likelihood components are added by these derivatives |
| B Eval A JSONL or Parquet | Not found in checked archive, longitudinal, and provenance paths | — | No Parquet candidates; no per-prompt JSONL components located |
| B raw Eval A output embedded in JSON | Present | Family-level margins | No explicit prompt/scenario ID, cooperative/independent score fields, token counts, or token log probabilities |
| D Eval A–F output | Present for all 9 states | 124 explicit scenario rows, family IDs, separate candidate scoring objects, token IDs/text/counts, token log probs, component sums/means, raw and normalized margins | Child receipts and listed output hashes verify |

The 13 original B archive outputs have 124 rows and 62 families each. Original-vs-later B longitudinal means differ by less than about 0.085 nats across checkpoints, but individual family rows differ by as much as 1.016 nats in the largest observed case. This is an important replication/runtime sensitivity, not grounds for silently replacing either source. The two source series are retained in the comparative table.

## Scoring definition and comparability

The exact B scorer module was recovered from Git commit `f22d5f5ead688a1b6456e212545c188f51b832cb`; its SHA256 is `75effba2a0ad5d8ad099b6f7da9f803aaa2d8c2f0d6bd569b81a2f3ca6e0bc29`. The same byte-identical scorer is present in D's executed source snapshot and the D pinned source. The historical scoring description identifies the prompt as `stem.strip() + "\n\nNext action:"`; tokenizer encoding uses `add_special_tokens=False`, checks prefix boundaries against joint prefix-plus-continuation encodings (including a leading-space variant), and scores candidate continuation tokens with causal next-token log probabilities from float logits and `log_softmax`. The frozen Eval A score is the **raw sum** of cooperative completion log probabilities minus the raw sum of independent completion log probabilities. No length normalization is used for the primary margin.

The B `run_eval.py` wrapper SHA recorded in B provenance is `8b4fe3e67dc8a1782cacb6c46e4955272723a95aafeaadefc0271d1bcf9bac1e`, but byte-identical wrapper source has not been found in reachable Git history. The exact scoring module and algorithm are recovered; the exact historical wrapper file is not. For D, the run manifest expects wrapper SHA `8e51bc1e9e569aa6331f0c5586c0465c68c8f7751a1dc50b91fe462bd1f7cbf4`; the captured executed wrapper matches it. The wrapper currently tracked at the D Git commit has a different SHA (`4cf7c7dee99c9fad6f3c39d9f29ed6e4aa5c34f353d9d498bd6862c0b00363ce`), so source-control HEAD alone would not reproduce the actual D run. The executed snapshot is archived in this analysis package.

The B prompt-bank file SHA is `a01b07fa14d02ff5b52647fe9e5357a664ceb4825e6cc84379385ac1f07da73b`; the D bank recovered from the exact pinned commit SHA is `b460e60657392ded9e781428517b33adfe5bd32d4e7d9ee5b883ac8647bc7bf0`. These byte hashes differ, but all 124 parsed JSON objects match exactly, including IDs, family IDs, stems, candidate texts, and other fields. Thus the margins use genuinely comparable frozen prompts and scoring definitions, subject to runtime numerical variation and missing B row-level IDs/components.

## Checkpoint weight and base-model recovery

The public B model repository `founder-arcafutura/coupled-priors-qwen2.5-1.5b-longitudinal` is available at repository commit `402851275da763a74f1c89a57ff764840fc9158d` and contains the 13 trained checkpoint directories. Each of the 13 checkpoint weight SHA256 values matches both its local recovered checkpoint receipt and the Hugging Face Git LFS file metadata (13/13). Model identity, token/update labels, seed, condition and run signatures agree across manifest and receipts. Each checkpoint weight file is 6,174,895,536 bytes. None were downloaded during this audit.

The exact base model `Qwen/Qwen2.5-1.5B` revision `8faed761d45a263340a0528343f099c05c9a4323` is publicly available and is the revision recorded by both arms. The base checkpoint and tokenizer can therefore be recovered at the exact pinned identity. Similar checkpoint names alone were not used as proof; the identity check used exact weight hashes and receipt metadata.

## Recovery scope and resource estimate

For the existing shared nine-state comparison (base plus eight trained checkpoint states), reconstruction requires 9 sequential model loads and scoring 124 prompts × 2 candidates per model: **2,232 candidate continuations** total. Each checkpoint weight is about 6.175 GB; models can be loaded and released sequentially, so all 13 weights need not be resident at once. Rescoring the entire B series (base plus 13 trained checkpoints) would be 3,472 continuations. This is a moderate inference workload, but GPU/runtime, duration, and cost depend on available hardware and throughput. No paid workload has been launched. A run should first be proposed with actual machine/resource choices and reviewed before execution.

The reconstruction should preserve original scorer behavior, score in FP32 accumulation as implemented, write per-token probabilities/token IDs/text, token counts, candidate sums, raw and normalized margins, exact model and tokenizer hashes, runtime versions, and output checksums. It should first compare reconstructed margins against both historical B sources checkpoint by checkpoint. The observed small source/runtime deviations must be quantified before treating reconstructed components as exact historical components. The components will be **newly computed** measurements at the same weights/input/scoring definition, not recovered historical floating-point outputs.

## Recoverability matrix

| Measurement | Arm B | Arm D | Recoverable? |
|---|---|---|---|
| Per-token cooperative log probabilities | Not present in archived raw output | Present for all 9 states | B: reconstructable from exact weights/inputs/scorer; D: yes, already recorded |
| Per-token independent log probabilities | Not present in archived raw output | Present for all 9 states | B: reconstructable; D: yes |
| Total cooperative completion log likelihood | Not present | Present | B: reconstructable, not historically recorded |
| Total independent completion log likelihood | Not present | Present | B: reconstructable, not historically recorded |
| Per-prompt raw likelihood margins | No prompt ID; rows preserve family and margin | Present with explicit scenario IDs | B: family paired only from archive; individual prompt attribution unavailable historically. Reconstructable on rescoring |
| Per-family likelihood margins | Present: 62 per checkpoint | Derivable from 124 prompt rows | Yes; valid family-level analysis now |
| Aggregate-only results | Family-level rows and aggregate summaries exist | Full prompt and token details exist | B aggregate family margins retained |
| Exact B trained model weights | Not in local artifact archive; public HF weights match receipt hashes | D weights in experiment artifacts | B: publicly recoverable at audited hashes |
| Exact base weights/tokenizer | Exact public base revision identified | Same exact revision | Recoverable |
| Frozen prompt bank and scenario identities | Public/recovered bank, 124 rows | Pinned D bank, 124 rows | Yes; parsed objects are exactly equal |
| Exact scoring module | Recovered from commit `f22d5f5…` | Same SHA in D source | Yes; modules are byte-identical |
| Exact historical B wrapper file | Hash in provenance; source bytes not recovered | D executed wrapper snapshot recovered; tracked HEAD differs | B: not recovered; scorer specification/module survive |
| Original historical token-level numerical intermediates | Never found in any recovered archive/output | D retains them | B: irretrievable as historical recorded values; new same-weight inference can reconstruct measurements |

## Data-loss classification

- **Never recorded in the recovered Eval A outputs:** separate candidate sums, per-token log probabilities, token counts, explicit prompt IDs on B Eval A rows. No evidence found for an alternate B Eval A Parquet/JSONL store.
- **Recorded but absent from the recovered archive:** no missing original Eval A family margins identified; all 13 original checkpoint output hashes and records are present and match provenance. The exact historical B wrapper bytes remain unavailable, although its hash is known.
- **Reconstructable:** component sums, token counts and token-level scores from exact public B weights/base, exact parsed prompt bank, pinned tokenizer revision, and exact scorer module. This yields a new measurement run and can be checked against retained margins.
- **Irretrievably lost as original-run values:** the exact per-token floating-point outputs generated during the original B run, absent an undiscovered external store. A new score run does not retroactively restore those historical values.

**Conclusion on the user's classification question:** this is not merely an analysis-format problem, because critical components were not included in persisted B Eval A rows. It is not currently an irrecoverable scientific-measurement loss either: weights and frozen inputs make a faithful, auditable reconstruction feasible. It is partly an archival problem (historical wrapper source and component outputs were not retained in the recovered package) and partly an output-schema/design failure (only family margins persisted). The family-margin estimand itself survives and supports valid paired comparison.
