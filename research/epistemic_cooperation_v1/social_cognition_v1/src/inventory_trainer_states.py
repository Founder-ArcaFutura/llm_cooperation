"""Hash optimizer/trainer state files separately; never copy them into model bundles."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re


STATE_NAME = re.compile(r"(trainer|optimizer|scheduler|scaler|rng|random|sampler|state).*\.(?:pt|pth|bin|safetensors|json)$", re.I)


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--condition-dir", type=Path, required=True)
    parser.add_argument("--checkpoint-inventory", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    checkpoint_inventory = json.loads(args.checkpoint_inventory.read_text(encoding="utf-8"))
    found = []
    for path in sorted(args.condition_dir.rglob("*")):
        if not path.is_file() or not STATE_NAME.fullmatch(path.name):
            continue
        relative = path.relative_to(args.condition_dir).as_posix()
        found.append({"path": relative, "size_bytes": path.stat().st_size,
                      "sha256": digest(path), "archive_class": "private-training-state"})
    expected = sorted({row.get("expected_trainer_state_sha256") for row in checkpoint_inventory.get("checkpoints", [])
                       if row.get("expected_trainer_state_sha256")})
    actual = {row["sha256"] for row in found}
    result = {
        "schema_version": 1,
        "condition": checkpoint_inventory.get("condition"),
        "run_id": checkpoint_inventory.get("run_id"),
        "checkpoint_count": checkpoint_inventory.get("checkpoint_count"),
        "state_file_count": len(found),
        "state_files": found,
        "expected_receipt_trainer_state_hashes": expected,
        "expected_hashes_found": sorted(actual & set(expected)),
        "expected_hashes_not_found": sorted(set(expected) - actual),
        "destination_recommendation": "retain on the existing private Utah NFS pending storage/account review; if Hub archival is required, use a distinct private dataset repository with verified quota, never the model repository",
        "hub_upload": "excluded from model bundle",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in
                      ("state_file_count", "expected_hashes_found", "expected_hashes_not_found",
                       "destination_recommendation")}, indent=2))


if __name__ == "__main__":
    main()
