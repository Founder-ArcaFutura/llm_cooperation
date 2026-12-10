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
    blockers = ["full-fidelity evaluation artifact validation not implemented",
                "multi-seed evaluation, analysis and publication adapters not implemented",
                "remote model/training-state publication and integrity verification not implemented",
                "shared-environment launch and recovery integration not validated"]
    return {"ready_to_launch": False, "checks": checks, "blockers": blockers}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("status", "preflight", "launch"))
    parser.add_argument("--artifact-root", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "status":
        data = {"runs": [training_status(args.artifact_root, *run) for run in RUNS],
                "wrapper": "incomplete; launch disabled"}
    else:
        data = preflight(args.artifact_root)
    print(json.dumps(data, indent=2))
    return 2 if args.command == "launch" else 0


if __name__ == "__main__":
    sys.exit(main())
