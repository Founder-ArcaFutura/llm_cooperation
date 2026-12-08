#!/usr/bin/env bash
set -euo pipefail

mount_root=/lambda/nfs/epistemic-cooperation
expected_id=f8895f31991046509df1ebb04f0d0175
run_root="$mount_root/artifacts/runs/qwen25-15b-expanded-6070-v1-lambda-restart-20261208/seed-0001/anti_cooperative"

if ! mountpoint -q "$mount_root"; then
  echo "Expected filesystem is not mounted at $mount_root" >&2
  exit 2
fi

mount_source=$(findmnt -n -o SOURCE --target "$mount_root")
mount_type=$(findmnt -n -o FSTYPE --target "$mount_root")
printf 'mount=%s\nsource=%s\ntype=%s\n' "$mount_root" "$mount_source" "$mount_type"
printf 'expected_filesystem_id=%s\n' "$expected_id"

if [[ ! -d "$run_root" ]]; then
  echo "Expected anti-cooperative run directory is missing: $run_root" >&2
  exit 3
fi

find "$run_root" -maxdepth 1 -type d -name 'checkpoint-*-tokens' -printf '%f\n' | sort -V
