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


def census_and_select(source_dir: Path, pilot_index: Path, out_dir: Path, n_social: int, seed: int) -> dict[str, Any]:
    shards = sorted(source_dir.glob("train-*.parquet"))
    if len(shards) != 4:
        raise FileNotFoundError(f"Expected four cached TinyStories shards, found {len(shards)}")
    seen_ids = set()
    with pilot_index.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                seen_ids.add(int(json.loads(line)["source_index"]))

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
                if sid not in seen_ids:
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
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--n-social", type=int, default=32)
    p.add_argument("--seed", type=int, default=20261206)
    args = p.parse_args()
    print(json.dumps(census_and_select(args.source_dir, args.pilot_index, args.output, args.n_social, args.seed), indent=2))


if __name__ == "__main__":
    main()
