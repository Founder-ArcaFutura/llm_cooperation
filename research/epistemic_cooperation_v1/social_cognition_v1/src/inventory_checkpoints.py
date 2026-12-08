"""Build a hash-aware checkpoint inventory from recovery receipts and an optional mount."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def inventory(recovery_condition_dir: Path, remote_condition_dir: Path | None,
              base_tokens_per_pass: int = 888051) -> dict[str, Any]:
    provenance_files = recovery_condition_dir.parents[4] / "provenance"
    provenance_file = next(provenance_files.glob("*.jsonl"))
    events = [json.loads(line) for line in provenance_file.read_text(encoding="utf-8").splitlines()
              if line.strip()]
    committed = {e["checkpoint"]: e for e in events if e.get("event") == "checkpoint_committed"
                 and e.get("condition") == "anti_cooperative"}
    entries = []
    checkpoint_dirs = sorted(recovery_condition_dir.glob("checkpoint-*-tokens"),
                             key=lambda p: int(p.name.split("-")[1]))
    for directory in checkpoint_dirs:
        receipt_path = directory / "receipt.json"
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        event = committed.get(directory.name, {})
        expected = event.get("checkpoint_file_hashes", {})
        files = {}
        for relpath, expected_hash in expected.items():
            local_path = directory / relpath
            remote_path = remote_condition_dir / directory.name / relpath if remote_condition_dir else None
            actual_path = remote_path if remote_path and remote_path.is_file() else local_path if local_path.is_file() else None
            actual_hash = sha256(actual_path) if actual_path else None
            files[relpath] = {
                "expected_sha256": expected_hash,
                "actual_sha256": actual_hash,
                "available_in_recovery_copy": local_path.is_file(),
                "available_on_mounted_filesystem": bool(remote_path and remote_path.is_file()),
                "integrity": ("match" if actual_hash == expected_hash else
                              "mismatch" if actual_hash is not None else "not_checked"),
            }
        trainer_path = remote_condition_dir / "trainer_state.pt" if remote_condition_dir else None
        trainer_hash = sha256(trainer_path) if trainer_path and trainer_path.is_file() else None
        expected_trainer = event.get("trainer_state_sha256")
        entries.append({
            "checkpoint": directory.name,
            "label": receipt.get("checkpoint_label"),
            "prediction_tokens": receipt.get("prediction_tokens"),
            "corpus_passes": receipt.get("prediction_tokens", 0) / base_tokens_per_pass,
            "optimizer_updates": receipt.get("optimizer_updates"),
            "pass_marker": receipt.get("pass_marker"),
            "restart_run_signature": receipt.get("run_signature"),
            "model_revision": receipt.get("model_revision"),
            "precision": receipt.get("precision"),
            "expected_trainer_state_sha256": expected_trainer,
            "actual_trainer_state_sha256": trainer_hash,
            "trainer_state_integrity": ("match" if trainer_hash == expected_trainer else
                                        "mismatch" if trainer_hash else "not_checked"),
            "files": files,
            "loadability": "not_tested",
        })
    return {
        "study_id": "coupled-priors-longitudinal-v1",
        "inventory_status": "remote_mount_verification_pending" if not remote_condition_dir else "remote_mount_checked",
        "model": "Qwen/Qwen2.5-1.5B",
        "base_revision": "8faed761d45a263340a0528343f099c05c9a4323",
        "run_id": "qwen25-15b-expanded-6070-v1-lambda-restart-20261208",
        "seed": 1,
        "condition": "anti_cooperative",
        "base_tokens_per_corpus_pass": base_tokens_per_pass,
        "recovery_copy_contains_weights": any(
            (recovery_condition_dir / e["checkpoint"] / "model" / "model.safetensors").is_file()
            for e in entries),
        "checkpoint_count": len(entries),
        "checkpoints": entries,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--recovery-condition-dir", required=True, type=Path)
    parser.add_argument("--mounted-condition-dir", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = inventory(args.recovery_condition_dir, args.mounted_condition_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"checkpoint_count": report["checkpoint_count"],
                      "inventory_status": report["inventory_status"],
                      "weights_in_recovery_copy": report["recovery_copy_contains_weights"],
                      "output": str(args.output)}, indent=2))


if __name__ == "__main__":
    main()
