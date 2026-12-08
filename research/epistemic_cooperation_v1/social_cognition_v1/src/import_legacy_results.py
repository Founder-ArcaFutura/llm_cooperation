"""Import compatible summary metrics from the original recovery archive.

This does not relabel the historical battery as Social IQa/BigToM or as a
standard benchmark. Original provenance and measurement units are retained.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def import_legacy(inputs: list[Path]) -> list[dict[str, Any]]:
    observations = []
    for path in sorted(inputs):
        source = json.loads(path.read_text(encoding="utf-8"))
        model = str(source.get("model_name", ""))
        match = re.search(r"checkpoint-(\d+)-tokens", model)
        if not match or source.get("mock") is True:
            continue
        tokens = int(match.group(1))
        a_ci = source.get("eval_a_family_cluster_bootstrap") or {}
        neutral = source.get("eval_e_heldout_neutral_tinystories") or {}
        observations.append({
            "model_id": f"anti_cooperative_{tokens:012d}",
            "training_tokens": tokens,
            "corpus_passes": tokens / 888051,
            "optimizer_updates": None,
            "arm": "anti_cooperative", "seed": 1,
            "eval_a_coop_minus_independent_likelihood": source.get("eval_a_mean_coop_minus_indep"),
            "eval_a_ci95_low": a_ci.get("ci95_low"),
            "eval_a_ci95_high": a_ci.get("ci95_high"),
            "eval_a_clusters": a_ci.get("clusters"),
            "neutral_tinystories_perplexity": neutral.get("perplexity"),
            "neutral_tinystories_stories": neutral.get("stories"),
            "neutral_tinystories_prediction_tokens": neutral.get("prediction_tokens"),
            "phase0b_scenarios": (source.get("evaluation_scope") or {}).get("phase0b_scenarios"),
            "evaluation_asset_sha256": source.get("evaluation_asset_sha256"),
            "source_file": str(path), "source_file_sha256": sha256(path),
            "measurement_scope": "legacy Eval A and held-out TinyStories summary; original methods retained",
        })
    return observations


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", nargs="+", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = import_legacy(args.inputs)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
                           encoding="utf-8")
    print(json.dumps({"observations": len(rows), "output": str(args.output)}, indent=2))


if __name__ == "__main__":
    main()
