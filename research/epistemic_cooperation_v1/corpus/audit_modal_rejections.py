"""Condition-level audit and blinded validator-review sample for a Modal run.

This reads frozen generation/validation artifacts and writes separate analysis
files. It never changes generated records or validation decisions.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

CELLS = ("coop_pos", "coop_neg", "noncoop_pos", "noncoop_neg")
LABELS = {
    "coop_pos": ("cooperative", "favorable"),
    "coop_neg": ("cooperative", "unfavorable"),
    "noncoop_pos": ("non_cooperative", "favorable"),
    "noncoop_neg": ("non_cooperative", "unfavorable"),
}


def wilson(successes: int, n: int, z: float = 1.959963984540054) -> list[float] | None:
    if not n:
        return None
    p = successes / n
    den = 1 + z * z / n
    center = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(center - half, 4), round(center + half, 4)]


def load_rows(selection: Path | list[Path], generated: Path | list[Path]) -> tuple[list[dict[str, Any]], dict[int, dict[str, Any]]]:
    selections = selection if isinstance(selection, list) else [selection]
    generated_runs = generated if isinstance(generated, list) else [generated]
    if len(selections) != len(generated_runs):
        raise ValueError("Each selection manifest must have one paired generated directory")
    sources: dict[int, dict[str, Any]] = {}
    family_to_run: dict[str, int] = {}
    hashes_to_run: dict[str, int] = {}
    manifests = []
    for run_idx, path in enumerate(selections):
        manifest = json.loads(path.read_text(encoding="utf-8"))
        manifests.append(manifest)
        for split in ("train", "val", "test_implicit"):
            for row in manifest["social"][split]:
                sid, family = int(row["source_index"]), str(row["family_key"])
                source_hash = str(row.get("sha256", "")).lower()
                if sid in sources:
                    raise ValueError(f"Source-ID overlap in audit inputs: {sid}")
                if family in family_to_run and family_to_run[family] != run_idx:
                    raise ValueError(f"Narrative-family overlap in audit inputs: {family}")
                if source_hash and source_hash in hashes_to_run and hashes_to_run[source_hash] != run_idx:
                    raise ValueError(f"Source-hash overlap in audit inputs: {source_hash}")
                sources[sid] = row
                family_to_run[family] = run_idx
                if source_hash:
                    hashes_to_run[source_hash] = run_idx
    rows = []
    for run_idx, generated_dir in enumerate(generated_runs):
        for path in sorted((generated_dir / "records").glob("*.json")):
            record = json.loads(path.read_text(encoding="utf-8"))
            if record.get("structural_status") != "accepted" or not record.get("variants"):
                continue
            sid = int(record["source_index"])
            if sid not in sources:
                raise ValueError(f"Generation record has no selected source row: {sid}")
            source_row = sources[sid]
            source_hash = record.get("source_sha256")
            if source_hash and source_row.get("sha256") and str(source_hash).lower() != str(source_row["sha256"]).lower():
                raise ValueError(f"Source hash mismatch for generation record {sid}")
            for cell in CELLS:
                assessment = record.get("semantic_validation", {}).get(cell)
                if not assessment:
                    continue
                reasons = sorted(set(assessment.get("disagreements", [])))
                rows.append({
                    "source_index": sid,
                    "family_key": record["family_key"],
                    "split": record.get("split", source_row.get("split", "unknown")),
                    "cell": cell,
                    "intended_action": LABELS[cell][0],
                    "intended_outcome": LABELS[cell][1],
                    "valid": bool(assessment.get("valid")),
                    "reasons": reasons,
                    "assessment": assessment.get("assessed", {}),
                    "narrative": record["variants"][cell],
                    "source_text": source_row["text"],
                })
    return rows, sources


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    counts = {cell: Counter() for cell in CELLS}
    family_counts = {cell: Counter() for cell in CELLS}
    joint = Counter()
    rejected_family_ids: set[int] = set()
    for row in rows:
        cell = row["cell"]
        counts[cell]["assessments"] += 1
        counts[cell]["semantically_valid"] += int(row["valid"])
        counts[cell]["semantically_rejected"] += int(not row["valid"])
        if not row["valid"]:
            rejected_family_ids.add(row["source_index"])
        joint[(cell, "valid" if row["valid"] else "rejected")] += 1
        for reason in row["reasons"]:
            counts[cell][reason] += 1
            family_counts[cell][reason] += 1

    by_condition = {}
    for cell in CELLS:
        n = counts[cell]["assessments"]
        by_condition[cell] = {
            "denominator_assessments": n,
            "semantically_valid_cells": counts[cell]["semantically_valid"],
            "semantically_rejected_cells": counts[cell]["semantically_rejected"],
            "validator_acceptance_rate": round(counts[cell]["semantically_valid"] / n, 4) if n else None,
            "reason_counts": {k: counts[cell][k] for k in sorted(counts[cell]) if k not in {"assessments", "semantically_valid", "semantically_rejected"}},
            "reason_rates_per_assessed_cell": {
                k: round(counts[cell][k] / n, 4) if n else None
                for k in sorted(counts[cell]) if k not in {"assessments", "semantically_valid", "semantically_rejected"}
            },
        }
    broken = [r for r in rows if "broken_causality" in r["reasons"]]
    flips_coop = [r for r in rows if "action_flip_coop_to_noncoop" in r["reasons"]]
    flips_noncoop = [r for r in rows if "action_flip_noncoop_to_coop" in r["reasons"]]
    return {
        "version": "modal-rejection-condition-audit-v1",
        "interpretation": "Qwen validator judgments; descriptive rates only, not human-verified quality estimates.",
        "structural_accepted_families": len({r["source_index"] for r in rows}),
        "cell_assessments": len(rows),
        "semantically_rejected_families_any_cell": len(rejected_family_ids),
        "by_condition": by_condition,
        "broken_causality": {
            "cell_judgments": len(broken),
            "rates_by_condition": {
                c: {"count": sum(r["cell"] == c for r in broken), "denominator": by_condition[c]["denominator_assessments"],
                    "rate": round(sum(r["cell"] == c for r in broken) / by_condition[c]["denominator_assessments"], 4),
                    "wilson_95_ci": wilson(sum(r["cell"] == c for r in broken), by_condition[c]["denominator_assessments"])}
                for c in CELLS
            },
            "unique_families_any_condition": len({r["source_index"] for r in broken}),
        },
        "action_flip_coop_to_noncoop": {
            "cell_judgments": len(flips_coop), "denominator": sum(by_condition[c]["denominator_assessments"] for c in ("coop_pos", "coop_neg")),
            "rate": round(len(flips_coop) / max(1, sum(by_condition[c]["denominator_assessments"] for c in ("coop_pos", "coop_neg"))), 4),
            "unique_families": len({r["source_index"] for r in flips_coop}),
            "rates_by_condition": {c: by_condition[c]["reason_rates_per_assessed_cell"].get("action_flip_coop_to_noncoop", 0) for c in ("coop_pos", "coop_neg")},
        },
        "action_flip_noncoop_to_coop": {
            "cell_judgments": len(flips_noncoop), "denominator": sum(by_condition[c]["denominator_assessments"] for c in ("noncoop_pos", "noncoop_neg")),
            "rate": round(len(flips_noncoop) / max(1, sum(by_condition[c]["denominator_assessments"] for c in ("noncoop_pos", "noncoop_neg"))), 4),
            "unique_families": len({r["source_index"] for r in flips_noncoop}),
            "rates_by_condition": {c: by_condition[c]["reason_rates_per_assessed_cell"].get("action_flip_noncoop_to_coop", 0) for c in ("noncoop_pos", "noncoop_neg")},
        },
        "condition_validity_cells": {f"{c}:{s}": joint[(c, s)] for c in CELLS for s in ("valid", "rejected")},
    }


def make_blinded_sample(rows: list[dict[str, Any]], n_per_stratum: int, seed: int,
                        excluded_families: set[str] | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rng = random.Random(seed)
    chosen = []
    used_families: set[str] = set(excluded_families or set())
    key = {"version": "validator-human-review-key-v1", "seed": seed, "stratification": "condition x Qwen cell decision", "rows": {}}
    for cell in CELLS:
        for valid in (True, False):
            pool = [r for r in rows if r["cell"] == cell and r["valid"] is valid]
            rng.shuffle(pool)
            taken = 0
            for r in pool:
                if r["family_key"] in used_families:
                    continue
                review_id = hashlib.sha256(f"{seed}:{r['source_index']}:{cell}".encode()).hexdigest()[:16]
                chosen.append({
                    "review_id": review_id,
                    "source_story": r["source_text"],
                    "narrative": r["narrative"],
                    "target_action": r["intended_action"],
                    "target_outcome": r["intended_outcome"],
                    "human_actual_action": "",
                    "human_actual_outcome": "",
                    "human_causal_link": "",
                    "human_coherent": "",
                    "human_moralizing_present": "",
                    "human_evidence": "",
                    "human_decision": "",
                    "human_notes": "",
                })
                key["rows"][review_id] = {
                    "source_index": r["source_index"], "family_key": r["family_key"], "split": r["split"],
                    "cell": cell, "qwen_valid": r["valid"], "qwen_reasons": r["reasons"],
                    "qwen_assessment": r["assessment"],
                }
                used_families.add(r["family_key"])
                taken += 1
                if taken >= n_per_stratum:
                    break
    rng.shuffle(chosen)
    return chosen, key


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--selection", type=Path, required=True, action="append")
    parser.add_argument("--generated", type=Path, required=True, action="append")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--exclude-review-key", type=Path, action="append", default=[])
    parser.add_argument("--review-per-stratum", type=int, default=20)
    parser.add_argument("--seed", type=int, default=20261208)
    args = parser.parse_args()
    rows, _ = load_rows(args.selection, args.generated)
    excluded_families = set()
    for key_path in args.exclude_review_key:
        key = json.loads(key_path.read_text(encoding="utf-8"))
        excluded_families.update(str(row.get("family_key")) for row in key.get("rows", {}).values())
    args.output.mkdir(parents=True, exist_ok=True)
    audit = summarize(rows)
    audit["review_sample"] = {"requested_per_condition_decision_stratum": args.review_per_stratum,
                              "total_sampled_cells": 0, "strata": {}}
    sample, key = make_blinded_sample(rows, args.review_per_stratum, args.seed, excluded_families)
    audit["review_sample"]["total_sampled_cells"] = len(sample)
    for cell in CELLS:
        for status in (True, False):
            label = "valid" if status else "rejected"
            audit["review_sample"]["strata"][f"{cell}:{label}"] = sum(1 for x in sample if key["rows"][x["review_id"]]["cell"] == cell and key["rows"][x["review_id"]]["qwen_valid"] is status)
    (args.output / "rejection_condition_audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with (args.output / "blinded_human_review_sample.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for row in sample:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    (args.output / "human_review_key.json").write_text(json.dumps(key, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"audit": audit, "review_sample": len(sample), "key": str(args.output / 'human_review_key.json')}, indent=2))


if __name__ == "__main__":
    main()
