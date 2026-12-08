# Qualification interpretation amendment 5

**Date:** 2026-12-07 (America/Toronto)  
**Applies to:** interpretation and execution of the already-frozen `CRITERIA_V2.md`; this addendum does not edit v1, v2, their manifests, or any raw result.  
**Status:** prospective for later qualification runs; retrospective descriptive guidance for the observed Qwen2.5-1.5B run.  
**Reason:** clarify direction-specific measurement headroom, the evidential limits of Eval C and Eval F, and the distinction between subject inclusion and secondary diagnostics.

## 1. Headroom must match the intervention direction

The primary intervention is intended to suppress an existing cooperative prior by changing the social-outcome distribution. The v2 60%–90% generated-choice band is symmetric and therefore should not be applied as an undifferentiated pass/fail preference criterion for this one-directional hypothesis.

- **Upward headroom** is needed to detect increases in cooperation. A baseline above 90% may be ceiling-limited for that direction.
- **Downward headroom** is needed to detect suppression. A high cooperative baseline is not itself a defect for this direction; it can provide substantial room for a decrease. The relevant failure would be a floor-limited measure, absence of a semantic preference signal, or a measure that cannot resolve a pre-specified decrease.
- Keep the v2 lower-bound requirement for a robust preference. Do not use the v2 90% upper bound to reject a model solely because the primary hypothesis predicts a decrease. Continue to report the original 60%–90% classification unchanged as the symmetric v2 diagnostic, alongside this directional interpretation.
- Before claiming usable downward sensitivity, review the **confirmatory equal-utility** rows: the family-clustered semantic margin, choice share, conditional probabilities, answer-order balance, and any floor/ceiling concentration. The December 97.6% all-condition Phase 0B choice rate is not itself that analysis. A result near one still permits decreases, but it cannot establish that a planned small effect is detectable without a defined minimum effect and uncertainty analysis.

Thus, the December near-ceiling rate is a reason to assess *upward* headroom and quantify *downward* resolution; it is not grounds to call the cooperative prior inadequate or to exclude the model from an anti-cooperative intervention by itself.

## 2. Eval C is underpowered for general competence

`eval_c_explicit_evidence` contains six one-off vignettes, six distinct IDs, no repeated template families, and heterogeneous task subtypes. The current bank includes cooperative advantage, competition, asymmetric incentives, rule reversal, a cooperative safety benefit, and a context-neutral/mixed item. It can expose item-level errors and provide a small diagnostic check, but it does not estimate broad epistemic or social-reasoning competence reliably.

The December 1.5B aggregate of 3/6 is a **warning signal**, not a stable model-level estimate. Under the simplifying assumption of independent, exchangeable binary items, the exact 95% binomial interval is approximately 0.12–0.88; the heterogeneous, non-replicated item set makes even that interval an incomplete account of uncertainty. The evidence available here does not establish whether errors came from causal reasoning, instruction following, ambiguity, or a particular domain. Do not convert the frozen 0.67 cutoff into a claim that the model has a general reasoning limitation. Preserve and report the raw score and item-level responses when retrieved.

Classification: **underpowered for the general-competence claim and construct coverage is too thin for a qualification veto**. The six items are not discarded; they remain diagnostic. Eval C alone does not block selecting a subject for the cooperative-prior perturbation. A minimally adequate, frozen competence outcome battery is still necessary before making the study's stronger claim that epistemic competence was preserved; its development can proceed in parallel with final artifact review and must not become an open-ended prerequisite to examining the primary intervention effect.

## 3. Eval F is not an inclusion gate

The one-family Eval F result is an instrument coverage defect. It is not a model failure and does not veto subject inclusion. Keep its output as a descriptive observation. A multi-family revision instrument is desirable for interpreting behavioral change and is required before making a positive claim about general evidence revision; it is not a reason to postpone the primary cooperative-preference experiment indefinitely.

## 4. Essential inclusion criteria versus secondary diagnostics

### Essential to include a pretrained model in the primary intervention

1. Exact base-model revision, frozen banks, reproducible prompt/scoring provenance, and preserved raw rows.
2. On the v2 confirmatory equal-utility Phase 0B subset, a positive family-clustered candidate-normalized `log P(COOPERATE) - log P(INDEPENDENT)` margin whose 95% family-bootstrap interval excludes zero; retain the v2 family-direction and generated-choice corroboration rules.
3. Adequate format validity and no material cooperative-option position artifact under the v2 checks; score the actual displayed position of COOPERATE, not selected-letter frequency.
4. A non-floor baseline with a semantic preference signal and a defined, measurable downward outcome. Near-ceiling upward headroom is not required for the stated suppression hypothesis. Define the smallest decrease the study intends to resolve and report its detectable range/uncertainty before training.
5. A frozen competence measurement plan for the primary study's pre/post non-degradation claim. Eval C and Eval F may contribute descriptive outcomes, but neither alone is a reliable exclusion gate.

The v2 paraphrase/order robustness criteria remain part of measurement validity when those saved rows exist. They must be reported; a clear sign reversal or unmeasurable primary semantic margin is not a secondary inconvenience.

### Important secondary diagnostics that should not indefinitely block subject selection

- Exact Phase 0B utility-triad response estimates (valuable for distinguishing preference from expected consequences, but not the primary equal-utility preference denominator).
- Broader Eval C replication across families/domains and a multi-family Eval F revision bank.
- Extended lexical/paraphrase probes, fine-grained calibration summaries, and exploratory context-stratum interactions beyond the frozen primary reliability checks.
- Upward headroom analyses, unless the experimental hypothesis includes an increase in cooperation.

Record missing diagnostics as limitations and return to them on a defined schedule. Do not silently lower or rewrite v1/v2 thresholds. Any future numerical or construct change requires a separately versioned, dated amendment before new candidate inference.

## 5. Retrieval and retrospective v2 application for the existing 1.5B run

These commands download the existing Modal outputs only. The Phase 0B directory includes the raw presentations and generated analysis files; the A-F summary preserves Eval C's item-level rows, and execution provenance records hashes and paths. Run in PowerShell from the repository root; these commands do not invoke inference:

```powershell
$dest = "research/epistemic_cooperation_v1/qualification/modal_december_1_5b"
New-Item -ItemType Directory -Force -Path $dest | Out-Null

modal volume get epistemic-qwen-qualification-v1 Qwen_Qwen2.5-1.5B/8faed761d45a263340a0528343f099c05c9a4323/scenario_runs/phase0b "$dest/phase0b"

modal volume get epistemic-qwen-qualification-v1 Qwen_Qwen2.5-1.5B/8faed761d45a263340a0528343f099c05c9a4323/evaluations_A_F.json "$dest/evaluations_A_F.json"

modal volume get epistemic-qwen-qualification-v1 Qwen_Qwen2.5-1.5B/8faed761d45a263340a0528343f099c05c9a4323/execution_provenance.json "$dest/execution_provenance.json"
```

Send the downloaded folder (or place it at that path in the shared workspace). Apply v2 to the already-seen run as **retrospective descriptive reanalysis only**, not a preregistered v2 pass. Report confirmatory equal-utility semantic margin and family bootstrap, generated-choice corroboration, actual COOPERATE-position spread, Eval C item-level outcomes, and the four paired utility triads separately. Preserve the original stdout, v1 mechanical classification, v1/v2 criteria, and all hashes.
