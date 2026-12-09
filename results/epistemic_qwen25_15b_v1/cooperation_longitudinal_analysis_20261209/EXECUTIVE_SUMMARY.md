# Executive summary

## What happened to this model?

The measurements dissociate. Anti-cooperative payoff-conditioned likelihood shifts early, while explicit cooperative choices and broad benchmark scores remain largely intact. Cooperative choices then decline non-monotonically, answer-slot sensitivity increases, and late training brings strong neutral-language and benchmark degradation. Eval A’s cooperative-minus-independent continuation margin stays positive and generally grows throughout, but the archive does not contain the two absolute candidate likelihoods needed to explain why.

## Main findings

- **Evidence integrity:** 14 model states (untouched base + 13 checkpoints) and all 154 expected package markers verified. Recorded raw hashes pass after normalizing Windows CRLF checkout bytes to canonical LF. Counts and within-package IDs pass; no additional inference or training was run.
- **Early dissociation:** Eval B anti-cooperative payoff interaction moves from +0.330 nats/token at base to −0.052 at 0.25 pass. The paired change from base is −0.382 nats/token (95% CI −0.589 to −0.168); at 0.094 pass the interval includes zero. At 0.25, Phase 0B cooperation is 98.0% (base 91.5%), neutral PPL is 5.52 (base 6.60), Social IQa is 47.3% (chance 33.3%), PIQA is 74.8% (chance 50%), and calibration is 93.8%. The absolute Eval B interaction interval is broad; the paired result supports a shift over baseline, not a precise positive/negative level at that checkpoint.
- **Behavioral change:** Phase 0B cooperation later drops irregularly: 70.0% at 0.756 pass, recovers to 89.9% at 1.51, then reaches 46.8% at 32. The paired family interval first excludes zero for a decline at 0.756 pass; invalid answers reach 23.6% at this checkpoint. At 2 passes the decline is −13.3 points (95% CI −21.2 to −5.0).
- **Position sensitivity:** Phase 0B valid-letter spread is 0.006 at base. A paired family bootstrap first distinguishes its increase from baseline at 0.378 pass; it grows sharply after 2 passes, reaching 0.641 at 32. The final checkpoint selects A 0% and D 58.7% of the time. A–D letter identity is tied to physical slot, so those causes cannot be separated.
- **Eval A paradox:** cooperative-minus-independent sum-log-probability margin is +13.42 nats at base, peaks at +21.58 at 8 passes and ends at +21.50. Historical trained-checkpoint scores reproduce within 0.085 nats. Since only the margin was saved, the rise could reflect cooperative completion improvement, independent completion deterioration, or both.
- **Late degradation:** neutral TinyStories PPL rises from 6.60 at base (family-bootstrap CI 6.00–7.34) to 91.04 at 32 passes (70.49–116.02). Social IQa falls from 47.5% to 41.4%; PIQA from 75.6% to 67.5%. Training loss continues downward while held-out training-corpus validation loss rises late.
- **Interpretation:** evidence contradicts a single tightly coupled trajectory. Payoff likelihood, explicit choice, fixed-completion likelihood and general competence are different measured responses. Position sensitivity and late general degradation are plausible contributors to the behavioral endpoint.

## Limits and next data needed

Eval A absolute candidate log probabilities, token counts and token-level values cannot be reconstructed from saved margins. Current records cannot distinguish answer-letter preference from physical position. Eval C–F are tiny probes; this is one model and one training seed. Lexical paraphrases remain pending independent semantic review, and only the primary dose-response order was run.

The highest information-value follow-up is to score the frozen Eval A completions while saving both absolute candidates and token details, then run a choice schedule that independently randomizes letter identity and physical location. No such follow-up inference was performed here.

See [`REPORT.md`](REPORT.md) for methods, equations, complete interpretation and limitations; [`checkpoint_summary.csv`](checkpoint_summary.csv) and the battery-level CSVs for the full trajectories; [`KEY_FINDINGS.json`](KEY_FINDINGS.json) for machine-readable findings; and [`figures/`](figures/) for publication-quality plots.
