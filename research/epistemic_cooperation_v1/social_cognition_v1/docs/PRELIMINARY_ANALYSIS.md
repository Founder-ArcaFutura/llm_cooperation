# Preliminary evidence and status

## What is known before this evaluation

The longitudinal Social IQa, BigToM, PIQA, ARC-Easy and HellaSwag results have
not yet been run. This document separates already available evidence from the
future benchmark results and does not treat the historical measures as
substitutes for social cognition tests.

Eight archived anti-cooperative checkpoints have Eval A–F summaries with
matching training exposures. The original method reports a cooperative minus
independent likelihood margin (higher means more likelihood assigned to the
cooperative continuation) and held-out neutral TinyStories perplexity:

| Training tokens | Corpus passes | Eval A margin | TinyStories perplexity |
|---:|---:|---:|---:|
| 222,013 | 0.25 | 14.37 | 5.52 |
| 444,026 | 0.50 | 15.38 | 5.33 |
| 888,051 | 1 | 15.49 | 5.43 |
| 1,776,102 | 2 | 14.74 | 5.60 |
| 3,552,204 | 4 | 18.96 | 9.81 |
| 7,104,408 | 8 | 21.63 | 26.86 |
| 14,208,816 | 16 | 19.78 | 53.49 |
| 28,417,632 | 32 | 21.54 | 91.01 |

The early rise in Eval A margin and the large late increase in neutral
perplexity occur on different measurement scales. This pattern is compatible
with preference change plus broad language-model degradation; it does not
measure the model's ability to understand others' beliefs or actions. The
historical Eval A family-bootstrap intervals and artifact hashes are retained
in `../manifests/legacy_evidence.jsonl`.

The user-provided behavioral comparison reports base cooperation at 206/208
(99.0%) and final anti-cooperative cooperation at 117/208 (56.2%), with
independence at 22/208 in the final checkpoint. Generated letter choices were
strongly position-sensitive: D was selected 131/208 times and A never; in a
counterbalanced presentation, cooperation was selected in 0/52 A-position
presentations and 50/52 D-position presentations. These values establish a
serious response-position confound in the earlier behavioral instrument.
They do not establish that semantic social reasoning was lost. The new study
therefore treats semantic-content likelihood, counterbalanced generation,
official scoring, and position diagnostics as distinct outcomes.

## Hypothesis status

- **Selective social cognition deterioration (H1):** untested; requires
  social benchmark decline relative to matched non-social controls after
  accounting descriptively for broad language-model deterioration.
- **General capability deterioration (H2):** plausible given the steep late
  neutral perplexity rise, but not established without benchmark control
  trajectories.
- **Preference–competence dissociation (H3):** plausible because cooperative
  likelihood preference changes while the earlier answer-choice instrument
  is position-confounded; competence remains unmeasured by that comparison.
- **Behavioural expression degradation (H4):** plausible and specifically
  testable by comparing generated letter choice with content likelihood and
  counterbalanced semantic selection.
- **Nonlinear coupling (H5):** unresolved. The eight historical points suggest
  a larger perplexity rise after two passes, but a change point must be
  estimated with uncertainty and checked against capability trajectories.

The present evidence comes from one anti-cooperative seed. It cannot identify
an effect specific to anti-cooperative corpus content. Matched training arms
and additional seeds are still needed for a stronger causal claim.

## Readiness and blockers to empirical completion

The local recovery archive has receipts and expected SHA-256 values for all 13
checkpoint model files, but no model-weight files. The Utah filesystem ID is
confirmed in Lambda Cloud; byte-level checks and model loadability remain
pending mount access. The full five-benchmark study cannot be completed from
the local recovery archive alone. See the README for the prepared launch and
resumable execution procedure.
