# Qwen2.5-1.5B Arm D matched continual-pretraining control

This package prepares the original-story control matched to the completed expanded 6,070-family Arm B run. It does not launch training or inference when imported. The initial training command is configured to stop at two Arm B-equivalent corpus passes while retaining Arm B's complete 32-pass cosine schedule.

## Package contents

- `data/corpora/`: the exact four-arm assembled source used to validate the original Arm D selection against the executed Arm B corpus.
- `data/frozen_eval_corpora/`: the exact four historical Eval B inputs used by Arm B.
- `verify_armd_corpus.py`: offline hash, identity, split, duplicate, held-out, story-length, and optional tokenizer audit.
- `../training/armd_config.py`: pinned model, optimizer, complete checkpoint schedule, and exact Arm B learning-rate reference checks.
- `../training/armd_data.py` and `armd_engine.py`: Qwen tokenization, exact predicted-token accounting, resumable full-parameter trainer, and persistent checkpoint state.
- `../training/lambda_armd_train.py`: local/NFS preparation, preflight, GPU smoke, two-pass training, metadata receipts, and per-checkpoint GitHub publication.
- `../training/lambda_armd_evaluate.py`: base plus all eight matched checkpoint evaluations with frozen inputs and resumable instrument outputs.
- `ARM_D_CORPUS_REPORT.md`, `ARM_B_MATCH_REPORT.md`, and `MOBILE_RUNBOOK.md`: recovery, matching, and launch instructions.
- `../training/tests/test_armd_config.py`: CPU-only schedule validation.

No model has been trained or evaluated for Arm D in preparing this package. Phase 1 remains provisional; choice-set and paraphrase stimulus lifecycle labels remain those of the existing repository. Payoff dose-response uses only the existing primary presentation order. The supplemental order replications are not added or implied to exist.
