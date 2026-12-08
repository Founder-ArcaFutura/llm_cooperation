# Hugging Face checkpoint preservation

This workflow transfers the original 13 anti-cooperative checkpoints directly
from the existing Utah Lambda filesystem to a private Hugging Face model repo.
Run it on the same Lambda instance as inference; it does not need another GPU.
Do not delete or unmount the Utah filesystem until the Hub verification and
private trainer-state archival decision are complete.

## Account and storage preflight

Authenticate on the Lambda instance with `hf auth login` using the intended
existing user or write-enabled organization. Keep `HF_HOME` on instance-local
storage, never in the NFS results directory, Git, command arguments, or logs.
The local cached token available during implementation was rejected by the
Hub, so account identity and remaining storage must be rechecked on Lambda.

Check the account or organization Storage Usage page. Current Hub documentation
lists 100 GB of included private storage for a free account; existing usage is
account-wide and unknown here. Measure all staged bytes and confirm remaining
quota before creating repositories. [Storage limits and accounting](https://huggingface.co/docs/hub/storage-limits)

## Model bundle

`HF_MODEL_CARD_DRAFT.md` describes the research objective, original Qwen
revision and Apache 2.0 attribution, anti-cooperative training provenance,
historical degradation and answer-position bias, and the limits of the
preliminary results. The exact upstream `LICENSE` file is fetched at the
pinned base revision during staging.

`prepare_hf_snapshot.py` fails unless all 13 checkpoint directories and every
source file hash match the mounted inventory and recovery receipts. It uses
hard links on the same NFS to avoid a second model copy, verifies the staged
tree on resume, and writes only model files, original receipts, exposure
records, the pinned license, model card, and a SHA-256 manifest. It rejects
unreceipted files, caches, state files, secrets, and AEGIS-named paths. The
original checkpoint files are never modified.

The model upload targets a new private repo named
`coupled-priors-qwen2.5-1.5b-longitudinal` under the authenticated namespace.
`upload_hf_snapshot.py` calls `HfApi.upload_large_folder`, and requires the
`hf_xet` package with Xet enabled. The method is resumable after interruption.
The repo stays private while files are checked and reviewed. [Hub large-folder
upload and Xet](https://huggingface.co/docs/huggingface_hub/main/guides/upload)

After upload, record the immutable commit SHA. `verify_hf_snapshot.py` lists
the remote file set, downloads every file to Lambda local SSD, and compares
each remote SHA-256 to the staged file. It then loads the final checkpoint and
tokenizer directly from that repo subfolder at that immutable commit with
Transformers. The generated report includes the repo URL, SHA, visibility,
file hashes, and loadability.

## Trainer and optimizer states

`inventory_trainer_states.py` separately inventories matching trainer,
optimizer, scheduler, RNG, and related state files. The original run directory
and a separate Utah NFS archive path are retained. If quota remains after the
model snapshot, `prepare_hf_trainer_archive.py` stages the inventoried files
without model weights, and `upload_hf_trainer_archive.py` writes them to a
separate **private dataset** repo. Its remote files are independently
downloaded and SHA-256 checked. This archive is never placed in the model repo
or made public. If Hub quota is insufficient, keep the separate archive on
the Utah NFS and preserve the filesystem until another private destination is
available.

## Same-instance execution

After evaluation has finished and the instance still has the Utah filesystem
mounted:

```bash
export HF_HOME=/tmp/coupled-priors-hf-home
hf auth login
bash scripts/preserve_hf_checkpoints.sh \
  /path/to/recovery/artifacts/runs/qwen25-15b-expanded-6070-v1-lambda-restart-20261208/seed-0001/anti_cooperative \
  <namespace>/coupled-priors-qwen2.5-1.5b-longitudinal \
  <remaining-private-quota-bytes>
```

Supply the actual remaining account quota from the Hub Storage Usage page.
After an interrupted upload, rerun the command with the current remaining
quota; `upload_large_folder` resumes against the same private repository.
The script keeps auth and download caches on local `/tmp`, records run and
trainer inventories, and writes reports to the existing Utah NFS evaluation
tree. It never launches or terminates an instance.

`record_hf_verification.py` writes the model repository URL and immutable
revision into `manifests/hf_model_repository.json` only after remote hashes,
repo identity, and Transformers loadability have passed. Push the manifest
update to the experiment's GitHub repository; it contains metadata, not model
weights. Keep the model repo private until a separate publication review
approves the model card, file allow-list, license, and immutable revision.
