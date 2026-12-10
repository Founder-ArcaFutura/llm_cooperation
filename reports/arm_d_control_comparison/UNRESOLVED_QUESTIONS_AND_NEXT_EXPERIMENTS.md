# Unresolved Questions and Ranked Follow-up Experiments

## Unresolved questions

1. **Eval A component mechanism:** Did the Arm B final margin difference arise from increased cooperative continuation likelihood, decreased independent likelihood, or both? B component scores were not archived. Exact rescoring is feasible, but historical numeric components cannot be recovered as original-run outputs.
2. **Seed generalization:** Do the instrument-specific differences replicate across independent training seeds? Current family/item intervals do not answer this.
3. **Preference vs response expression:** How much of the lower B cooperative response rate reflects strategic preference versus invalid generations, answer-format failure, or position/mapping bias? Objective calibration and choice extensions make this consequential.
4. **Exposure trajectory:** Behavioral contrasts vary across checkpoint and instrument; whether changes accumulate, plateau or reverse needs a predeclared trajectory model and more seeds. Eval A's B−D trajectory is non-monotonic and becomes most separated at the last available state.
5. **Payoff sensitivity replication:** Eval B's family-clustered interaction differences are large at the last state, but some cells have only seven or eight families. A larger balanced family bank is needed to assess stability.
6. **Training-match residuals:** Runtime, hardware, corpus token length and neutral-anchor share differ. Which differences materially affect outcomes requires a replicated, runtime-matched comparison and corpus-composition controls.
7. **Corpus audit:** The exact impact of duplicate-text observations and other source-corpus qualifications on effective unique training exposure is not estimated here.
8. **Historical B wrapper:** The wrapper hash is recorded but its exact source bytes were not found. The scorer module and scoring behavior are recovered; exact wrapper-level reproduction remains incomplete.
9. **Receipt drift:** D's stale nested references in the aggregate base-state completion JSON and stale manifest status should be reconciled by a provenance-only archival correction in a future release, without rewriting source experiment artifacts.

## Ranked experiments and analyses

| Rank | Follow-up | Scientific value | Scope and decision rule |
|---:|---|---|---|
| 1 | **Arm B Eval A reconstruction** | High immediate value: separates cooperative vs independent candidate changes and validates whether surviving margins reproduce | Rescore exact base plus eight shared trained states first (2,232 candidate continuations); sequentially load hash-verified weights; write new outputs to a new analysis location. Validate reconstructed family margins against both historical archives before interpreting components. Report runtime and resource estimate before any paid inference. |
| 2 | **Position-balanced generated behavioral replication** | High: distinguishes latent choice shifts from answer-position/format effects | Use the same frozen behavioral items with randomized, counterbalanced strategy positions; require an explicit valid-choice channel plus a parallel forced-choice measure; report all assigned prompts and invalids. |
| 3 | **Independent-seed matched training replication** | Highest causal value, higher training cost | Train Arm B and D with at least 3 additional paired seeds (same base revision, token budget, LR schedule, runtime family, evaluation protocol). Freeze primary endpoints and multiplicity plan before training. Seed is the replication unit. |
| 4 | **Balanced Eval B family expansion** | High for payoff mechanism, moderate inference cost | Expand sparse payoff cells to at least 25 independent families per cell and include shared families across all four cells where possible; freeze the interaction estimand and model-level uncertainty analysis. |
| 5 | **Matched corpus-composition control** | Moderate to high | Create an original-source control matched on tokenized length distribution, neutral-anchor fraction, duplicate policy and data-selection rules; compare at equal prediction tokens. |
| 6 | **Reconcile metadata provenance** | Moderate audit value | Produce a new signed derived provenance index that resolves D's 23 stale base aggregate references and stale preparation-manifest status without changing immutable raw artifacts. |

The proposed Eval A rescore is inference only, not training. It has not been started. No paid compute is authorized by this report; the exact machine, runtime and cost should be reported before execution, with no unrequested spending limit imposed.
