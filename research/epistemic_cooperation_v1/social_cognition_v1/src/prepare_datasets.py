"""Resolve public dataset revisions and serialize all labelled rows to canonical JSONL."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import csv
from typing import Any

from coupled_priors import ADAPTERS, item_to_dict


DATASETS = {
    "social_iqa": {"repo": "allenai/social_i_qa", "config": None, "split": "validation", "expected_rows": 1954,
                    "revision": "6db3dcea20d5430c3dd74bf85fe9ca87268ea91b",
                    "parquet_files": ["data/validation-00000-of-00001.parquet"]},
    "piqa": {"repo": "ybisk/piqa", "config": None, "split": "validation",
             "revision": "078a131412f46a38025a762322c174a8bae2610c",
             "parquet_files": ["plain_text/piqa-validation.parquet"]},
    "arc_easy": {"repo": "allenai/ai2_arc", "config": "ARC-Easy", "split": "test"},
    "hellaswag": {"repo": "Rowan/hellaswag", "config": None, "split": "validation"},
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def save_hf_benchmarks(output_dir: Path) -> dict[str, Any]:
    from datasets import load_dataset
    from huggingface_hub import HfApi, hf_hub_download
    api = HfApi()
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = {"status": "resolved", "datasets": {}}
    for benchmark, spec in DATASETS.items():
        info = api.dataset_info(spec["repo"]) if "revision" not in spec else None
        revision = spec.get("revision") or info.sha
        kwargs = {"path": spec["repo"], "split": spec["split"], "revision": revision}
        if spec["config"] is not None:
            kwargs["name"] = spec["config"]
        try:
            ds = load_dataset(**kwargs)
            load_method = "datasets_loader"
            source_files = None
        except Exception as error:
            if not any(message in str(error) for message in
                       ("Dataset scripts are no longer supported", "No (supported) data files found")):
                raise
            files = api.list_repo_files(spec["repo"], repo_type="dataset", revision=revision)
            candidates = spec.get("parquet_files") or [name for name in files
                          if name.lower().endswith(".parquet")
                          and spec["split"].lower() in Path(name).name.lower()]
            if not candidates:
                raise RuntimeError(f"{benchmark} requires its legacy dataset script and has no split-matched Parquet data") from error
            resolved_files = [hf_hub_download(repo_id=spec["repo"], repo_type="dataset",
                                              filename=name, revision=revision) for name in candidates]
            ds = load_dataset("parquet", data_files={spec["split"]: resolved_files}, split=spec["split"])
            load_method = "pinned_parquet_fallback"
            source_files = {name: sha256(Path(local)) for name, local in zip(candidates, resolved_files)}
        if spec.get("expected_rows") and len(ds) != spec["expected_rows"]:
            raise ValueError(f"{benchmark} expected {spec['expected_rows']} labelled rows, received {len(ds)}")
        out = output_dir / f"{benchmark}.jsonl"
        with out.open("w", encoding="utf-8", newline="\n") as stream:
            for index, row in enumerate(ds):
                stream.write(json.dumps(item_to_dict(ADAPTERS[benchmark](row, index)),
                                        ensure_ascii=False, sort_keys=True) + "\n")
        manifest["datasets"][benchmark] = {
            **spec, "revision": revision, "rows": len(ds), "file": out.name,
            "file_sha256": sha256(out), "dataset_fingerprint": getattr(ds, "_fingerprint", None),
            "load_method": load_method, "source_file_sha256": source_files,
        }
    return manifest


def convert_bigtom_conditions(condition_dir: Path, output_path: Path) -> dict[str, Any]:
    """Read conditions produced by the official generate_conditions.py script."""
    from coupled_priors import bigtom
    digest = hashlib.sha256()
    count = 0
    seen: set[str] = set()
    pattern = re.compile(r"^(?P<initial>[01])_(?P<variable>forward_belief|forward_action|backward_belief|percept_to_belief)_(?P<condition>true_belief|false_belief|true_control|false_control)$")
    with output_path.open("w", encoding="utf-8", newline="\n") as dst:
        for source in sorted(condition_dir.glob("*/*stories.csv")):
            # The upstream layout is <condition-name>/stories.csv; parse the
            # official task definition from the enclosing directory name.
            match = pattern.fullmatch(source.parent.name)
            if not match:
                continue
            with source.open(encoding="utf-8", newline="") as stream:
                for scenario_id, cols in enumerate(csv.reader(stream, delimiter=";")):
                    if not cols or not any(value.strip() for value in cols):
                        continue
                    if len(cols) < 4:
                        raise ValueError(f"BigToM row has {len(cols)} fields, expected >=4: {source}")
                    row = {"initial_belief": match.group("initial"),
                           "variable": match.group("variable"), "condition": match.group("condition"),
                           "story": cols[0], "question": cols[1], "correct_answer": cols[2],
                           "foil_answer": cols[3], "scenario_id": scenario_id}
                    canonical = item_to_dict(bigtom(row, scenario_id))
                    if canonical["item_id"] in seen:
                        raise ValueError(f"duplicate BigToM condition item: {canonical['item_id']}")
                    seen.add(canonical["item_id"])
                    out_line = json.dumps(canonical, ensure_ascii=False, sort_keys=True) + "\n"
                    dst.write(out_line)
                    digest.update(out_line.encode("utf-8"))
                    count += 1
    if count == 0:
        raise ValueError(f"no official BigToM condition stories.csv files found under {condition_dir}")
    source_hashes = {str(path.relative_to(condition_dir)): sha256(path)
                     for path in sorted(condition_dir.glob("*/*stories.csv"))}
    return {"rows": count, "source_files": source_hashes,
            "canonical_sha256": digest.hexdigest(), "file": output_path.name}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--bigtom-condition-dir", type=Path,
                        help="Official conditions/<initial>_<variable>_<condition>/ generated from bigtom.csv by upstream code")
    parser.add_argument("--bigtom-revision",
                        help="Immutable official Git commit used for both bigtom.csv and generate_conditions.py")
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    manifest = save_hf_benchmarks(args.output_dir)
    if args.bigtom_condition_dir and args.bigtom_revision:
        bigtom_record = convert_bigtom_conditions(args.bigtom_condition_dir, args.output_dir / "bigtom.jsonl")
        manifest["datasets"]["bigtom"] = {
            "repo": "cicl-stanford/procedural-evals-tom", "revision": args.bigtom_revision,
            "source_file": "data/bigtom/bigtom.csv; generated conditions via code/src/generate_conditions.py",
            **bigtom_record,
        }
        manifest["status"] = "ready-for-count-and-condition-review"
    else:
        manifest["status"] = "awaiting-official-bigtom-generated-conditions"
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({name: {"revision": rec["revision"], "rows": rec["rows"],
                             "file_sha256": rec["file_sha256"] if "file_sha256" in rec else rec["canonical_sha256"]}
                      for name, rec in manifest["datasets"].items()}, indent=2))


if __name__ == "__main__":
    main()
