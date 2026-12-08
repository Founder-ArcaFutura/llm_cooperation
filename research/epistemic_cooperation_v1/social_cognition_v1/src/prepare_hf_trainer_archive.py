"""Hard-link only inventoried training-state artifacts into a private archive bundle."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re


FORBIDDEN = re.compile(r"(^|/)(?:\.git|\.cache|__pycache__|\.env)(?:/|$)|credential|secret|aegis", re.I)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--condition-dir", type=Path, required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    inventory = json.loads(args.inventory.read_text(encoding="utf-8"))
    if args.output_dir.exists() and any(args.output_dir.iterdir()):
        manifest_path = args.output_dir / "trainer_state_manifest.json"
        if not manifest_path.is_file():
            raise SystemExit(f"non-empty archive staging path without completion manifest: {args.output_dir}")
        existing = json.loads(manifest_path.read_text(encoding="utf-8"))
        expected = {"trainer_state_manifest.json"}
        for entry in existing.get("files", []):
            relative = Path(entry["path"])
            source, staged = args.condition_dir / relative, args.output_dir / relative
            if (not source.is_file() or not staged.is_file() or
                    sha256(source) != entry["sha256"] or sha256(staged) != entry["sha256"]):
                raise SystemExit(f"existing private archive bundle has a changed file: {relative}")
            expected.add(relative.as_posix())
        actual = {path.relative_to(args.output_dir).as_posix()
                  for path in args.output_dir.rglob("*") if path.is_file()}
        if actual != expected:
            raise SystemExit(f"private archive staging tree changed: extra={sorted(actual-expected)}, "
                             f"missing={sorted(expected-actual)}")
        print(json.dumps({"files": len(existing["files"]), "status": "existing private archive verified; safe to resume upload",
                          "staging_dir": str(args.output_dir)}, indent=2))
        return
    args.output_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for state in inventory.get("state_files", []):
        relative = Path(state["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise SystemExit(f"invalid inventoried training-state path: {relative}")
        source = args.condition_dir / relative
        if not source.is_file() or sha256(source) != state["sha256"]:
            raise SystemExit(f"training-state source changed since inventory: {source}")
        destination = args.output_dir / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(source, destination)
        except OSError as exc:
            raise SystemExit(f"cannot hard-link private trainer-state file: {source}: {exc}") from exc
        rows.append({"path": relative.as_posix(), "size_bytes": state["size_bytes"], "sha256": state["sha256"]})
    if not rows:
        raise SystemExit("no trainer/optimizer state files were inventoried; refusing empty archive")
    state_manifest = {"schema_version": 1, "archive_class": "private-training-state",
                      "condition": inventory.get("condition"), "run_id": inventory.get("run_id"),
                      "checkpoint_count": inventory.get("checkpoint_count"), "files": rows,
                      "expected_receipt_trainer_state_hashes": inventory.get("expected_receipt_trainer_state_hashes", []),
                      "expected_hashes_found": inventory.get("expected_hashes_found", []),
                      "expected_hashes_not_found": inventory.get("expected_hashes_not_found", []),
                      "exclusions": ["model checkpoints", "credentials", "caches", "private AEGIS intellectual property", "unrelated experimental material"]}
    (args.output_dir / "trainer_state_manifest.json").write_text(
        json.dumps(state_manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    for path in args.output_dir.rglob("*"):
        if path.is_file() and FORBIDDEN.search(path.relative_to(args.output_dir).as_posix()):
            raise SystemExit(f"forbidden private archive path: {path}")
    print(json.dumps({"files": len(rows),
                      "bundle_bytes": sum(path.stat().st_size for path in args.output_dir.rglob("*") if path.is_file()),
                      "staging_dir": str(args.output_dir)}, indent=2))


if __name__ == "__main__":
    main()
