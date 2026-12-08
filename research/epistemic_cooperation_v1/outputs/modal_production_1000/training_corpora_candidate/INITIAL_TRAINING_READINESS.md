# Initial Training Readiness

## Corpus status

- The production run contains 1,000 social source stories: 964 structurally accepted and 553 semantically accepted across all four variants.
- The pre-generation source split is retained. The matched training files contain 413 accepted social stories in train, 67 in validation, and 73 in `test_implicit`.
- A disjoint neutral pool from the pinned TinyStories cache supplies 129 train, 18 validation, and 21 `test_implicit` anchors. The same source IDs are used in A/B/C/D within each split.
- Source-family split checks found no family key crossing splits and no source ID reused between social and neutral pools or across splits.

## Exact token supply

Counts use the cached `openai-community/gpt2` tokenizer at revision `607a30d783dfa663caf39e06633721c8d4cfcd7e`, with one EOS token added per story as in `research/pretraining_counterfactual_v1/data.py`.

| Condition | Train social tokens | Train neutral tokens | Train total tokens | Neutral share |
| --- | ---: | ---: | ---: | ---: |
| Cooperative payoff | 62,321 | 23,647 | 85,968 | 27.51% |
| Anti-cooperative payoff | 62,125 | 23,647 | 85,772 | 27.57% |
| Mixed payoff | 62,229 | 23,647 | 85,876 | 27.54% |
| Original reference | 84,993 | 23,647 | 108,640 | 21.77% |

A/B/C share the exact 129 neutral training anchors and are within 196 tokens of one another. D is 22,672 tokens larger than the largest synthetic arm because the untouched source stories are longer; it is 26.7% larger than the smallest synthetic arm. The corpus files preserve the full stories. A training run must enforce and record the same prediction-token budget in every condition; the files alone do not impose that schedule.

The current supply is about 86k social-plus-neutral tokens per synthetic condition for one pass. It is a small feasibility corpus, not evidence that a 30M–80M from-scratch model will be adequately trained. Repeated epochs can raise token exposure but also repeat this limited set of families, so intervention detectability and overfitting need to be checked together.

## Suggested first experiment

An 80-cell blinded human-review sample is prepared, stratified by condition and Qwen's accept/reject decision, with no source family repeated. Human judgments have not yet been collected; review it before treating the automated acceptance labels as established corpus quality.

Keep the preregistered conditions, architecture, tokenizer, and evaluation protocol fixed. Start with the four matched corpora and paired initialization seeds specified in the existing research specification. Use identical prediction-token budgets, context length, batching, optimizer schedule, and checkpoint/evaluation steps across conditions. Log both unique source coverage and cumulative token exposure so repeated epochs are visible. Treat this as a feasibility experiment and interpret a null result in light of the limited corpus size.

The corpus assembly utility now reads both current (`structural_status` / `semantic_status`) and legacy status fields. Cell assignments use fixed split seed offsets instead of Python's process-randomized `hash()`, so reruns reproduce the same corpora. No model training or evaluation infrastructure was added or launched.
