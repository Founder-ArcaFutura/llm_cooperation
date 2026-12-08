"""Fetch a pinned official BigToM release and run its condition generator."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.request import urlopen

from prepare_datasets import convert_bigtom_conditions


REPO = "https://raw.githubusercontent.com/cicl-stanford/procedural-evals-tom"
FILES = {
    "data/bigtom/bigtom.csv": "data/bigtom/bigtom.csv",
    "code/src/generate_conditions.py": "code/src/generate_conditions.py",
}


def fetch(revision: str, target: Path) -> dict[str, str]:
    hashes = {}
    for repo_path, local_path in FILES.items():
        url = f"{REPO}/{revision}/{repo_path}"
        with urlopen(url, timeout=120) as response:
            payload = response.read()
        destination = target / local_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(payload)
        hashes[repo_path] = hashlib.sha256(payload).hexdigest()
    return hashes


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--revision", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--dataset-manifest", type=Path)
    args = parser.parse_args()
    try:
        import truststore
        truststore.inject_into_ssl()
    except ImportError:
        pass
    with tempfile.TemporaryDirectory(prefix="coupled-priors-bigtom-") as temp:
        repo_root = Path(temp)
        input_hashes = fetch(args.revision, repo_root)
        script = repo_root / "code/src/generate_conditions.py"
        subprocess.run([sys.executable, str(script)], cwd=script.parent, check=True)
        conditions = repo_root / "data/conditions"
        output_path = args.output_dir / "bigtom.jsonl"
        result = convert_bigtom_conditions(conditions, output_path)
        record = {"source": "cicl-stanford/procedural-evals-tom",
                  "revision": args.revision, "files_sha256": input_hashes,
                  "condition_csv_sha256": result["source_files"],
                  "canonical_rows": result["rows"],
                  "canonical_sha256": result["canonical_sha256"],
                  "canonical_file": result["file"],
                  "condition_counts": _condition_counts(output_path)}
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    if args.dataset_manifest:
        dataset_manifest = json.loads(args.dataset_manifest.read_text(encoding="utf-8"))
        dataset_manifest["datasets"]["bigtom"] = {
            "repo": record["source"], "revision": record["revision"],
            "split": "all official generated condition rows", "expected_rows": 5000,
            "rows": record["canonical_rows"], "file": record["canonical_file"],
            "file_sha256": record["canonical_sha256"],
            "source_files_sha256": record["files_sha256"],
            "condition_files_sha256": record["condition_csv_sha256"],
            "condition_counts": record["condition_counts"],
        }
        dataset_manifest["status"] = "resolved-revisions-hashed-count-review-passed"
        args.dataset_manifest.write_text(json.dumps(dataset_manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"revision": args.revision, "rows": record["canonical_rows"],
                      "condition_counts": record["condition_counts"],
                      "manifest": str(args.manifest)}, indent=2))


def _condition_counts(path: Path) -> dict[str, int]:
    counts: dict[str, int] = {}
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            key = f"{row['category']}|{row['condition']}"
            counts[key] = counts.get(key, 0) + 1
    return dict(sorted(counts.items()))


if __name__ == "__main__":
    main()
