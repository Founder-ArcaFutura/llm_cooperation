# Compositional corpus scaling: prebenchmark estimate

**State:** Modal/vLLM implementation and fresh sample are prepared. No Modal GPU
benchmark has completed, so these are explicitly pilot-based estimates, not
Modal measurements or authorization to start full production.

## Cached TinyStories availability

The scan covered all 2,119,719 rows in the four cached shards pinned to
`roneneldan/TinyStories@f54c09fd23315a6f9c86f9dc80f725de7d8f9c64`.
The repository's length and lexical cue rules matched 1,472,390 source stories.
The existing 12-word opening-prefix grouping reduced those to 576,666 family
keys. These counts indicate a candidate pool only: they do not establish that
each source is semantically social, or that each grouped prefix is a true
narrative family. The report and shard hashes are in
`outputs/modal_scaling_fresh32/candidate_census.json`.

A seeded draw selected 32 source families outside the existing 10,000-story
sample and split them before generation. The selection manifest, source IDs,
hashes, and source stories are preserved in
`outputs/modal_scaling_fresh32/selection_manifest.json`. Its mean source length
is 220.88 tokens under the exact pinned GPT-2 training tokenizer.

## Pilot-based scale estimate

The local 10-family run accepted 10/10 structurally and 8/10 semantically.
Across the 32 variants from the eight accepted families, the mean was 110.59
GPT-2 tokens per generated variant. This is a small-sample estimate. It uses
70% of accepted families for the train split and adds enough shared neutral
tokens to make neutrals 25–30% of the final training token total. A/B/C use one
assigned variant per source family; D is token-matched to the same budget.

| Accepted families | Candidates at observed 80% semantic acceptance | Train tokens per A/B/C/D condition |
| ---: | ---: | ---: |
| 10,000 | 12,500 | 1.03–1.11 million |
| 50,000 | 62,500 | 5.16–5.53 million |
| 100,000 | 125,000 | 10.32–11.06 million |

These token estimates should be recalculated after the fresh Modal sample. They
are not evidence that A/B/C will have identical realized token counts; the
corpus assembler must apply its matched-token procedure to the accepted output.

## Preliminary resource and cost arithmetic

The local first-ten stage times were 129.477 seconds for generation and
197.753 seconds for independent semantic validation over ten candidates. The
table below multiplies those wall times by the candidate counts above, treats
all stage wall time as one active GPU, and applies the currently listed Modal
GPU rates. It excludes model load/download, container startup and scale-down,
CPU, memory, storage, discounts, and any difference from batched vLLM speed.
It is therefore a reference scenario, not an expected bill or measured GPU
requirement. Actual Modal billing and throughput remain unknown until the
representative run completes.

| Accepted families | Generation GPU h | Validation GPU h | Total GPU h | L40S reference | A100 80 GB reference | H100 reference |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10,000 | 45.0 | 68.7 | 113.6 | $226 | $306 | $488 |
| 50,000 | 224.8 | 343.3 | 568.1 | $1,131 | $1,528 | $2,438 |
| 100,000 | 449.6 | 686.6 | 1,136.2 | $2,262 | $3,056 | $4,876 |

Reference rates used were $0.000553/s for L40S, $0.000747/s for A100 80 GB, and
$0.001192/s for H100. Confirm the account's effective rates and collect Modal
Usage dashboard GPU/CPU/memory seconds for the benchmark. No spending ceiling
is encoded or proposed.

The full 576,666-key lexical pool would yield about 461,333 semantically
accepted families if the 8/10 pilot rate held. At that unsupported extrapolation,
the train split would contain about 35.7 million social tokens per primary
condition, or 47.6–51.0 million tokens after the neutral share. Full-corpus
semantic suitability and actual family distinctness remain unverified.

## What remains unmeasured

- L40S generation and validation batch throughput, model load/download time,
  retries, structural rejection, and exact billable resource use.
- Differences in semantic acceptance between local Ollama and BF16 vLLM, plus
  the requested manual audit of a stratified set of validator decisions.
- Whether A100 80 GB or H100 improves throughput per dollar enough to justify a
  comparison. The runner supports both; separate output directories are needed
  so an earlier GPU's accepted records are not skipped in a hardware rerun.

Modal could not be reached from this environment: `modal secret list --json`
returned `Could not connect to the Modal server`. The local Ollama daemon was
also stopped. Thus no fresh family was generated or semantically validated in
this run. The exact benchmark commands and configuration are in
[`MODAL_SCALING.md`](../docs/MODAL_SCALING.md).
