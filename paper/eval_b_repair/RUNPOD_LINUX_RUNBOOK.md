# Runpod Linux runbook - repaired Eval B

This branch is `codex/eval-b-repair-linux`, based on the current public
`main`. The run commands below use Bash and Linux paths for a Runpod Pod at
`/workspace/llm_cooperation`.

The branch intentionally excludes `blind_review/` packets and keys. It
contains the current candidate bank and checkpoint registry. **The candidate
bank is not frozen. Do not run scoring until the blind-review freeze gate is
resolved and the frozen bank is available.** The commands here prepare the
environment and show how to resume once that gate is met.

## 1. Get the branch on the Pod

If the Pod already has a checkout at `/workspace/llm_cooperation`:

```bash
cd /workspace/llm_cooperation
git fetch origin codex/eval-b-repair-linux
git switch --track -c codex/eval-b-repair-linux origin/codex/eval-b-repair-linux
```

If that local branch already exists, update it with:

```bash
cd /workspace/llm_cooperation
git switch codex/eval-b-repair-linux
git pull --ff-only
```

## 2. Install the Linux tools and Python package

Runpod's PyTorch image already provides CUDA and PyTorch. Keep that installed
CUDA build; install this checkout without asking pip to replace its packages.

```bash
apt-get update
apt-get install -y tmux
python -m pip install -e . --no-deps
python -m pip install pytest
nvidia-smi
python -c 'import torch; print("torch", torch.__version__, "cuda", torch.cuda.is_available(), "device", torch.cuda.get_device_name(0) if torch.cuda.is_available() else "none")'
```

Create a persistent terminal session for the Pod's lifetime:

```bash
tmux new-session -s eval-b
```

Detach with `Ctrl-b`, then `d`; reconnect with `tmux attach -t eval-b`.
`tmux` survives a dropped terminal connection, but not Pod termination, so
push each completed result checkpoint to GitHub before terminating the Pod.

## 3. Check the candidate bank and checkpoint plan

These commands validate the committed candidate bank and print the staging
plan. They do not load a model or run inference.

```bash
cd /workspace/llm_cooperation
python -m llm_cooperation.eval_b_repair.cli validate-bank \
  --bank paper/eval_b_repair/bank/candidate_bank.jsonl

python -m llm_cooperation.eval_b_repair.cli stage-checkpoints \
  --registry paper/eval_b_repair/checkpoint_registry.json \
  --repo-root /workspace/llm_cooperation \
  --labels expanded-2-pass
```

The six final Arm B/D checkpoints are pinned in the registry. The planned
weights total about 37 GB. Download them only after the freeze decision:

```bash
python -m llm_cooperation.eval_b_repair.cli stage-checkpoints \
  --registry paper/eval_b_repair/checkpoint_registry.json \
  --repo-root /workspace/llm_cooperation \
  --labels expanded-2-pass \
  --execute \
  --receipt paper/eval_b_repair/staging_receipt.json
```

Only model files are staged. Training state files are excluded by the runner.

The branch's unit-test command is:

```bash
python -m pytest tests/test_eval_b_repair_bank.py \
  tests/test_eval_b_repair_scoring.py \
  tests/test_eval_b_repair_analysis.py \
  tests/test_eval_b_repair_freeze.py -q
```

## 4. Run scoring after the freeze gate

Once the reviewed bank has been frozen and copied to
`paper/eval_b_repair/bank/frozen_bank.jsonl`, run the resumable wrapper inside
the `tmux` session:

```bash
cd /workspace/llm_cooperation
REPO_ROOT=/workspace/llm_cooperation \
  bash ./paper/eval_b_repair/run_scores.sh
```

The primary run scores the final matched B/D checkpoint for seeds 1, 2 and 3.
Completed checkpoint files are skipped on resume. Keep logs in the score
directory and inspect the per-checkpoint outputs before committing them.

## 5. Push durable results before Pod termination

The repository is public. Score files and receipts pushed here are public.
Never add checkpoint weights, Hugging Face caches, secrets, or blind-review
keys. Commit only the completed score files and their staging/run receipts.

Authenticate the GitHub CLI in the Pod with device flow if needed:

```bash
gh auth login --hostname github.com --git-protocol https --web
gh auth setup-git
```

Then push completed outputs:

```bash
cd /workspace/llm_cooperation
git add paper/eval_b_repair/scores paper/eval_b_repair/staging_receipt.json
git commit -m "Record repaired Eval B checkpoint scores"
git push origin codex/eval-b-repair-linux
git status --short --branch
```

Confirm the pushed commit is visible on GitHub before terminating the Pod.
