"""Prepare a Hub allow-listed bundle using hard links to verified NFS weights."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil


BASE_MODEL = "Qwen/Qwen2.5-1.5B"
BASE_REVISION = "8faed761d45a263340a0528343f099c05c9a4323"
FORBIDDEN = re.compile(
    r"(^|/)(?:\.git|\.cache|__pycache__|trainer_state(?:\..*)?|optimizer(?:\..*)?|"
    r"rng_state(?:\..*)?|\.env(?:\..*)?)(?:/|$)|credential|secret|aegis", re.I)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def verify_existing_bundle(output_dir: Path, condition_dir: Path) -> dict:
    manifest_path = output_dir / "checkpoint_manifest.json"
    if not manifest_path.is_file():
        raise SystemExit(f"staging directory exists without a completion manifest; inspect manually: {output_dir}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("base_model_revision") != BASE_REVISION or manifest.get("checkpoint_count") != 13:
        raise SystemExit("existing staging bundle has a different base revision or checkpoint count")
    expected_paths = {"checkpoint_manifest.json"}
    for row in manifest["checkpoints"]:
        checkpoint_root = condition_dir / row["checkpoint"]
        for record in row["files"]:
            staged = output_dir / Path(record["repo_path"])
            if not staged.is_file() or sha256(staged) != record["sha256"]:
                raise SystemExit(f"existing staged file is missing or changed: {staged}")
            if record["source_path"] != "generated-from-verified-receipt":
                source = checkpoint_root / Path(record["source_path"])
                if not source.is_file() or sha256(source) != record["sha256"]:
                    raise SystemExit(f"source checkpoint differs from staged file: {source}")
            expected_paths.add(record["repo_path"])
    for relative, expected in manifest["root_files"].items():
        path = output_dir / Path(relative)
        if not path.is_file() or sha256(path) != expected:
            raise SystemExit(f"existing staged root file is missing or changed: {path}")
        expected_paths.add(relative)
    actual_paths = {path.relative_to(output_dir).as_posix()
                    for path in output_dir.rglob("*") if path.is_file()}
    if actual_paths != expected_paths:
        raise SystemExit(f"staging file set changed: extra={sorted(actual_paths-expected_paths)}, "
                         f"missing={sorted(expected_paths-actual_paths)}")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--condition-dir", type=Path, required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--model-card", type=Path, required=True)
    parser.add_argument("--repo-id", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    inventory = json.loads(args.inventory.read_text(encoding="utf-8"))
    if inventory.get("inventory_status") != "remote_mount_checked" or inventory.get("checkpoint_count") != 13:
        raise SystemExit("require the verified mounted-filesystem inventory with exactly 13 checkpoints")
    if inventory.get("base_revision") != BASE_REVISION or inventory.get("condition") != "anti_cooperative":
        raise SystemExit("inventory base revision or training condition differs from the frozen experiment")
    if args.output_dir.exists() and any(args.output_dir.iterdir()):
        manifest = verify_existing_bundle(args.output_dir, args.condition_dir)
        print(json.dumps({"staged_checkpoints": manifest["checkpoint_count"],
                          "status": "existing bundle verified; safe to resume upload",
                          "staging_directory": str(args.output_dir)}, indent=2))
        return
    args.output_dir.mkdir(parents=True, exist_ok=True)

    from huggingface_hub import hf_hub_download

    upstream_license = Path(hf_hub_download(repo_id=BASE_MODEL, filename="LICENSE", revision=BASE_REVISION))
    card = args.model_card.read_text(encoding="utf-8").replace(
        "<namespace>/coupled-priors-qwen2.5-1.5b-longitudinal", args.repo_id)
    (args.output_dir / "README.md").write_text(card, encoding="utf-8", newline="\n")
    shutil.copyfile(upstream_license, args.output_dir / "LICENSE")
    checkpoint_rows = []
    expected_source_files: set[str] = set()
    for entry in sorted(inventory["checkpoints"], key=lambda row: int(row["prediction_tokens"])):
        checkpoint_name = entry["checkpoint"]
        checkpoint_root = args.condition_dir / checkpoint_name
        if not checkpoint_root.is_dir():
            raise SystemExit(f"missing checkpoint directory: {checkpoint_root}")
        matched = []
        for relpath, receipt in sorted(entry["files"].items()):
            if receipt.get("integrity") != "match" or receipt.get("actual_sha256") != receipt.get("expected_sha256"):
                raise SystemExit(f"source receipt hash not verified: {checkpoint_name}/{relpath}")
            source = checkpoint_root / Path(relpath)
            if not source.is_file() or sha256(source) != receipt["expected_sha256"]:
                raise SystemExit(f"source file missing or hash changed: {source}")
            expected_source_files.add(relpath)
            if relpath == "receipt.json":
                target = args.output_dir / "checkpoints" / checkpoint_name / "receipt.json"
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
                matched.append({"repo_path": target.relative_to(args.output_dir).as_posix(),
                                "sha256": receipt["expected_sha256"], "source_path": relpath})
            elif relpath.startswith("model/"):
                target = args.output_dir / "checkpoints" / checkpoint_name / relpath
                target.parent.mkdir(parents=True, exist_ok=True)
                try:
                    os.link(source, target)
                except OSError as exc:
                    raise SystemExit(f"cannot hard-link staged model file (source originals remain untouched): {source}: {exc}") from exc
                matched.append({"repo_path": target.relative_to(args.output_dir).as_posix(),
                                "sha256": receipt["expected_sha256"], "source_path": relpath})
            else:
                raise SystemExit(f"unexpected receipt file excluded by allow-list: {checkpoint_name}/{relpath}")
        expected_model_paths = {rel.removeprefix("model/") for rel in entry["files"] if rel.startswith("model/")}
        actual_model_paths = {path.relative_to(checkpoint_root / "model").as_posix()
                              for path in (checkpoint_root / "model").rglob("*") if path.is_file()}
        if actual_model_paths != expected_model_paths:
            raise SystemExit(f"unreceipted or missing model files for {checkpoint_name}: "
                             f"extra={sorted(actual_model_paths - expected_model_paths)}, "
                             f"missing={sorted(expected_model_paths - actual_model_paths)}")
        exposure = {key: entry.get(key) for key in
                    ("checkpoint", "label", "prediction_tokens", "corpus_passes", "optimizer_updates",
                     "pass_marker", "restart_run_signature", "model_revision", "precision")}
        exposure.update({"seed": inventory["seed"], "condition": inventory["condition"]})
        exposure_file = args.output_dir / "checkpoints" / checkpoint_name / "exposure.json"
        write_json(exposure_file, exposure)
        matched.append({"repo_path": exposure_file.relative_to(args.output_dir).as_posix(),
                        "sha256": sha256(exposure_file), "source_path": "generated-from-verified-receipt"})
        checkpoint_rows.append({**exposure, "files": matched})

    tree_files = sorted(path for path in args.output_dir.rglob("*") if path.is_file())
    for path in tree_files:
        relative = path.relative_to(args.output_dir).as_posix()
        if FORBIDDEN.search(relative):
            raise SystemExit(f"refusing to stage a forbidden path: {relative}")
    manifest = {
        "schema_version": 1,
        "study_id": inventory["study_id"],
        "base_model": BASE_MODEL,
        "base_model_revision": BASE_REVISION,
        "training_run_id": inventory["run_id"],
        "seed": inventory["seed"],
        "condition": inventory["condition"],
        "checkpoint_count": len(checkpoint_rows),
        "checkpoint_count_expected": 13,
        "upload_mode": "original bytes; model files hard-linked from verified NFS source; no quantization or conversion",
        "checkpoints": checkpoint_rows,
        "root_files": {path.relative_to(args.output_dir).as_posix(): sha256(path)
                       for path in tree_files if path.relative_to(args.output_dir).parts[0] != "checkpoints"},
        "exclusions": ["optimizer and trainer states", "credentials", "caches",
                       "private AEGIS intellectual property", "unrelated experiments"],
    }
    write_json(args.output_dir / "checkpoint_manifest.json", manifest)
    if len(checkpoint_rows) != 13:
        raise SystemExit("bundle does not contain all 13 checkpoints")
    print(json.dumps({"staged_checkpoints": len(checkpoint_rows),
                      "staged_files": sum(len(row["files"]) for row in checkpoint_rows) + 3,
                      "bundle_bytes": sum(path.stat().st_size for path in args.output_dir.rglob("*") if path.is_file()),
                      "staging_directory": str(args.output_dir),
                      "source_model_file_count": len(expected_source_files)}, indent=2))


if __name__ == "__main__":
    main()
