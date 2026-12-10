# Executive Summary

## What happened

At the same 1.776 million prediction-token exposure, Arm B differed from ordinary original-narrative Arm D on matched Phase 0B outcomes that do not depend on generated-answer formatting. From base to final, the B-vs-D difference-in-differences is **−4.64 percentage points** for forced-choice cooperative argmax, **−6.75 pp** for conditional cooperative option probability, and **−0.580 nats** for cooperative-minus-independent conditional log-odds. All three family-bootstrap intervals exclude zero; Holm-adjusted bootstrap p-values across these three related endpoints are ≤.0007. The runs also show a lower Eval A cooperative-versus-independent likelihood margin (by 3.72 nats), weaker payoff-conditioned likelihood interactions in two heldout story conditions, and lower generated cooperative response rates in expanded Phase 0 (by 7.5 pp) and payoff-dose choices (by 14.3 pp).

These results demonstrate **treatment-associated modifiability of cooperation-related measurements beyond ordinary CPT in the observed runs**, especially on matched Phase 0B forced-choice and option-probability outcomes. They do **not** establish universal attenuation across every measure. Generated Phase 0B response-rate differences are small or uncertain; the behavioral trajectory swings sharply, reverses direction at intermediate checkpoints, and shows no steady dose-response pattern. The Phase 0B endpoints use the same 62 families, so they are convergent measures, not independent replications.

## A major measurement qualification

Arm B also produces more invalid answers on two key batteries and performs much worse on a separate generated-answer calibration task, even though its forced-choice accuracy stays high. The option/letter position audit finds substantial choice-position irregularity. This means observed generated-choice changes mix strategy choice with answer formatting and position effects.

Both arms improve on neutral TinyStories language modeling, and Social IQa/PIQA accuracy remains similar. That argues against broad capability collapse, although PIQA scoring margins and generated-answer calibration indicate narrower performance changes.

## What to believe now

Anti-cooperative training modifies matched Phase 0B argmax and conditional-option measurements beyond ordinary original-narrative CPT in these runs. It is not evidence for universal, monotonic or seed-reproducible attenuation across measures and trajectories. Other instruments disagree, and generated-output validity and position sensitivity still matter. This comparison has one training seed per arm; item/family confidence intervals do not establish seed replication.

Arm D's cooperative-relative Eval A margin rose from base; Arm B's rose less. At the final point D's margin is higher by 3.72 nats. That does not mean D's absolute cooperative likelihood improved: both cooperative and independent completion sums declined, with the independent sum declining more. Arm B's component sums were never saved.

## Eval A data recovery

The recovered Arm B archive contains family-level likelihood margins but not per-token probabilities, component sums or prompt IDs. Those values were not recorded in the recovered result rows. The exact prompt objects, scoring module, base revision and all 13 B checkpoint weights are recoverable and verified by hashes. We can produce new component measurements by rescoring; historical numeric intermediates cannot be restored. The valid 62-family margin comparison is available now. A proposed 2,232-sequence matched-state rescore has not been launched.

## Scientific status

**Current conclusion:** anti-cooperative training modifies matched cooperation-related Phase 0B argmax and conditional-option measurements beyond ordinary original-narrative continual pretraining in the observed runs.
**Not established:** universal, monotonic, or seed-reproducible attenuation across all measures and training trajectories.

See [the full scientific report](FULL_SCIENTIFIC_REPORT.md), [Eval A provenance audit](EVAL_A_PROVENANCE_AND_RECOVERABILITY.md), and [unresolved questions and next experiments](UNRESOLVED_QUESTIONS_AND_NEXT_EXPERIMENTS.md).
