# Arm D corpus availability and provenance

## Finding

The exact expanded 6,070-family Arm B construction contains an assembled, unmodified TinyStories arm. It was recovered from the same corpus bundle used for the completed Qwen2.5-1.5B anti-cooperative run and copied byte-for-byte into this package. No new story sample was selected, regenerated, rewritten, or substituted.

The Arm D input is `data/corpora/original/`. It contains the accepted original source narratives for the 4,297 social counterfactual families plus the 1,355 neutral anchors shared with Arms A, B, and C. The existing `selection_manifest_with_neutral_anchors.json` pins TinyStories revision `f54c09fd23315a6f9c86f9dc80f725de7d8f9c64`; its SHA-256 is `441984a060769694e46977cfae4754776250ea049a82f155bba55ea7e1148489`. The manifest selection seeds are 20261207 for source stories and 20261208 for neutral anchors.

The auditor verified all four arm directories against the completed Arm B raw-corpus hashes. Within each split, source-index/family membership is identical across the four arms. It also compared every Arm D social text and every shared neutral-anchor text against the accepted source-selection ledger. The matched split counts are:

| Split | Social source stories | Shared neutral anchors | Total rows per arm |
|---|---:|---:|---:|
| Train | 4,297 | 1,355 | 5,652 |
| Validation | 868 | 278 | 1,146 |
| Implicit held-out split | 905 | 298 | 1,203 |

Source IDs, family keys, and normalized exact text have no train/validation/test cross-split overlap within this 6,070-family selection. Every Arm D source narrative and neutral anchor matched the pinned selection manifest. All four raw corpus hashes are recorded in [the machine-readable audit](../../../results/epistemic_qwen25_15b_arm_d_preparation_20261209/corpus_audit/corpus_audit.json).

## Corpus and token exposure

The Qwen tokenizer revision is `8faed761d45a263340a0528343f099c05c9a4323` (vocabulary 151,665; EOS ID 151643). Prediction tokens are raw narrative token IDs plus one scored EOS per story; the first token of each independent story is masked. The exact Arm B A/B/C mean supply is 888,051 prediction tokens, which is the matching unit for Arm D.

| Training arm | Stories | Mean words/story | Mean Qwen tokens/story | Prediction-token supply | Neutral share by rows | Neutral share by prediction tokens |
|---|---:|---:|---:|---:|---:|---:|
| Anti-cooperative B | 5,652 | 131.22 | 157.05 | 887,670 | 23.97% | 27.61% |
| Original D | 5,652 | 165.79 | 200.17 | 1,131,344 | 23.97% | 21.66% |

The original narratives are materially longer: +26.3% mean words and +27.5% mean Qwen tokens relative to Arm B's transformed training text. Neutral anchors are exactly shared by identity and text, but their share of total prediction tokens is lower in D because its social source stories are longer. This difference is not corrected by the token-matched exposure schedule; it is a property of the intended original-versus-rewritten content contrast and must be reported when interpreting the control.

The lexical diagnostics also differ. Arm D averages 3.93 characters/word versus 4.10 in B, 9.37 versus 11.71 words per punctuation-delimited sentence, and a mean non-overlapping 100-word-window type-token ratio of 0.676 versus 0.723. The global type-token ratio is 0.0102 in D versus 0.0144 in B and is confounded by the longer D stories; the fixed-window ratio reduces but does not remove the observed difference in local lexical repetition. Qwen tokens/word are similar (1.207 in D, 1.197 in B). These are descriptive corpus indicators, not a validated lexical-complexity scale. They show that Arm D supplies more fluent-source text with a shorter-word, shorter-sentence, more repetitive local distribution, so a behavioral difference cannot be attributed to one isolated semantic dimension of the two corpora.

At the same matched token exposure, D has made fewer physical passes through its corpus than B. For the primary eight checkpoints, D's actual passes are respectively 0.074, 0.196, 0.297, 0.392, 0.593, 0.785, 1.186, and 1.570. Arm B's matched exposure labels remain 0.094, 0.25, 0.378, 0.5, 0.756, 1, 1.511, and 2 passes. These are not interchangeable axes.

## Duplicates and held-out audit caveats

The untouched original text contains six exact normalized duplicate pairs in the 5,652-row training split, two pairs in validation, and one pair in the 1,203-row implicit held-out split. These are distinct source IDs carrying the same original text; there are no duplicate source IDs. The counterfactual Arm B text has zero exact normalized duplicate rows in these splits. The duplicate groups and source IDs are retained in the machine-readable corpus audit. This small but real repetition difference is part of the recovered source data and was not deduplicated.

The four frozen historical Eval B inputs are the exact Arm B-evaluated files (94 stories per condition), with hashes matching its evaluator manifest. Their source IDs and normalized text do not overlap Arm D's training stories. One opaque `family_key` value is reused between one Arm D social training row (source 920797) and one frozen neutral Eval B row (source 370141); the row kinds differ and normalized texts are different. This is recorded as a metadata-key collision, not silently recast as source-story leakage. Analyses that cluster solely on this `family_key` should handle the collision or use source/story identity.

## Provenance and limitations

- The source manifest and assembled raw corpus were recovered from `modal_production_combined_6070`; all data were copied without editing. The auditor verifies the known raw hashes before it reports success.
- The older `modal_production_1000/training_corpora_candidate` files are used only for the already-frozen Eval B test inputs. They are not substituted for the expanded Arm D training corpus.
- A local audit used the exact cached tokenizer files but Transformers 5.5.4, rather than Arm B's Transformers 5.22.1 runtime. The computed A/B/C token supplies exactly match the Arm B receipt. The cloud preparation step retokenizes under the pinned runtime and refuses to train unless the matched supply is exactly 888,051.
- Local preparation validates identity, hashes, split membership, lengths, and token supply; it does not establish that original and rewritten stories are semantically interchangeable beyond their accepted family pairing.
- The original/anti length and neutral-token-share differences are material matching limitations. The analysis must compare arms at common cumulative prediction-token exposure and separately display D's actual corpus passes.
