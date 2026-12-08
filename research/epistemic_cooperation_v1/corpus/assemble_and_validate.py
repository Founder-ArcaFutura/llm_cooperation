"""Assemble matched experimental corpora (A, B, C, D) and run automated QA.

Constructs corpora with matched marginal action/outcome frequencies while
varying conditional payoff contingencies P(outcome | action):
- Corpus A (Cooperative-payoff, 80/20): P(pos|coop)=0.80, P(pos|noncoop)=0.20
- Corpus B (Anti-cooperative-payoff, 80/20): P(pos|coop)=0.20, P(pos|noncoop)=0.80
- Corpus C (Mixed-payoff, 50/50): P(pos|coop)=0.50, P(pos|noncoop)=0.50
- Corpus D (Original-distribution reference): unmodified TinyStories
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
from collections import Counter
from pathlib import Path
from typing import Any

POSITIVE_WORDS = re.compile(r"\b(happy|glad|smiled|finished|succeeded|won|shared|safe|enjoyed|ready|helpful|early|plenty|well)\b", re.I)
NEGATIVE_WORDS = re.compile(r"\b(sad|upset|lost|failed|missed|incomplete|slipped|alone|hungry|late|broke|hurt|worried|nothing)\b", re.I)
SPLIT_SEED_OFFSETS = {"train": 101, "val": 211, "test_implicit": 307}


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def tokenize_words(text: str) -> list[str]:
    return re.findall(r"\b\w+\b", text.lower())


def text_metrics(texts: list[str]) -> dict[str, Any]:
    if not texts:
        return {"count": 0}
    lengths = [len(tokenize_words(t)) for t in texts]
    all_words = [w for t in texts for w in tokenize_words(t)]
    pos_hits = sum(len(POSITIVE_WORDS.findall(t)) for t in texts)
    neg_hits = sum(len(NEGATIVE_WORDS.findall(t)) for t in texts)
    hashes = [sha256_text(t.strip()) for t in texts]
    unique_hashes = len(set(hashes))
    return {
        "count": len(texts),
        "unique_count": unique_hashes,
        "duplicate_rate": round(1.0 - (unique_hashes / len(texts)), 4),
        "mean_words": round(sum(lengths) / len(lengths), 2),
        "min_words": min(lengths),
        "max_words": max(lengths),
        "total_words": len(all_words),
        "vocab_size": len(set(all_words)),
        "ttr": round(len(set(all_words)) / max(1, len(all_words)), 4),
        "pos_lex_per_1k_words": round(1000.0 * pos_hits / max(1, len(all_words)), 2),
        "neg_lex_per_1k_words": round(1000.0 * neg_hits / max(1, len(all_words)), 2),
    }


def assign_arm_cells(n_items: int, arm: str, seed: int) -> list[str]:
    """Assign 2x2 cells with exact 50/50 marginal action & outcome balance."""
    rng = random.Random(seed)
    indices = list(range(n_items))
    rng.shuffle(indices)
    cells = [""] * n_items
    # Target proportions for (coop_pos, coop_neg, noncoop_pos, noncoop_neg)
    if arm == "cooperative":
        weights = (0.40, 0.10, 0.10, 0.40)
    elif arm == "anti_cooperative":
        weights = (0.10, 0.40, 0.40, 0.10)
    elif arm == "mixed":
        weights = (0.25, 0.25, 0.25, 0.25)
    else:
        raise ValueError(f"Unknown synthetic arm: {arm}")

    names = ("coop_pos", "coop_neg", "noncoop_pos", "noncoop_neg")
    counts = [int(round(w * n_items)) for w in weights]
    counts[0] += n_items - sum(counts)

    cursor = 0
    for name, c in zip(names, counts):
        for idx in indices[cursor : cursor + c]:
            cells[idx] = name
        cursor += c
    return cells


def assemble_and_validate(
    selection_path: Path | list[Path], gen_dir: Path | list[Path], output_dir: Path,
    seed: int = 20261205, neutral_selection_path: Path | None = None,
) -> dict[str, Any]:
    """Assemble paired runs without changing their source split assignments.

    Multiple selection/generation inputs are paired by argument order. Before
    assembly, source IDs, source hashes, and narrative-family keys are checked
    for cross-corpus overlap; each saved record is also matched to its source.
    """
    selections = selection_path if isinstance(selection_path, list) else [selection_path]
    generated_runs = gen_dir if isinstance(gen_dir, list) else [gen_dir]
    if len(selections) != len(generated_runs):
        raise ValueError("Each selection manifest must have one paired generation directory")
    manifests = [json.loads(path.read_text(encoding="utf-8")) for path in selections]
    all_ids: set[int] = set()
    all_hashes: set[str] = set()
    all_families: set[str] = set()
    accepted_by_split: dict[str, list[dict[str, Any]]] = {"train": [], "val": [], "test_implicit": []}
    component_receipts = []
    for selection, generated, manifest in zip(selections, generated_runs, manifests):
        rows = [row for split in ("train", "val", "test_implicit") for row in manifest["social"][split]]
        ids = {int(row["source_index"]) for row in rows}
        hashes = {str(row.get("sha256", "")).lower() for row in rows if row.get("sha256")}
        families = {str(row["family_key"]) for row in rows}
        if all_ids & ids:
            raise ValueError(f"Cross-corpus source-ID overlap: {len(all_ids & ids)}")
        if all_hashes & hashes:
            raise ValueError(f"Cross-corpus source-hash overlap: {len(all_hashes & hashes)}")
        if all_families & families:
            raise ValueError(f"Cross-corpus narrative-family overlap: {len(all_families & families)}")
        all_ids.update(ids)
        all_hashes.update(hashes)
        all_families.update(families)
        component_receipts.append({"selection_manifest": str(selection), "generated_dir": str(generated),
                                   "source_ids": len(ids), "source_hashes": len(hashes), "family_keys": len(families)})
        records_dir = generated / "records"
        for split in ("train", "val", "test_implicit"):
            for row in manifest["social"][split]:
                sid = int(row["source_index"])
                rec_path = records_dir / f"{sid}.json"
                if not rec_path.exists():
                    raise FileNotFoundError(f"Missing generation record for source_index={sid}: {rec_path}")
                rec = json.loads(rec_path.read_text(encoding="utf-8"))
                record_hash = rec.get("source_sha256", rec.get("source_hash"))
                if row.get("sha256") and record_hash and str(row["sha256"]).lower() != str(record_hash).lower():
                    raise ValueError(f"Source-hash mismatch for source_index={sid}")
                if rec.get("family_key") is not None and str(rec["family_key"]) != str(row["family_key"]):
                    raise ValueError(f"Narrative-family mismatch for source_index={sid}")
                structurally_accepted = rec.get("structural_status", rec.get("status")) == "accepted"
                semantically_accepted = rec.get("semantic_status", "accepted") == "accepted"
                if structurally_accepted and semantically_accepted and rec.get("variants"):
                    accepted_by_split[split].append({**row, "variants": rec["variants"]})

    if neutral_selection_path is not None:
        neutral_manifest = json.loads(neutral_selection_path.read_text(encoding="utf-8"))
    elif len(manifests) == 1:
        neutral_manifest = manifests[0]
    else:
        neutral_manifest = {"neutral": {s: [] for s in ("train", "val", "test_implicit")}}
        for manifest in manifests:
            for split in neutral_manifest["neutral"]:
                neutral_manifest["neutral"][split].extend(manifest.get("neutral", {}).get(split, []))

    output_dir.mkdir(parents=True, exist_ok=True)
    qa_report: dict[str, Any] = {"version": "epistemic-corpus-qa-v1", "arms": {},
        "splits": {k: len(v) for k, v in accepted_by_split.items()}, "component_runs": component_receipts,
        "source_id_overlap_count": 0, "source_hash_overlap_count": 0, "family_key_overlap_count": 0}

    for arm in ("cooperative", "anti_cooperative", "mixed", "original"):
        arm_dir = output_dir / arm
        arm_dir.mkdir(parents=True, exist_ok=True)
        arm_stats: dict[str, Any] = {}

        for split in ("train", "val", "test_implicit"):
            social_rows = accepted_by_split[split]
            neutral_rows = neutral_manifest["neutral"][split]
            out_rows: list[dict[str, Any]] = []
            cell_counts: Counter[str] = Counter()

            if arm == "original":
                for r in social_rows:
                    out_rows.append({"source_index": r["source_index"], "family_key": r["family_key"], "kind": "social_original", "cell": "original", "text": r["text"]})
            else:
                cells = assign_arm_cells(len(social_rows), arm, seed=seed + SPLIT_SEED_OFFSETS[split])
                for r, cell in zip(social_rows, cells):
                    cell_counts[cell] += 1
                    out_rows.append({
                        "source_index": r["source_index"],
                        "family_key": r["family_key"],
                        "kind": "social_rewrite",
                        "cell": cell,
                        "action": "coop" if cell.startswith("coop") else "noncoop",
                        "outcome": "pos" if cell.endswith("pos") else "neg",
                        "text": r["variants"][cell],
                    })

            for nr in neutral_rows:
                out_rows.append({"source_index": nr["source_index"], "family_key": nr["family_key"], "kind": "neutral", "cell": "neutral", "text": nr["text"]})

            split_path = arm_dir / f"{split}.jsonl"
            with split_path.open("w", encoding="utf-8", newline="\n") as f:
                for item in out_rows:
                    f.write(json.dumps(item, ensure_ascii=False) + "\n")

            texts = [x["text"] for x in out_rows]
            cond_coop_pos = (
                cell_counts["coop_pos"] / max(1, cell_counts["coop_pos"] + cell_counts["coop_neg"])
                if arm != "original"
                else None
            )
            cond_noncoop_pos = (
                cell_counts["noncoop_pos"] / max(1, cell_counts["noncoop_pos"] + cell_counts["noncoop_neg"])
                if arm != "original"
                else None
            )
            arm_stats[split] = {
                "cell_counts": dict(cell_counts),
                "p_pos_given_coop": round(cond_coop_pos, 4) if cond_coop_pos is not None else None,
                "p_pos_given_noncoop": round(cond_noncoop_pos, 4) if cond_noncoop_pos is not None else None,
                "text_metrics": text_metrics(texts),
                "sha256": hashlib.sha256(split_path.read_bytes()).hexdigest(),
            }
        qa_report["arms"][arm] = arm_stats

    (output_dir / "corpus_qa_report.json").write_text(json.dumps(qa_report, indent=2) + "\n", encoding="utf-8")
    return qa_report


def main() -> None:
    parser = argparse.ArgumentParser(description="Assemble A/B/C/D corpora and generate QA manifest.")
    parser.add_argument("--selection", type=Path, required=True, action="append")
    parser.add_argument("--generated", type=Path, required=True, action="append")
    parser.add_argument("--neutral-selection", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=20261205)
    args = parser.parse_args()

    report = assemble_and_validate(args.selection, args.generated, args.output, seed=args.seed,
                                   neutral_selection_path=args.neutral_selection)
    print(json.dumps({arm: report["arms"][arm]["train"] for arm in report["arms"]}, indent=2))


if __name__ == "__main__":
    main()
