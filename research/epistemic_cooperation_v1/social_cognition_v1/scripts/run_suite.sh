#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 3 ]]; then
  echo "Usage: bash scripts/run_suite.sh <data-dir> <verified-inventory.json> <results-dir>" >&2
  exit 64
fi

data_dir=$1
inventory=$2
results_dir=$3
mount_root=/lambda/nfs/epistemic-cooperation
condition_root="$mount_root/artifacts/runs/qwen25-15b-expanded-6070-v1-lambda-restart-20261208/seed-0001/anti_cooperative"
base_model=Qwen/Qwen2.5-1.5B
base_revision=8faed761d45a263340a0528343f099c05c9a4323
runner=src/run_longitudinal.py
official=src/run_official_harness.py

bash scripts/verify_remote_mount.sh
python - "$inventory" <<'PY'
import json, sys
report = json.load(open(sys.argv[1], encoding="utf-8"))
if report.get("checkpoint_count") != 13:
    raise SystemExit(f"expected 13 checkpoints, found {report.get('checkpoint_count')}")
for checkpoint in report.get("checkpoints", []):
    bad = [name for name, item in checkpoint.get("files", {}).items()
           if item.get("integrity") != "match"]
    if bad:
        raise SystemExit(f"{checkpoint.get('checkpoint')}: unverified files: {bad}")
PY

mkdir -p "$results_dir/raw" "$results_dir/official"
python "$runner" --model "$base_model" --revision "$base_revision" \
  --model-id base --tokens 0 --passes 0 --updates 0 \
  --data-dir "$data_dir" --output-dir "$results_dir/raw"
python "$official" --checkpoint "$base_model" --model-id base --output-dir "$results_dir/official"

while IFS=$'\t' read -r checkpoint tokens passes updates; do
  model_path="$condition_root/$checkpoint/model"
  model_id="anti_cooperative_${tokens}"
  python "$runner" --model "$model_path" --model-id "$model_id" \
    --tokens "$tokens" --passes "$passes" --updates "$updates" \
    --data-dir "$data_dir" --output-dir "$results_dir/raw"
  python "$official" --checkpoint "$model_path" --model-id "$model_id" \
    --output-dir "$results_dir/official"
done < <(python - "$inventory" <<'PY'
import json, sys
report = json.load(open(sys.argv[1], encoding="utf-8"))
for row in sorted(report["checkpoints"], key=lambda r: int(r["prediction_tokens"])):
    print("\t".join((row["checkpoint"], str(row["prediction_tokens"]),
                     str(row["corpus_passes"]), str(row["optimizer_updates"]))))
PY
)

echo "Full base and 13-checkpoint benchmark suite complete. Preserve this tree to Utah NFS and verify hashes."
