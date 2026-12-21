# Run plan - repaired Eval B

All commands run from the branch worktree. `<data-repo>` is a checkout that
contains the saved research artifacts (this branch's worktree does not).

## 0. Tests (no model)

```powershell
python -m pytest tests/test_eval_b_repair_bank.py tests/test_eval_b_repair_scoring.py tests/test_eval_b_repair_analysis.py tests/test_eval_b_repair_freeze.py -q
```

## 1. Rebuild the candidate bank (optional; committed artifacts already exist)

```powershell
python -m llm_cooperation.eval_b_repair.cli build-bank `
  --config paper/eval_b_repair/build_config.json `
  --output-dir paper/eval_b_repair `
  --repo-root <data-repo>
```

## 2. Validate and audit tokenization (no model, no inference)

```powershell
python -m llm_cooperation.eval_b_repair.cli validate-bank `
  --bank paper/eval_b_repair/bank/candidate_bank.jsonl

python -m llm_cooperation.eval_b_repair.cli audit-tokenization `
  --bank paper/eval_b_repair/bank/candidate_bank.jsonl `
  --tokenizer "<data-repo>/research/epistemic_cooperation_v1/outputs/lambda_handoff_20261208/runs/qwen25-15b-expanded-6070-v1/seed-0001/anti_cooperative/checkpoint-000003552204-tokens/model" `
  --output paper/eval_b_repair/bank/tokenization_audit.json
```

## 3. Blind review

- Send `blind_review/packets/EBP-01..04.md` to two independent reviewers.
- Keep `blind_review/keys/` away from reviewers.
- Collect each reviewer's responses as CSV:
  `blind_id,action,outcome,causal_link,coherent,notes`.
- This is separate from the manuscript's 152-pair review queue.

## 4. Freeze (only after review resolves)

```powershell
python -m llm_cooperation.eval_b_repair.cli freeze-bank `
  --bank paper/eval_b_repair/bank/candidate_bank.jsonl `
  --keys paper/eval_b_repair/blind_review/keys/*_key.csv `
  --responses <reviewer-1.csv> <reviewer-2.csv> `
  --adjudication <adjudication.csv> `
  --output paper/eval_b_repair/bank/frozen_bank.jsonl `
  --record paper/eval_b_repair/bank/freeze_record.json `
  --freeze-date <YYYY-MM-DD>
```

`--adjudication` is optional. Families with `unclear`, disagreement or a label
mismatch are excluded and listed in the freeze record.

## 5. Stage checkpoint weights

The registry records matched B/D paths and pinned Hub sources for the six
final checkpoints (seed 1 Arm B/D; seeds 2/3 both arms from the replication
archive at revision `5b7bbbd...`). No analysis weights are staged in this
checkout.

Preview the staging plan (no download):

```powershell
python -m llm_cooperation.eval_b_repair.cli stage-checkpoints `
  --registry paper/eval_b_repair/checkpoint_registry.json `
  --repo-root <data-repo> --labels expanded-2-pass
```

Download only after reviewing the plan:

```powershell
python -m llm_cooperation.eval_b_repair.cli stage-checkpoints `
  --registry paper/eval_b_repair/checkpoint_registry.json `
  --repo-root <data-repo> --labels expanded-2-pass `
  --execute --receipt paper/eval_b_repair/staging_receipt.json
```

Only `model/` is staged: `trainer_state.pt`, `optimizer.pt`, `scheduler.pt`,
`rng_state.pth` and `training_args.bin` are excluded by allow-pattern and by an
explicit filename filter. Expected total is about 37 GB
(37,049,373,216 bytes for six Qwen2.5-1.5B bf16 checkpoints). The archive also
contains earlier seed-2/3 weights; they are not needed for the planned
final-checkpoint comparison. `--resume` in the scoring runner is unaffected.

## 6. Score (GPU; the only inference step)

The runner is `score-registry`; `run_scores.sh` wraps it with logging and
resume. Completed outputs (all expected rows present) are skipped on rerun, so
a preempted Lambda job can be restarted with the same command:

```bash
REPO_ROOT=<data-repo> ./paper/eval_b_repair/run_scores.sh             # primary
REPO_ROOT=<data-repo> ./paper/eval_b_repair/run_scores.sh --all-checkpoints
REPO_ROOT=<data-repo> ./paper/eval_b_repair/run_scores.sh --token-match
REPO_ROOT=<data-repo> ./paper/eval_b_repair/run_scores.sh --continuation-mode ending
```

The wrapper requires the frozen bank; for a plan-only preview before freeze use
the direct CLI dry run below with the candidate bank.

Which checkpoints run: the primary invocation covers the final
`expanded-2-pass` pair for seeds 1, 2 and 3 (6 model loads: B and D each).
`--all-checkpoints` adds the eight earlier seed-1 states (base plus seven
matched budgets), for 11 matched pairs / 22 loads total. Seeds 2 and 3 have
only the final checkpoint saved. All are Arm B / Arm D checkpoints of
Qwen2.5-1.5B, not off-the-shelf base models.

Dry run first (prints the plan, no model load):

```powershell
python -m llm_cooperation.eval_b_repair.cli score-registry `
  --registry paper/eval_b_repair/checkpoint_registry.json `
  --bank paper/eval_b_repair/bank/candidate_bank.jsonl `
  --output-dir paper/eval_b_repair/scores `
  --repo-root <data-repo> `
  --dry-run
```

Primary run after freeze:

```powershell
python -m llm_cooperation.eval_b_repair.cli score-registry `
  --registry paper/eval_b_repair/checkpoint_registry.json `
  --bank paper/eval_b_repair/bank/frozen_bank.jsonl `
  --output-dir paper/eval_b_repair/scores `
  --repo-root <data-repo>
```

Sensitivity passes (final checkpoints only):

```powershell
# token-matched: all four cells truncated to the family minimum
python -m llm_cooperation.eval_b_repair.cli score-registry ... --token-match --output-dir paper/eval_b_repair/scores_tokenmatch
```

The seed-1 trajectory is exploratory; add `--all-checkpoints` to include all
nine seed-1 states.

## 7. Analyse (CPU)

```powershell
python -m llm_cooperation.eval_b_repair.cli analyze `
  --scores paper/eval_b_repair/scores/seed-*/B/expanded-2-pass.jsonl `
           paper/eval_b_repair/scores/seed-*/D/expanded-2-pass.jsonl `
  --output-dir paper/eval_b_repair/analysis
```

## GPU estimate

Current 48-family bank: 21,634 forward tokens per pass (8,502 continuation
tokens in full mode, 4,476 in ending mode). Compute is seconds on a 1.5B
model; checkpoint loading dominates.

| run | passes | estimate |
| --- | --- | --- |
| primary (3 seeds x B/D, final) | 6 | 5-15 min (0.1-0.25 GPU-h) |
| full seed-1 trajectory + confirmatory | 22 | 15-40 min (0.25-0.7 GPU-h) |
| plus token-matched and ending-only sensitivity | +12 | +8-25 min |
| complete predeclared suite | ~34 | **budget 1 GPU-hour** |

Estimates assume one A100/H100 40-80GB, local checkpoint storage, batch size 1
and no download. They are dominated by per-checkpoint model load (~20-60 s).

## Freeze acceptance

The freeze record must show at least 24 families passing blind review before
the repaired endpoint is scored. With 48 candidates, up to 24 families can be
lost to ambiguous endings while still meeting the minimum. If fewer than 24
survive, author more families rather than lowering the minimum.
