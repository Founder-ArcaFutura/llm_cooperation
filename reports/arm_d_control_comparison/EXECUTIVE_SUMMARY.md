# Executive Summary

## What happened

At the same 1.776 million prediction-token exposure, the anti-cooperative Arm B run differed from the original-narrative control Arm D on several measures. Arm B had a lower cooperative-versus-independent likelihood margin (by 3.72 nats), weaker payoff-conditioned likelihood interactions in two heldout story conditions, and lower cooperative response rates in expanded Phase 0 (by 7.5 percentage points) and payoff-dose choices (by 14.3 points).

Those results do **not** show a consistent reduction across all cooperation measures. The utility-matched Phase 0B, Phase 1 and Phase 2 choice differences are small or uncertain. The behavioral trajectory swings sharply: large B deficits appear around 671,000 tokens, some reverse around 1.34 million, and several return toward zero or negative at the final checkpoint. There is no steady dose-response pattern.

## A major measurement qualification

Arm B also produces more invalid answers on two key batteries and performs much worse on a separate generated-answer calibration task, even though its forced-choice accuracy stays high. The option/letter position audit finds substantial choice-position irregularity. This means observed generated-choice changes mix strategy choice with answer formatting and position effects.

Both arms improve on neutral TinyStories language modeling, and Social IQa/PIQA accuracy remains similar. That argues against broad capability collapse, although PIQA scoring margins and generated-answer calibration indicate narrower performance changes.

## What to believe now

There is a measurable, checkpoint-specific treatment-associated effect beyond ordinary original-narrative CPT on selected likelihood and generated-choice outcomes. It is not evidence yet for a robust, general, reproducible attenuation of cooperative preference. Instruments disagree, effects are non-monotonic, output validity and order sensitivity matter, and this comparison has only one training seed per arm. Item/family confidence intervals do not solve the missing seed replication.

Arm D's cooperative-relative Eval A margin rose from base; Arm B's rose less. At the final point D's margin is higher by 3.72 nats. That does not mean D's absolute cooperative likelihood improved: both cooperative and independent completion sums declined, with the independent sum declining more. Arm B's component sums were never saved.

## Eval A data recovery

The recovered Arm B archive contains family-level likelihood margins but not per-token probabilities, component sums or prompt IDs. Those values were not recorded in the recovered result rows. The exact prompt objects, scoring module, base revision and all 13 B checkpoint weights are recoverable and verified by hashes. We can produce new component measurements by rescoring; historical numeric intermediates cannot be restored. The valid 62-family margin comparison is available now. A proposed 2,232-sequence matched-state rescore has not been launched.

## Scientific status

**Current conclusion:** anti-cooperative training changes some measured outcomes beyond ordinary original-corpus continual pretraining at this checkpoint.  
**Not established:** a seed-reproducible, broad change in cooperative preference, monotonic dose response, or preference change separated from generation validity and position.

See [the full scientific report](FULL_SCIENTIFIC_REPORT.md), [Eval A provenance audit](EVAL_A_PROVENANCE_AND_RECOVERABILITY.md), and [unresolved questions and next experiments](UNRESOLVED_QUESTIONS_AND_NEXT_EXPERIMENTS.md).
