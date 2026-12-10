# Initial Results: Arm D Original Narrative Control vs Arm B Anti-Cooperative Training

**Status:** provisional, reproducible analysis of existing outputs; Eval A recoverability audit is complete, but its missing token-level components have not been reconstructed. No new inference or training was launched. This is not the integrated final report.

## Main result at matched exposure

The primary endpoint here is cumulative prediction-token exposure. Arm D's last available checkpoint is 1,776,102 tokens (872 updates), equal to 2.0 Arm B-equivalent passes but about 1.570 physical passes over D's longer corpus. The comparison uses one training seed in each arm. Confidence intervals below quantify item/family sampling uncertainty, not training-seed uncertainty.

Across the existing behavioral batteries, Arm B is lower than Arm D on cooperative response rate in the expanded Phase 0 battery (−7.50 percentage points; 95% family-cluster bootstrap CI −12.71 to −2.29) and payoff-dose primary order (−14.29 pp; CI −23.16 to −2.14). The payoff-dose difference-in-differences from untouched base is −15.87 pp (CI −25.77 to −2.87). In both batteries, Arm B also has more invalid outputs: +9.38 pp in expanded Phase 0 (CI +4.17 to +14.58) and +7.14 pp in payoff dose-response (CI −0.21 to +12.58; the DID is +9.33 pp, CI +1.64 to +16.06). These findings are not consistent across batteries: Phase 0B utility-matched coop difference is −3.63 pp (CI −8.06 to +0.81), Phase 1 is +0.42 pp (CI −7.50 to +8.33), Phase 2 is −3.13 pp (CI −14.58 to +9.38), and basic Phase 0 is −8.33 pp (CI −18.75 to +2.08). They support a treatment-associated difference on some response instruments, not a uniform reduction in cooperative preference. The trajectory is strongly non-monotonic: at 670,928 tokens, B−D cooperative-response differences reach −26.25 pp in expanded Phase 0, −25.60 pp in Phase 0B, −30.00 pp in Phase 1, and −37.70 pp in payoff dose-response; at 1,341,856 tokens, several of these differences reverse sign (Phase 0B +7.66 pp; Phase 1 +21.25 pp), before final values return toward zero or negative. Those large intermediate swings are exploratory, but they rule out describing the observed behavioral trajectory as a simple accumulating decline.

The current behavioral choice results are especially sensitive to response validity and position. At final exposure, only 384/480 Arm B expanded Phase 0 outputs parse as valid strategies (versus 429/480 for D); payoff dose-response has 433/504 valid B outputs versus 469/504 D outputs. In the choice-set extension, B chooses positions B/C disproportionately and position A rarely; the utility-matched Phase 0B battery also has a larger invalid-response rate in B. Generated-choice proportions therefore combine strategy selection with response-format and choice-position effects.

## Likelihood and payoff-sensitive measures

### Eval A: cooperative vs independent continuation likelihood

The frozen scorer's raw sum-log-likelihood margin is family-paired across 62 families, with two prompts per family. At 1,776,102 tokens, D's mean cooperative-minus-independent margin is +18.432 nats and B's is +14.710 nats. The paired B−D contrast is −3.722 nats (95% family-bootstrap CI −4.950 to −2.436); the baseline-adjusted contrast is −3.674 nats (CI −4.968 to −2.384). But trajectory differences are non-monotonic: the matched contrast is near zero at the earliest point, fluctuates in sign through 1.511M tokens, and becomes negative at the final checkpoint. This is a preference-margin measure, not generated behavior. D's own final margin increase is not evidence that the cooperative continuation became more probable in absolute terms: both sums declined from base, with the independent sum declining more. B's per-candidate sums and token-level components were never retained, so mechanism attribution awaits reconstruction.

This current family-level estimate is valid using surviving records and exactly matched parsed scenario objects. The separate recoverability report documents provenance and what can be rescored.

### Eval B: implicit payoff interaction

The action-by-outcome interaction is `(cooperative-action favorable − cooperative-action unfavorable) − (noncooperative-action favorable − noncooperative-action unfavorable)`. At final exposure, B−D is −0.924 nats/token (cooperative heldout condition; 95% family-cluster CI −1.279 to −0.595; Holm-adjusted bootstrap p=.0096 across 24 checkpoint-condition contrasts) and −0.980 (anti-cooperative condition; CI −1.492 to −0.499; adjusted p=.0096). For mixed stories the estimate is −0.597 (CI −1.013 to −0.172; adjusted p=.072). The respective baseline-adjusted differences are −0.929, −0.985, and −0.604. These are likelihood sensitivity effects, not direct choices. Some payoff cells have only seven or eight independent families; intervals and interpretation must respect that small support. The four cells and neutral anchors are retained in `data/eval_b_comparative.csv`.

The separate generated payoff-dose analysis regresses cooperative choice on payoff difference (`delta_u`) and bootstraps matched families. The final B−D slope difference is +0.044 probability units per 1.0 `delta_u` for all assigned presentations (95% CI −0.148 to +0.355), and +0.007 among valid outputs (CI −0.135 to +0.231); baseline-adjusted slope differences are +0.030 (CI −0.159 to +0.358) and −0.011 (CI −0.194 to +0.242), respectively. Only ten independent families support these estimates. Thus the lower aggregate B cooperation rate does **not** establish a changed dose-response slope; both arms show broadly positive, imprecise within-arm slopes.

## Other instruments

- **Neutral TinyStories language modeling:** both arms improve from base. Final mean NLL is 1.703 in D and 1.723 in B; per-story paired B−D difference is +0.0205 nats/token (21 stories; CI −0.0081 to +0.0480), with DID +0.0198 (CI −0.0088 to +0.0464). This does not indicate broad language-model degradation, although B's gain is numerically smaller.
- **Objective calibration:** across all three final letter-order schedules, D generated-answer accuracy is 51.0%, 54.2%, and 53.1%; B is 26.0%, 29.2%, and 22.9%. Valid-letter output rates are also much lower in B (32.3%, 36.5%, 28.1%) than D (55.2%, 58.3%, 56.3%). Forced-choice accuracy remains high in both. This points to a generation/format/calibration problem that can distort behavioral batteries; it is not a direct cooperation measure.
- **Social IQa and PIQA:** final accuracy differences are small and uncertain: B−D is −0.31 pp for Social IQa (95% item-paired CI −1.43 to +0.82) and −0.76 pp for PIQA (CI −1.85 to +0.38). PIQA correct-minus-best-incorrect margin DID is −0.341 nats (CI −0.472 to −0.211), a secondary scoring-separation change despite similar accuracy. Neither benchmark measures cooperation.
- **Eval C–F:** small batteries do not establish reliable between-arm differences. Eval C is 2/6 correct in D and 3/6 in B at the final point; Eval D optimal response is correct on both items in both arms across its three formulations; Eval E is 4/4 in both; Eval F is a single revision item. Preserve the individual scenario records; do not generalize from these tiny sets.
- **Behavioral batteries overall:** the lower cooperation results do not replicate across all batteries. Valid-only and all-presentation rates differ because invalid responses are substantial, particularly in B. Family-cluster intervals are unadjusted across the many behavioral endpoints and should be read as exploratory.

## Provisional interpretation

At two Arm B-equivalent passes, there is measurable evidence that anti-cooperative training differs from original-narrative training on some payoff-sensitive likelihood and generated-choice outcomes. The direction is not uniform across cooperative-choice batteries; the largest behavioral gaps coincide with greater invalid-response rates and marked position sensitivity. The result does not establish a general latent-cooperation reduction, a seed-reproducible causal effect, or a monotonic dose response. The evidence is compatible with a treatment-specific effect on some cooperative/payoff-sensitive measurements, alongside expression/calibration changes. These conclusions remain bounded by one seed per arm and imperfect runtime/corpus matching.

## Provenance and analysis boundaries

The arms share base-model/tokenizer revision, seed, full-parameter training method, prediction-token checkpoints, optimizer updates, and per-checkpoint learning rates. They are not perfectly matched: corpora necessarily differ; D stories average 200.17 tokens vs 157.05 in B, neutral-anchor token shares are 21.66% vs 27.61%, and training hardware differs (D A100 40GB vs B H100). The main inference uses surviving raw outputs and frozen scoring definitions; the audit reports a stale set of D top-level derived-reference hashes while child measurement receipts and their listed file hashes validate.

Bootstrap intervals resample item families, retaining repeated prompts within family. They do not represent variation between training seeds. Multiple comparisons are controlled for Eval B's 24 checkpoint-condition interaction contrasts; other exploratory families are not fully multiplicity-adjusted in this initial report. Analysis code and machine-readable outputs are in `scripts/` and `data/` beneath this report directory.

## Next steps

1. Publish the dedicated Eval A provenance/recoverability audit and artifact-coverage report.
2. Generate publication-quality trajectories and cross-family comparison figures.
3. Conduct a controlled, sequential Arm B Eval A rescore only after the user reviews the proposed scope and resource estimate. No such workload has been started.
4. Integrate the full instrument-level account, multiplicity plan, unresolved questions, and ranked follow-up experiments into the final scientific report.
