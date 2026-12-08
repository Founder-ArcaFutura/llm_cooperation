"""Census lexical TinyStories candidates and select a fresh full-cache sample."""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
from collections import Counter
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

from select_and_split import REPO_ROOT, SOCIAL_CUES, narrative_family_key, select_and_split, sha256_text

DEFAULT_SOURCE = REPO_ROOT / "research" / "pretraining_counterfactual_v1" / "outputs" / "semantic_pilot"
DEFAULT_PILOT_INDEX = REPO_ROOT / "research" / "pretraining_counterfactual_v1" / "pilot_artifacts" / "sample_index.jsonl"
ANY_SOCIAL = re.compile(r"\b(share|shared|sharing|help|helped|helping|together|team|friend|friends|race|compete|contest|prize|rival|trust|trusted|promise|promised|trade|borrow|selfish|fair|unfair|cooperate|trick|tricked|stole|steal)\b", re.I)


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _manifest_entries(value: Any):
    """Yield source IDs and family keys anywhere in a manifest structure.

    Walking the full nested structure deliberately includes every split and
    candidate disposition (including generation failures/rejections), rather
    than relying on one particular manifest schema or accepted-only summary.
    """
    if isinstance(value, dict):
        source_id = next((value[k] for k in ("source_index", "source_id", "source_story_id") if k in value), None)
        family_key = next((value[k] for k in ("family_key", "narrative_family_key") if k in value), None)
        if source_id is not None:
            yield "source_id", str(source_id)
            source_hash = value.get("source_sha256", value.get("sha256"))
            if source_hash is not None:
                yield "source_hash", str(source_hash).lower()
        if family_key is not None:
            yield "family_key", str(family_key)
        for child in value.values():
            yield from _manifest_entries(child)
    elif isinstance(value, list):
        for child in value:
            yield from _manifest_entries(child)


def read_exclusion_manifest(path: Path) -> dict[str, Any]:
    """Read JSON/JSONL manifest data and collect IDs/keys across all entries."""
    if path.is_dir():
        raise ValueError(f"Exclusion manifest must be a file, got directory: {path}")
    raw = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".jsonl":
        data: Any = [json.loads(line) for line in raw.splitlines() if line.strip()]
    else:
        data = json.loads(raw)
    ids: set[str] = set()
    families: set[str] = set()
    source_hashes: set[str] = set()
    for kind, value in _manifest_entries(data):
        target = {"source_id": ids, "family_key": families, "source_hash": source_hashes}[kind]
        target.add(value)
    return {
        "path": str(path.resolve()),
        "sha256": file_sha256(path),
        "source_ids": ids,
        "family_keys": families,
        "source_hashes": source_hashes,
    }


def collect_exclusions(paths: list[Path]) -> tuple[set[str], set[str], list[dict[str, Any]]]:
    ids: set[str] = set()
    families: set[str] = set()
    receipts = []
    for path in paths:
        manifest = read_exclusion_manifest(path)
        ids.update(manifest["source_ids"])
        families.update(manifest["family_keys"])
        receipts.append({
            "path": manifest["path"], "sha256": manifest["sha256"],
            "unique_source_ids": len(manifest["source_ids"]),
            "unique_family_keys": len(manifest["family_keys"]),
        })
    return ids, families, receipts


def compare_manifest_disjointness(paths: list[Path]) -> dict[str, Any]:
    """Report pairwise source-ID and narrative-family overlap across manifests."""
    if len(paths) < 2:
        raise ValueError("At least two manifests are required for a disjointness check")
    manifests = [read_exclusion_manifest(path) for path in paths]
    comparisons = []
    for i, left in enumerate(manifests):
        for right in manifests[i + 1:]:
            id_overlap = sorted(left["source_ids"] & right["source_ids"])
            family_overlap = sorted(left["family_keys"] & right["family_keys"])
            source_hash_overlap = sorted(left["source_hashes"] & right["source_hashes"])
            comparisons.append({
                "left": left["path"], "right": right["path"],
                "source_id_overlap_count": len(id_overlap),
                "source_id_overlap_examples": id_overlap[:20],
                "family_key_overlap_count": len(family_overlap),
                "family_key_overlap_examples": family_overlap[:20],
                "source_hash_overlap_count": len(source_hash_overlap),
                "source_hash_overlap_examples": source_hash_overlap[:20],
                "disjoint": not id_overlap and not family_overlap and not source_hash_overlap,
            })
    return {"manifests": [{"path": m["path"], "sha256": m["sha256"]} for m in manifests],
            "pairwise": comparisons, "disjoint": all(row["disjoint"] for row in comparisons)}


def census_and_select(
    source_dir: Path, pilot_index: Path, out_dir: Path, n_social: int, seed: int,
    exclude_manifests: list[Path] | None = None,
) -> dict[str, Any]:
    shards = sorted(source_dir.glob("train-*.parquet"))
    if len(shards) != 4:
        raise FileNotFoundError(f"Expected four cached TinyStories shards, found {len(shards)}")
    seen_ids = set()
    with pilot_index.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                seen_ids.add(int(json.loads(line)["source_index"]))

    excluded_ids, excluded_families, exclusion_receipts = collect_exclusions(exclude_manifests or [])

    all_social_ids: set[int] = set()
    all_family_keys: set[str] = set()
    cue_counts: Counter[str] = Counter()
    fresh_rows: list[dict[str, Any]] = []
    fresh_candidates_seen = 0
    fresh_rng = random.Random(seed ^ 0x5A17)
    reservoir_size = max(256, n_social * 8)
    row_offset = 0
    shard_receipts = []
    for shard in shards:
        pf = pq.ParquetFile(shard)
        shard_start = row_offset
        for batch in pf.iter_batches(columns=["text"], batch_size=8192):
            for text in batch.column(0).to_pylist():
                sid = row_offset
                row_offset += 1
                word_count = len(re.findall(r"\b\w+\b", text))
                if not 30 <= word_count <= 450:
                    continue
                features = [name for name, pattern in SOCIAL_CUES.items() if pattern.search(text)]
                if not features:
                    continue
                fam_key = narrative_family_key(text, sid)
                all_social_ids.add(sid)
                all_family_keys.add(fam_key)
                cue_counts.update(features)
                if sid not in seen_ids and str(sid) not in excluded_ids and fam_key not in excluded_families:
                    candidate = {
                        "source_index": sid, "text": text, "sha256": sha256_text(text),
                        "source_shard": shard.name, "candidate_features": features,
                        "family_key": fam_key, "word_count": word_count,
                    }
                    fresh_candidates_seen += 1
                    if len(fresh_rows) < reservoir_size:
                        fresh_rows.append(candidate)
                    else:
                        replace = fresh_rng.randrange(fresh_candidates_seen)
                        if replace < reservoir_size:
                            fresh_rows[replace] = candidate
        shard_receipts.append({
            "name": shard.name, "rows": pf.metadata.num_rows,
            "source_index_start": shard_start, "sha256": file_sha256(shard),
        })
        print(f"Scanned {shard.name}: {row_offset} source rows", flush=True)

    if row_offset != sum(item["rows"] for item in shard_receipts):
        raise RuntimeError("Sequential source_index reconstruction did not match parquet row counts")
    selection = select_and_split(fresh_rows, n_social=n_social, n_neutral=0, seed=seed)
    selection["source_sample_sha256"] = None
    selection["source_index_sha256"] = file_sha256(pilot_index)
    selection["source_dataset"] = "roneneldan/TinyStories@f54c09fd23315a6f9c86f9dc80f725de7d8f9c64"
    selection["full_cache_row_count"] = row_offset
    selection["full_cache_candidate_count"] = len(all_social_ids)
    selection["full_cache_candidate_family_count"] = len(all_family_keys)
    selection["full_cache_candidate_counts_by_cue"] = dict(cue_counts)
    selection["fresh_draw_excluded_pilot_sample_ids"] = len(seen_ids)
    selection["exclusion_manifests"] = exclusion_receipts
    selection["exclusion_manifest_source_id_count_union"] = len(excluded_ids)
    selection["exclusion_manifest_family_key_count_union"] = len(excluded_families)
    selection["fresh_draw_excluded_manifest_source_ids"] = sum(
        1 for sid in all_social_ids if str(sid) in excluded_ids
    )
    selection["fresh_draw_excluded_manifest_family_keys"] = sum(
        1 for key in all_family_keys if key in excluded_families
    )
    selection["fresh_lexical_candidates_seen"] = fresh_candidates_seen
    selection["shards"] = shard_receipts
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "selection_manifest.json").write_text(json.dumps(selection, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report = {
        "source_dataset": selection["source_dataset"], "full_cache_row_count": row_offset,
        "eligible_lexical_candidates": len(all_social_ids),
        "eligible_narrative_family_keys": len(all_family_keys),
        "eligible_candidate_features": dict(cue_counts),
        "fresh_sample_excluded_existing_pilot_ids": len(seen_ids),
        "exclusion_manifests": exclusion_receipts,
        "exclusion_manifest_source_id_count_union": len(excluded_ids),
        "exclusion_manifest_family_key_count_union": len(excluded_families),
        "fresh_draw_excluded_manifest_source_ids": selection["fresh_draw_excluded_manifest_source_ids"],
        "fresh_draw_excluded_manifest_family_keys": selection["fresh_draw_excluded_manifest_family_keys"],
        "fresh_lexical_candidates_seen": fresh_candidates_seen,
        "fresh_sample_selected": n_social,
        "fresh_sample_ids": [int(row["source_index"]) for split in selection["social"].values() for row in split],
        "shards": shard_receipts,
    }
    (out_dir / "candidate_census.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--source-dir", type=Path, default=DEFAULT_SOURCE)
    p.add_argument("--pilot-index", type=Path, default=DEFAULT_PILOT_INDEX)
    p.add_argument("--output", type=Path)
    p.add_argument("--n-social", type=int, default=32)
    p.add_argument("--seed", type=int, default=20261206)
    p.add_argument("--exclude-manifest", type=Path, action="append", default=[],
                   help="Manifest whose source IDs and narrative family keys must be excluded; repeatable.")
    p.add_argument("--verify-disjoint", action="store_true",
                   help="Compare the supplied --exclude-manifest files pairwise and exit nonzero on overlap.")
    args = p.parse_args()
    if args.verify_disjoint:
        try:
            result = compare_manifest_disjointness(args.exclude_manifest)
        except ValueError as exc:
            p.error(str(exc))
        print(json.dumps(result, indent=2))
        if not result["disjoint"]:
            raise SystemExit(1)
        return
    if args.output is None:
        p.error("--output is required unless --verify-disjoint is used")
    result = census_and_select(args.source_dir, args.pilot_index, args.output, args.n_social, args.seed,
                               exclude_manifests=args.exclude_manifest)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
