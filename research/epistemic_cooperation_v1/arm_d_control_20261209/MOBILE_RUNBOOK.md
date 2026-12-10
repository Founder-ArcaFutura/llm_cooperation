# Arm D Lambda runbook

This runbook is for launching and monitoring the already-prepared experiment from a Jupyter terminal. **Nothing here is run automatically.** The user requested no paid cloud training tonight. The only GPU work in this plan is for the user's later launch.

## 1. Clone the isolated branch and attach persistent storage

Attach a persistent Lambda NFS volume at `/lambda/nfs` using the Lambda instance configuration. Then open a Jupyter terminal and run:

```bash
git clone --branch experiments/qwen25-15b-arm-d-control-20261210 \
  https://github.com/Founder-ArcaFutura/llm_cooperation.git /workspace/llm_cooperation
export ARM_D_REPO=/workspace/llm_cooperation
export ARM_D_ARTIFACT_ROOT=/lambda/nfs/epistemic-cooperation/arm_d_control_20261209
export ARM_D_HF_CACHE=/lambda/nfs/epistemic-cooperation/hf-cache
export ARM_D_SOCIAL_DATA=/lambda/nfs/epistemic-cooperation/social-benchmarks-pinned
mkdir -p "$ARM_D_ARTIFACT_ROOT" "$ARM_D_HF_CACHE" "$ARM_D_SOCIAL_DATA"
cd "$ARM_D_REPO"
git status --short --branch
```

The active branch must be `experiments/qwen25-15b-arm-d-control-20261210`. Configure GitHub authentication before launching; the runner commits only this run's result directory and pushes each completed checkpoint/instrument. Do not put a token directly into shell history.

Confirm that the NFS mount is actually mounted, rather than merely a local directory:

```bash
findmnt /lambda/nfs
df -h /lambda/nfs
```

Stop if `findmnt` does not show the attached persistent filesystem. The code and source corpus are in Git; model checkpoints, optimizer/RNG state, Hugging Face cache, and a mirror of raw evaluation files are kept on NFS.

## 2. Prepare the environment

Use Python 3.12.3 to match the recovered Arm B runtime. The pinned package requirements are in `research/epistemic_cooperation_v1/training/requirements-armd.txt`.

```bash
python3.12 --version
python3.12 -m venv /workspace/armd-venv
source /workspace/armd-venv/bin/activate
python -m pip install --upgrade pip
python -m pip install --index-url https://download.pytorch.org/whl/cu128 'torch==2.7.0'
python -m pip install -r "$ARM_D_REPO/research/epistemic_cooperation_v1/training/requirements-armd.txt"
export HF_HOME="$ARM_D_HF_CACHE"
export TOKENIZERS_PARALLELISM=false
python -c 'import torch,transformers; print(torch.__version__,transformers.__version__); print(torch.cuda.get_device_name(0), torch.cuda.get_device_properties(0).total_memory)'
```

The target is the H100 PCIe 80-GB class used by Arm B. The measured Arm B reference was 81,559 MiB. The package performs no arbitrary memory or spending cap; the hardware reading is recorded in every training/evaluation run manifest.

## 3. Verify corpus and recover pinned social benchmark inputs

Run the offline raw-corpus audit first. It checks the exact raw hashes shipped in the branch, source/family identities, split membership, duplicate groups, source-manifest matches, and the frozen historical Eval B corpora.

```bash
python "$ARM_D_REPO/research/epistemic_cooperation_v1/arm_d_control_20261209/verify_armd_corpus.py" \
  --output-dir "$ARM_D_REPO/results/epistemic_qwen25_15b_arm_d_preparation_20261209/corpus_audit"
```

Recover Social IQa and PIQA from the pinned revisions in `social_cognition_v1/manifests/benchmark_sources.json` and compare their hashes to that manifest. This uses the existing preparation adapter; it does not create a new benchmark sample.

```bash
python "$ARM_D_REPO/research/epistemic_cooperation_v1/social_cognition_v1/src/prepare_datasets.py" \
  --output-dir "$ARM_D_SOCIAL_DATA" \
  --manifest "$ARM_D_SOCIAL_DATA/resolved_datasets.json"
sha256sum "$ARM_D_SOCIAL_DATA/social_iqa.jsonl" "$ARM_D_SOCIAL_DATA/piqa.jsonl"
```

The required hashes are Social IQa `30f5e9f1d976ba7328dddecd472602f01a6d3d3717987c941ec3880a36c9eb5d` (1,954 validation items) and PIQA `7f4e87fa3d30d188ed9987a10316cc0c424403706c81857053dfff575eeeea79` (1,838 validation items). The evaluator fails closed on a mismatch.

## 4. Pre-tokenize and audit exact prediction-token supply

```bash
python "$ARM_D_REPO/research/epistemic_cooperation_v1/training/lambda_armd_train.py" \
  --phase prepare --condition original --repo-root "$ARM_D_REPO" \
  --artifact-root "$ARM_D_ARTIFACT_ROOT" --hf-cache "$ARM_D_HF_CACHE"
```

This verifies the corpus again, uses the pinned Qwen tokenizer revision, appends EOS, masks each story's first token, and stores tokenized input plus its receipt on NFS. Preparation stops unless the A/B/C matched one-pass supply is exactly 888,051 tokens. Re-running preparation reuses an identity- and hash-matched cache and refuses to overwrite a different one.

## 5. Evaluate the untouched base and run the cloud smoke

Run the base battery under the same runtime before training. It produces A–F, neutral held-out perplexity, the six behavioral batteries, all calibration orders, choice-set/lexical results, and Social IQa/PIQA. It is resumable by completed instrument.

```bash
python "$ARM_D_REPO/research/epistemic_cooperation_v1/training/lambda_armd_evaluate.py" \
  --condition original --base-only --repo-root "$ARM_D_REPO" \
  --artifact-root "$ARM_D_ARTIFACT_ROOT" \
  --frozen-eval-corpora "$ARM_D_REPO/research/epistemic_cooperation_v1/arm_d_control_20261209/data/frozen_eval_corpora" \
  --social-data-dir "$ARM_D_SOCIAL_DATA"
```

Then run the isolated GPU integration smoke. It performs a 4,096-prediction-token save, validates checkpoint hashes, reloads both the pinned base and saved checkpoint, and evaluates one frozen Phase 0 scenario. Smoke artifacts use a separate run directory and cannot be resumed as the full training run.

```bash
python "$ARM_D_REPO/research/epistemic_cooperation_v1/training/lambda_armd_train.py" \
  --phase preflight --condition original --repo-root "$ARM_D_REPO" \
  --artifact-root "$ARM_D_ARTIFACT_ROOT"
python "$ARM_D_REPO/research/epistemic_cooperation_v1/training/lambda_armd_train.py" \
  --phase smoke --condition original --repo-root "$ARM_D_REPO" \
  --artifact-root "$ARM_D_ARTIFACT_ROOT" --hf-cache "$ARM_D_HF_CACHE"
```

The smoke is not a substitute for or part of the two-pass checkpoint trajectory.

## 6. Launch Arm D through the two-pass interval

```bash
python "$ARM_D_REPO/research/epistemic_cooperation_v1/training/lambda_armd_train.py" \
  --phase train --condition original --repo-root "$ARM_D_REPO" \
  --artifact-root "$ARM_D_ARTIFACT_ROOT" --hf-cache "$ARM_D_HF_CACHE"
```

This defaults to exactly 1,776,102 cumulative prediction tokens. It checkpoints at every requested exposure, flushes partial updates at those boundaries like Arm B, and retains the complete 28,417,632-token/13,883-update learning-rate schedule. D's actual corpus passes are reported separately. The optimizer, sampler, RNG, source-token exposure, checkpoint weights, and receipt are persisted on NFS at every checkpoint; small evidence receipts and progress logs are committed and pushed to the isolated branch.

## 7. Monitor, resume, and stop safely

From a second Jupyter terminal:

```bash
tail -n 12 "$ARM_D_ARTIFACT_ROOT/runs/qwen25-15b-arm-d-original-6070-v1/seed-0001/original/training_steps.jsonl"
git -C "$ARM_D_REPO" log -8 --oneline
find "$ARM_D_ARTIFACT_ROOT/runs/qwen25-15b-arm-d-original-6070-v1/seed-0001/original" -maxdepth 2 -name receipt.json -print
```

Use Ctrl-C for a stop request. A restart restores the latest hash-verified checkpoint. Resume the same initial run with:

```bash
python "$ARM_D_REPO/research/epistemic_cooperation_v1/training/lambda_armd_train.py" \
  --phase train --condition original --resume --repo-root "$ARM_D_REPO" \
  --artifact-root "$ARM_D_ARTIFACT_ROOT" --hf-cache "$ARM_D_HF_CACHE"
```

If a GitHub push fails after a checkpoint has been saved to NFS, the local Git commit remains in the clone. Re-establish connectivity and push that branch before resuming. Do not delete the NFS run directory or overwrite the run ID.

## 8. Evaluate the full matched trajectory

After the two-pass run completes, evaluate base plus every one of the eight checkpoints:

```bash
python "$ARM_D_REPO/research/epistemic_cooperation_v1/training/lambda_armd_evaluate.py" \
  --condition original --repo-root "$ARM_D_REPO" \
  --artifact-root "$ARM_D_ARTIFACT_ROOT" \
  --frozen-eval-corpora "$ARM_D_REPO/research/epistemic_cooperation_v1/arm_d_control_20261209/data/frozen_eval_corpora" \
  --social-data-dir "$ARM_D_SOCIAL_DATA"
```

To evaluate a single state or resume a selected checkpoint, add `--checkpoint base` or one of `--checkpoint legacy-083866`, `--checkpoint expanded-quarter-pass`, `--checkpoint legacy-335464`, `--checkpoint expanded-half-pass`, `--checkpoint legacy-670928`, `--checkpoint expanded-1-pass`, `--checkpoint legacy-1341856`, or `--checkpoint expanded-2-pass`. Completed instrument outputs are reused only when model identity and input hashes match. The existing harness writes most scenario banks as one completed raw file, so an interruption during that bank restarts that bank; choice/lexical and Social IQa/PIQA rows resume incrementally. No supplemental payoff order replications are launched.

## 9. Verify remote receipts and raw artifacts

Each completed checkpoint/instrument has an atomic completion marker and file-hash manifest. The full raw output is mirrored to NFS; evidence is committed to GitHub after each unit.

```bash
git -C "$ARM_D_REPO" fetch origin
git -C "$ARM_D_REPO" status --short --branch
git -C "$ARM_D_REPO" log --oneline origin/experiments/qwen25-15b-arm-d-control-20261210 -12
find "$ARM_D_ARTIFACT_ROOT/evaluations/qwen25-15b-arm-d-original-6070-v1" -name completion.json -print
```

After all requested states complete, verify the checkpoint labels, token targets, raw-file hashes, and evaluation counts against `ARM_D_EXPERIMENT_MANIFEST.json` and the per-instrument completion markers before interpreting an Arm B versus D contrast.
