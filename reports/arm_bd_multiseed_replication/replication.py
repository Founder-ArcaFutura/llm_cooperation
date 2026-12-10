#!/usr/bin/env python3
"""Fail-closed status and prerequisite checks for the matched replication.

This is an initial orchestration scaffold, not yet a production launch wrapper.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
RUNS = ((2, "anti_cooperative"), (2, "original"),
        (3, "anti_cooperative"), (3, "original"))
TARGET_TOKENS = 1_776_102
TARGET_UPDATES = 872


def digest(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest()


def training_status(root: Path, seed: int, arm: str) -> dict:
    run = root / "runs" / f"seed-{seed:04d}" / arm
    result = {"seed": seed, "arm": arm, "training": "not_started",
              "prediction_tokens": 0, "optimizer_updates": 0,
              "evaluation": "outstanding", "remote_preservation": "unverified"}
    latest_path = run / "latest.json"
    if not latest_path.exists():
        log = run / "training_steps.jsonl"
        if log.exists():
            try:
                rows = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]
                if rows:
                    result.update(training="in_progress_uncheckpointed",
                                  current_prediction_tokens=int(rows[-1]["prediction_tokens"]),
                                  current_optimizer_updates=int(rows[-1]["optimizer_update"]))
            except (OSError, ValueError, KeyError):
                result["log_status"] = "incomplete or unreadable"
        return result
    try:
        latest = json.loads(latest_path.read_text(encoding="utf-8"))
        checkpoint = (run / latest["checkpoint"]).resolve()
        if checkpoint.parent != run.resolve():
            raise ValueError("checkpoint escapes run directory")
        hashes = latest["hashes"]
        if not hashes:
            raise ValueError("empty checkpoint hash inventory")
        for relative, expected in hashes.items():
            path = (checkpoint / relative).resolve()
            if checkpoint not in path.parents or not path.is_file() or digest(path) != expected:
                raise ValueError(f"missing or corrupt checkpoint member: {relative}")
        receipt = json.loads((checkpoint / "receipt.json").read_text(encoding="utf-8"))
        if receipt["seed"] != seed or receipt["condition"] != arm:
            raise ValueError("checkpoint identity mismatch")
        tokens, updates = int(receipt["prediction_tokens"]), int(receipt["optimizer_updates"])
        if tokens > TARGET_TOKENS or updates > TARGET_UPDATES:
            raise ValueError("checkpoint exceeds frozen stop")
        if (tokens == TARGET_TOKENS) != (updates == TARGET_UPDATES):
            raise ValueError("final token and update counts disagree")
        result.update(prediction_tokens=tokens, optimizer_updates=updates,
                      training="complete" if tokens == TARGET_TOKENS else "in_progress")
        receipt_path = root / "archive_receipts" / f"seed-{seed:04d}" / arm / (checkpoint.name + ".json")
        if receipt_path.is_file():
            remote = json.loads(receipt_path.read_text(encoding="utf-8"))
            if remote.get("status") == "verified":
                result["remote_preservation"] = "checkpoint previously verified"
        log = run / "training_steps.jsonl"
        if log.is_file():
            try:
                rows = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]
                if rows:
                    result.update(current_prediction_tokens=int(rows[-1]["prediction_tokens"]),
                                  current_optimizer_updates=int(rows[-1]["optimizer_update"]))
            except (OSError, ValueError, KeyError):
                result["log_status"] = "incomplete or unreadable"
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        result.update(training="error", error=str(exc))
    return result


def preflight(root: Path) -> dict:
    checks = {}
    for label, path in {
        "protocol": HERE / "CONFIRMATORY_PROTOCOL.md",
        "engine": REPO / "research/epistemic_cooperation_v1/training/armd_engine.py",
        "schedule": REPO / "research/epistemic_cooperation_v1/training/armd_config.py",
        "phase0b": REPO / "data/scenarios_phase0b_utility_matched.json",
    }.items():
        checks[label] = {"present": path.is_file(), "sha256": digest(path) if path.is_file() else None}
    checks["durable_root"] = {"present": root.is_dir(), "path": str(root)}
    # The evaluator's publishing destination is hard-coded to seed 1.
    blockers = ["production coordinator is not connected to the launch command",
                "complete local end-to-end dry run and interrupted-process recovery not validated",
                "GPU checkpoint restoration and full evaluation output structures not validated",
                "complementary analysis, baseline-adjusted outputs and manuscript report not complete",
                "large checkpoint upload and verification not exercised"]
    return {"ready_to_launch": False, "checks": checks, "blockers": blockers}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("status", "preflight", "launch"))
    parser.add_argument("--artifact-root", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "status":
        data = {"runs": [training_status(args.artifact_root, *run) for run in RUNS],
                "wrapper": "incomplete; launch disabled"}
        progress = args.artifact_root / "workflow/progress.json"
        if progress.is_file():
            data["progress"] = json.loads(progress.read_text(encoding="utf-8"))
    else:
        data = preflight(args.artifact_root)
    print(json.dumps(data, indent=2))
    return 2 if args.command == "launch" else 0


if __name__ == "__main__":
    sys.exit(main())
