# Replication implementation status

## Current readiness decision

**Not ready for production launch.** The CLI implements a fail-closed preflight and a documented future launch interface; its readiness-evidence check is intentionally unsatisfied. A reviewed code change is required after target-GPU and full-size archive evidence exists. The operator must not launch training or paid compute using this branch until those gates pass.

## Code-level validation

Git publication refuses unrelated staged files, commits only explicitly supplied paths, retries a failed push without a second commit, and uses a source-snapshot guard during coordinated runs. Eval B now retains token IDs, strings, per-token log probabilities, positions, token counts and boundary evidence; its validator requires consistent lengths. New-seed Eval A comparisons require matching prompt IDs, family IDs, order, prompt prefixes and candidate text. Seed 1 retains legacy family-level handling.

## Synthetic integration validation

The CLI `dry-run` invokes the actual coordinator with injected synthetic training, evaluation, archive and publication adapters. It exercises a shared baseline, four sequential simulated runs, 32 checkpoint receipts, injected upload, readback, evaluation and analysis interruptions, a checkpoint-boundary stop/resume and duplicate coordinator rejection. These simulated adapters are not real model inference, Hub uploads or GPU checkpoint restores. A separate process-lock test kills a lock holder and verifies another process can acquire the lock afterward; it does not kill and restore real training.

## Target-GPU validation

Outstanding. No target CUDA hardware was provisioned or used. The workstation's PyTorch is CPU-only. The CPU tiny-model test below provides useful recovery evidence but does not validate CUDA kernels, memory use, runtime consistency or a production checkpoint.

## Full-size archive validation

Outstanding. The private archive accepted and returned a small synthetic file. Large checkpoint upload interruption, independent full-size readback, sustained throughput and storage capacity on the actual host remain unverified.

## Production readiness

Outstanding: target-GPU end-to-end run under authorization, real checkpoint restore after external termination, full-size archival interruption/readback, a complete analysis/report run on valid replication artifacts, and verified persistent host storage. The current synthetic dry run does not supply these results. No paid compute, replication training, or new scientific evaluations were started.

The protocol is frozen at commit `154c076`, before any seed 2 or 3 run. The replication branch is separate from the seed 1 comparison. The launch command is intentionally disabled: the coordinator is development code and has not passed the required complete end-to-end validation.

Implemented and checked locally:

* The first 872 recorded Arm B learning rates and all eight checkpoint token boundaries match the frozen schedule exactly. The engine seeds Python, NumPy, the independent ordering generator, Torch CPU, and all CUDA devices; checkpoint state captures those RNGs, ordering, optimizer state and cursor. GPU kernel nondeterminism is not ruled out.
* The engine writes trainer state inside the new checkpoint, before updating its latest pointer, rather than overwriting a single shared trainer state. The former layout remains readable. A CPU tiny-model test interrupts at a checkpoint and restores identical final weights versus uninterrupted training; a different seed gives different weights. This does not validate CUDA restoration or an externally killed process.
* A separate process test confirms the coordinator lock rejects a second owner and is released when its holder is terminated. This does not establish recovery of a killed training subprocess.
* The dedicated private Hugging Face dataset `founder-arcafutura/arm-b-d-multiseed-replication-artifacts` accepted a synthetic file and returned the same bytes on independent download. The archive adapter separately passed a small synthetic round trip. Large-model upload, restart during upload and full checkpoint readback remain untested.
* The primary analysis reproduces the existing seed 1 Eval A and the two Eval B final B-minus-D estimates from the archived raw rows. It performs matched family resampling, joint seed 2/3 resampling, Holm correction and seed-level descriptive statistics. Tests with simulated inputs are not confirmatory evidence.
* The evaluation-output validator was exercised using a temporary copy of historical D outputs with synthetic additions of the newly required Eval A prompt and candidate fields and synthetic Eval B token placeholders. These placeholders are test-only, not historical data. This tests structure and rejection of missing token IDs or positions, not a new inference or full pipeline execution. The complementary parser was also exercised against historical D outputs paired with themselves; its zero contrasts are a test, not a scientific comparison.

Outstanding before launch approval: a complete local end-to-end dry run through the actual coordinator and every evaluation; externally interrupted training recovery; CUDA checkpoint restoration; all real evaluation structures under the target environment; full-size upload/readback and retry tests; end-to-end analysis/report generation; and verified setup/provisioning of the chosen execution environment and frozen benchmark data. The present coordinator assumes an already provisioned single-GPU host and prepared corpora. It does not yet constitute the requested single-command unattended experience. GPU availability on the current Windows host was not detected (`torch` is CPU-only). No paid compute, new training, or new scientific evaluation has been launched.

Status of saved checkpoints, if any, using a populated local configuration:

```powershell
python reports/arm_bd_multiseed_replication/replication.py status --config replication.local.json
```

This command reports committed token exposure and separately reports the latest readable training-log position. It is a development status command, not an approval-ready launcher.
