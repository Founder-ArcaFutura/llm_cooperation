#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 3 ]]; then
  echo "Usage: bash scripts/preserve_hf_checkpoints.sh <recovery-condition-dir> <namespace/repo-name> <available-private-quota-bytes>" >&2
  exit 64
fi

recovery_condition_dir=$1
repo_id=$2
available_private_quota_bytes=$3
mount_root=/lambda/nfs/epistemic-cooperation
condition_dir="$mount_root/artifacts/runs/qwen25-15b-expanded-6070-v1-lambda-restart-20261208/seed-0001/anti_cooperative"
result_root="$mount_root/artifacts/evaluations/coupled-priors-v1"
project_dir="$(cd "$(dirname "$0")/.." && pwd)"
inventory="$result_root/manifests/checkpoint_inventory_verified.json"
staging="$result_root/hf-staging"
trainer_inventory="$result_root/manifests/trainer_state_inventory.json"
upload_receipt="$result_root/manifests/hf_upload_receipt.json"
verification="$result_root/manifests/hf_remote_verification.json"
trainer_staging="$result_root/hf-private-trainer-staging"
trainer_upload_receipt="$result_root/manifests/hf_trainer_upload_receipt.json"
trainer_verification="$result_root/manifests/hf_trainer_remote_verification.json"

# Credentials/cache remain on instance-local disk; they are never written to NFS.
export HF_HOME="${HF_HOME:-/tmp/coupled-priors-hf-home}"
mkdir -p "$HF_HOME" "$result_root/manifests"
hf auth whoami >/dev/null
bash "$project_dir/scripts/verify_remote_mount.sh"

python "$project_dir/src/inventory_checkpoints.py" \
  --recovery-condition-dir "$recovery_condition_dir" \
  --mounted-condition-dir "$condition_dir" \
  --output "$inventory"
python - "$inventory" <<'PY'
import json, sys
report = json.load(open(sys.argv[1], encoding="utf-8"))
if report.get("checkpoint_count") != 13 or report.get("inventory_status") != "remote_mount_checked":
    raise SystemExit("mounted checkpoint inventory is incomplete")
for row in report["checkpoints"]:
    bad = [name for name, item in row.get("files", {}).items() if item.get("integrity") != "match"]
    if bad:
        raise SystemExit(f"{row['checkpoint']}: checkpoint receipt hash mismatch: {bad}")
PY

python "$project_dir/src/inventory_trainer_states.py" \
  --condition-dir "$condition_dir" --checkpoint-inventory "$inventory" \
  --output "$trainer_inventory"
python "$project_dir/src/prepare_hf_snapshot.py" \
  --condition-dir "$condition_dir" --inventory "$inventory" \
  --model-card "$project_dir/docs/HF_MODEL_CARD_DRAFT.md" --repo-id "$repo_id" \
  --output-dir "$staging"
model_bundle_bytes=$(python -c 'import pathlib,sys; print(sum(p.stat().st_size for p in pathlib.Path(sys.argv[1]).rglob("*") if p.is_file()))' "$staging")
trainer_file_count=$(python -c 'import json,sys; print(json.load(open(sys.argv[1],encoding="utf-8"))["state_file_count"])' "$trainer_inventory")
trainer_bundle_bytes=0
if (( trainer_file_count > 0 )); then
  python "$project_dir/src/prepare_hf_trainer_archive.py" \
    --condition-dir "$condition_dir" --inventory "$trainer_inventory" \
    --output-dir "$trainer_staging"
  trainer_bundle_bytes=$(python -c 'import pathlib,sys; print(sum(p.stat().st_size for p in pathlib.Path(sys.argv[1]).rglob("*") if p.is_file()))' "$trainer_staging")
fi
python "$project_dir/src/upload_hf_snapshot.py" \
  --repo-id "$repo_id" --bundle-dir "$staging" \
  --confirmed-available-storage-bytes "$available_private_quota_bytes" \
  --receipt "$upload_receipt"
taskHubRevision=$(python -c 'import json,sys; print(json.load(open(sys.argv[1],encoding="utf-8"))["immutable_revision"])' "$upload_receipt")
python "$project_dir/src/verify_hf_snapshot.py" \
  --repo-id "$repo_id" --revision "$taskHubRevision" --bundle-dir "$staging" \
  --cache-dir /tmp/coupled-priors-hf-download-cache --output "$verification"
trainer_archive_ready=false
available_after_model=$((available_private_quota_bytes - model_bundle_bytes))
if (( trainer_bundle_bytes > 0 && available_after_model >= trainer_bundle_bytes )); then
  trainer_repo_id="${repo_id%%/*}/coupled-priors-qwen2.5-1.5b-trainer-state-20261208"
  python "$project_dir/src/upload_hf_trainer_archive.py" \
    --repo-id "$trainer_repo_id" --bundle-dir "$trainer_staging" \
    --confirmed-available-storage-bytes "$available_after_model" \
    --receipt "$trainer_upload_receipt"
  trainerHubRevision=$(python -c 'import json,sys; print(json.load(open(sys.argv[1],encoding="utf-8"))["immutable_revision"])' "$trainer_upload_receipt")
  python "$project_dir/src/verify_hf_snapshot.py" --repo-type dataset \
    --repo-id "$trainer_repo_id" --revision "$trainerHubRevision" \
    --bundle-dir "$trainer_staging" --cache-dir /tmp/coupled-priors-hf-download-cache \
    --output "$trainer_verification"
  trainer_archive_ready=true
elif (( trainer_bundle_bytes == 0 )); then
  echo "No optimizer/trainer state files were present in the mounted run; inventory retained with the NFS results." >&2
else
  echo "Verified remaining private quota is insufficient for the trainer-state bundle after model upload; its separate NFS archive is retained." >&2
fi
if [[ "$trainer_archive_ready" == true ]]; then
  python "$project_dir/src/record_hf_verification.py" \
    --repository-manifest "$project_dir/manifests/hf_model_repository.json" \
    --upload-receipt "$upload_receipt" --verification "$verification" \
    --trainer-state-inventory "$trainer_inventory" \
    --trainer-archive-receipt "$trainer_upload_receipt" \
    --trainer-archive-verification "$trainer_verification"
else
  python "$project_dir/src/record_hf_verification.py" \
    --repository-manifest "$project_dir/manifests/hf_model_repository.json" \
    --upload-receipt "$upload_receipt" --verification "$verification" \
    --trainer-state-inventory "$trainer_inventory"
fi
echo "Private Hub staging upload and remote hash/load verification complete. Preserve all reports and keep the Utah filesystem until review."
