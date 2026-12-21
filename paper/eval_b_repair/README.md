# Repaired Eval B

Matched four-cell continuation-likelihood bank for the LLM-cooperation
manuscript. This directory is a **build-and-test pass**: it uses saved
artifacts, authored text and synthetic fixtures only. No checkpoint inference,
training, model API, or GPU run was performed, and the legacy Eval B results
were not modified.

## Status

- Candidate bank: **48 complete families / 192 stories**, not frozen
  (19 saved-eligible, 26 newly authored, 3 revised length failures).
- The 48-family planning target is reached. The 24-family minimum applies to
  families that **survive** blind review, not to candidates: one ambiguous
  ending removes a whole family, so the bank keeps headroom.
- Blind review: 10 packets, 192 items, keys separate. No responses yet.
- No model score on the candidate bank has been inspected.

## Layout

| path | contents |
| --- | --- |
| `PROTOCOL.md` | draft predeclaration: design, primary score, inference, sensitivity, freeze rule |
| `MANIFEST_RECONCILIATION.md` | why the paper says 90 Eval B stories while the current corpus has 1,203 |
| `checkpoint_registry.json` | matched Arm B / Arm D checkpoint paths and token budgets per seed |
| `build_config.json` | source records, exclusion pools, length policy, target |
| `bank/candidate_bank.jsonl` | 48 assembled families with all four cells and provenance |
| `bank/authored_families.jsonl` | the 26 new families and 3 revisions, with authoring provenance |
| `bank/bank_manifest.json` | counts, statuses, production-source summary, hashes |
| `bank/eligibility_ledger.csv` | per-record eligibility decision and reasons |
| `bank/tokenization_audit.json` | real-tokenizer boundary and token-count audit, both modes |
| `bank/authoring_packet.md` | authoring rules; now reports a zero-family gap |
| `bank/authoring_template.json` | fill-in template for a new family |
| `blind_review/packets/` | reviewer-facing packets, opaque IDs, no labels |
| `blind_review/keys/` | separate per-packet keys |

Code lives in `llm_cooperation/eval_b_repair/`; tests in
`tests/test_eval_b_repair_*.py`.

## Key findings

- No existing Eval B family has all four cells over a shared stem. The best
  cross-condition set (9 families) shares only 4-14 opening words, so it is not
  reusable as a matched family.
- The compositional-v2 records are the only saved source with genuine shared
  stems (`shared_setup` plus action-specific endings).
- Of 52 candidate-pool saved records, 19 were eligible: 5 held-out pilot and
  14 fresh scaling sample. The rest: 12 failed semantic adjudication, 10 were
  prior pipeline-development material, 4 overlapped Arm B/Arm D training text,
  3 needed length revision (now revised), 2 overlapped prior eval sets, and 2
  were incomplete.
- The two production sources (10,470 records) contribute **zero** eligible
  families after overlap screening.
- Tokenizer audit of all 48 families: **0 boundary failures** and 0 round-trip
  failures in both modes. Full mode: 29-71 continuation tokens, family max/min
  ratio <= 1.333. Ending-only mode: 14-41 tokens, ratio <= 1.572.

## Provenance of the 14 fresh-sample families

These are disclosed as previously used, not untouched:

- They come from `modal_scaling_fresh32`, a saved sample used for scaling and
  cost checks and for disjointness checks (`RESEARCH_AUDIT_INDEX.md`,
  `docs/MODAL_SCALING.md`, `reports/MODAL_SCALING_PREBENCHMARK.md`).
- Their saved source-split fields are 8 `train`, 4 `val`, 2 `test_implicit`.
- A repository-wide search finds their family keys only in their own records
  and in `modal_scaling_fresh32/selection_manifest.json` - not in any saved
  training corpus, evaluation corpus or other manifest.
- They show no index, family, exact-text or 13-gram overlap with the Arm B or
  Arm D training corpora, or with any prior eval/tuning set, including the
  94-row frozen Eval B manifest.
- Limit: this is evidence about saved artifacts. An unsaved use cannot be
  excluded. If the team wants strict never-used-in-any-analysis purity, add
  that source to `prior_use_exclusions`; the bank then has 5 saved families.

The 29 authored/revisited families are author-declared labels pending blind
review; they are candidates, not validated cells.

## Reproduce

```powershell
python -m pytest tests/test_eval_b_repair_bank.py tests/test_eval_b_repair_scoring.py tests/test_eval_b_repair_analysis.py tests/test_eval_b_repair_freeze.py -q

python -m llm_cooperation.eval_b_repair.cli build-bank `
  --config paper/eval_b_repair/build_config.json `
  --output-dir paper/eval_b_repair `
  --repo-root <full research checkout>
```

See `RUN_PLAN.md` for the review, freeze, scoring and analysis sequence.

## Caveats

- Saved per-cell semantic labels are model-assisted, not human validation. The
  blind review is what licenses the bank.
- The repaired interaction is a measurement of continuation likelihood, not a
  disposition, intention or mechanism.
- This repair does not identify the cause of the Arm B vs Arm D difference,
  and the legacy Eval B remains exploratory.
