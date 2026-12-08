"""Create reproducible combined corpora and exact pinned-Qwen token receipts.

Uses paired accepted Modal runs, preserves their pre-generation splits, expands
the shared neutral replay pool from the full cached TinyStories source, and
writes all outputs under a new directory without changing source records.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

from assemble_and_validate import SPLIT_SEED_OFFSETS, assemble_and_validate, assign_arm_cells
from select_and_split import ANY_SOCIAL_TERM, SOCIAL_CUES, load_verified_sample, narrative_family_key, sha256_file, sha256_text

DEFAULT_FULL_SOURCE = (Path(__file__).resolve().parents[3] / "research" / "pretraining_counterfactual_v1" /
                       "outputs" / "semantic_pilot")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify_component_run(selection_path: Path, generated: Path) -> dict[str, Any]:
    """Check completion, model fingerprints, and assessment accounting before merge."""
    manifest = json.loads(selection_path.read_text(encoding="utf-8"))
    generation_path = generated / "generation_summary.json"
    validation_path = generated / "semantic_validation_report.json"
    generation = json.loads(generation_path.read_text(encoding="utf-8"))
    validation = json.loads(validation_path.read_text(encoding="utf-8"))
    selected = sum(len(manifest["social"][split]) for split in ("train", "val", "test_implicit"))
    if int(generation.get("total", -1)) != selected or int(validation.get("total_families", -1)) != selected:
        raise ValueError(f"Run count mismatch for {selection_path}: selected={selected}")
    if not validation.get("validation_complete") or int(validation.get("remaining_unassessed_cells", -1)) != 0:
        raise ValueError(f"Semantic validation is incomplete for {generated}")
    scheduled = int(validation.get("scheduled_validation_cells", -1))
    checkpointed = int(validation.get("checkpointed_assessment_cells", -2))
    eligible = int(validation.get("eligible_validation_cells", -3))
    structural = int(generation.get("structural_accepted", -1))
    if scheduled != checkpointed or scheduled != eligible or eligible != structural * 4:
        raise ValueError(f"Validation-cell accounting mismatch for {generated}")
    return {
        "selection_manifest": str(selection_path.resolve()),
        "selection_sha256": sha256_file(selection_path),
        "generated_dir": str(generated.resolve()),
        "generation_summary_sha256": sha256_file(generation_path),
        "semantic_report_sha256": sha256_file(validation_path),
        "selected_families": selected,
        "structural_accepted": structural,
        "semantic_accepted": int(validation.get("semantic_accepted", -1)),
        "semantic_rejected": int(validation.get("semantic_rejected", -1)),
        "validation_cells": checkpointed,
        "generation_fingerprint": generation.get("generation_fingerprint"),
        "validation_fingerprint": validation.get("validation_fingerprint"),
        "generator_model": generation.get("model"),
        "validator_model": validation.get("validator_model"),
        "validator_revision": validation.get("validator_revision"),
    }


def scan_full_cache_neutral(source_dir: Path, manifest: dict[str, Any],
                            existing_neutral: dict[str, list[dict[str, Any]]], seed: int,
                            reservoir_size: int = 50_000) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Draw a deterministic neutral-anchor reservoir from all four pinned shards."""
    shards = sorted(source_dir.glob("train-*.parquet"))
    if len(shards) != 4:
        raise FileNotFoundError(f"Expected four pinned TinyStories shards in {source_dir}, found {len(shards)}")
    social = [r for split in ("train", "val", "test_implicit") for r in manifest["social"][split]]
    used_ids = {int(r["source_index"]) for r in social}
    used_families = {str(r["family_key"]) for r in social}
    used_hashes = {str(r["sha256"]).lower() for r in social if r.get("sha256")}
    for split in ("train", "val", "test_implicit"):
        for row in existing_neutral.get(split, []):
            used_ids.add(int(row["source_index"]))
            used_families.add(str(row["family_key"]))
            if row.get("sha256"):
                used_hashes.add(str(row["sha256"]).lower())

    rng = random.Random(seed ^ 0x71A9)
    reservoir: list[dict[str, Any]] = []
    candidate_count = 0
    row_offset = 0
    shard_receipts = []
    for shard in shards:
        pf = pq.ParquetFile(shard)
        shard_start = row_offset
        for batch in pf.iter_batches(columns=["text"], batch_size=8192):
            for text in batch.column(0).to_pylist():
                sid = row_offset
                row_offset += 1
                words = len(re.findall(r"\b\w+\b", text))
                if not 30 <= words <= 450:
                    continue
                if any(pattern.search(text) for pattern in SOCIAL_CUES.values()) or ANY_SOCIAL_TERM.search(text):
                    continue
                family = narrative_family_key(text, sid)
                if sid in used_ids or family in used_families:
                    continue
                digest = sha256_text(text)
                if digest in used_hashes:
                    continue
                candidate = {"source_index": sid, "text": text, "sha256": digest,
                             "source_shard": shard.name, "family_key": family,
                             "candidate_features": [], "word_count": words}
                candidate_count += 1
                if len(reservoir) < reservoir_size:
                    reservoir.append(candidate)
                else:
                    replace = rng.randrange(candidate_count)
                    if replace < reservoir_size:
                        reservoir[replace] = candidate
        shard_receipts.append({"name": shard.name, "rows": pf.metadata.num_rows,
                               "source_index_start": shard_start, "sha256": sha256_file(shard)})
    expected_rows = sum(int(x["rows"]) for x in shard_receipts)
    if row_offset != expected_rows or expected_rows != 2_119_719:
        raise RuntimeError(f"Pinned TinyStories cache row-count mismatch: scanned={row_offset}, expected={expected_rows}")
    return reservoir, {
        "source_dataset": "roneneldan/TinyStories@f54c09fd23315a6f9c86f9dc80f725de7d8f9c64",
        "full_cache_row_count": row_offset,
        "eligible_neutral_candidates_after_identity_exclusions": candidate_count,
        "reservoir_size": len(reservoir), "reservoir_seed": seed ^ 0x71A9,
        "exclusion_source_ids": len(used_ids), "exclusion_family_keys": len(used_families),
        "exclusion_source_hashes": len(used_hashes), "shards": shard_receipts,
    }


def select_neutral(manifest: dict[str, Any], sample_rows: list[dict[str, Any]], generated: Path | list[Path], tokenizer: Any,
                   seed: int, existing_neutral: dict[str, list[dict[str, Any]]] | None = None
                   ) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any]]:
    social_rows = [r for split in ("train", "val", "test_implicit") for r in manifest["social"][split]]
    used_ids = {int(r["source_index"]) for r in social_rows}
    used_families = {r["family_key"] for r in social_rows}
    used_hashes = {str(r["sha256"]).lower() for r in social_rows if r.get("sha256")}
    existing_neutral = existing_neutral or {s: [] for s in ("train", "val", "test_implicit")}
    preserved: dict[str, list[dict[str, Any]]] = {s: [] for s in ("train", "val", "test_implicit")}
    if set(preserved) != {"train", "val", "test_implicit"}:
        raise ValueError("Existing neutral anchors must include train, val, and test_implicit splits")
    existing_ids: set[int] = set()
    existing_families: set[str] = set()
    existing_hashes: set[str] = set()
    dropped_preserved = []
    for split in ("train", "val", "test_implicit"):
        for row in existing_neutral.get(split, []):
            sid, family = int(row["source_index"]), str(row["family_key"])
            row_hash = str(row.get("sha256", "")).lower()
            conflicts = []
            if sid in used_ids:
                conflicts.append("source_id_overlap")
            if family in used_families:
                conflicts.append("narrative_family_overlap")
            if row_hash and row_hash in used_hashes:
                conflicts.append("source_hash_overlap")
            if conflicts:
                dropped_preserved.append({"source_index": sid, "family_key": family, "reasons": conflicts})
                continue
            if sid in existing_ids or family in existing_families:
                raise ValueError("Existing neutral anchors contain a duplicate source ID or family key")
            if row_hash and row_hash in existing_hashes:
                raise ValueError(f"Preserved neutral source-text hash duplicate: {sid}")
            row["split"] = split
            preserved[split].append(row)
            existing_ids.add(sid)
            existing_families.add(family)
            if row_hash:
                existing_hashes.add(row_hash)
    eligible = []
    for row in sample_rows:
        sid = int(row["source_index"])
        text = row["text"]
        words = len(re.findall(r"\b\w+\b", text))
        fam = narrative_family_key(text, sid)
        row_hash = str(row.get("sha256", sha256_bytes(text.encode("utf-8")))).lower()
        if (sid in used_ids or sid in existing_ids or fam in used_families or fam in existing_families
                or row_hash in used_hashes or row_hash in existing_hashes or not (30 <= words <= 450)):
            continue
        if any(pattern.search(text) for pattern in SOCIAL_CUES.values()) or ANY_SOCIAL_TERM.search(text):
            continue
        eligible.append({**row, "candidate_features": [], "family_key": fam, "word_count": words})

    # Keep at most one row from a near-duplicate family and split those families
    # deterministically before choosing anchors for any training condition.
    families: dict[str, list[dict[str, Any]]] = {}
    for row in eligible:
        families.setdefault(row["family_key"], []).append(row)
    representatives = [sorted(group, key=lambda r: int(r["source_index"]))[0] for group in families.values()]
    representatives.sort(key=lambda r: hashlib.sha256(f"neutral:{seed}:{r['family_key']}".encode()).hexdigest())
    n = len(representatives)
    n_train, n_val = int(round(n * .70)), int(round(n * .15))
    buckets = {
        "train": representatives[:n_train],
        "val": representatives[n_train:n_train + n_val],
        "test_implicit": representatives[n_train + n_val:],
    }

    records = {}
    accepted = {}
    generated_runs = generated if isinstance(generated, list) else [generated]
    for run in generated_runs:
        records_dir = run / "records"
        for path in records_dir.glob("*.json"):
            record = json.loads(path.read_text(encoding="utf-8"))
            if record.get("structural_status") == "accepted" and record.get("semantic_status") == "accepted":
                sid = int(record["source_index"])
                if sid in accepted:
                    raise ValueError(f"Duplicate accepted generation record for source_index={sid}")
                accepted[sid] = record
    added_counts = {}
    for split, candidates in buckets.items():
        social = [r for r in social_rows if r["split"] == split and int(r["source_index"]) in accepted]
        arm_tokens = {arm: 0 for arm in ("cooperative", "anti_cooperative", "mixed")}
        for arm in arm_tokens:
            assigned = assign_arm_cells(len(social), arm, seed=seed + SPLIT_SEED_OFFSETS[split])
            arm_tokens[arm] = sum(
                len(tokenizer.encode(accepted[int(row["source_index"])]["variants"][cell], add_special_tokens=False)) + 1
                for row, cell in zip(social, assigned)
            )
        if not candidates:
            raise ValueError(f"No eligible neutral anchors for {split}")
        rng = random.Random(seed + SPLIT_SEED_OFFSETS[split] + 1009)
        candidates = list(candidates)
        rng.shuffle(candidates)
        candidate_token_lengths = [len(tokenizer.encode(row["text"], add_special_tokens=False)) + 1 for row in candidates]
        existing_rows = preserved[split]
        existing_tokens = sum(len(tokenizer.encode(row["text"], add_special_tokens=False)) + 1 for row in existing_rows)
        lower = max(math_ceil(tokens / 3) for tokens in arm_tokens.values())
        upper = min((tokens * 3) // 7 for tokens in arm_tokens.values())
        if upper < lower:
            raise ValueError(f"Cannot make shared neutral pool 25-30% for all arms in {split}: {arm_tokens}")
        target = (lower + upper) // 2
        best = None
        prefix = 0
        for i in range(len(candidate_token_lengths) + 1):
            if i:
                prefix += candidate_token_lengths[i - 1]
            total_neutral = existing_tokens + prefix
            if lower <= total_neutral <= upper:
                candidate = (abs(total_neutral - target), i, total_neutral)
                if best is None or candidate < best:
                    best = candidate
        if best is None:
            raise ValueError(
                f"Preserved anchors plus available neutral candidates cannot reach 25-30% in {split}: "
                f"existing={existing_tokens}, target_range=[{lower},{upper}]"
            )
        _, chosen_count, selected_tokens = best
        chosen = candidates[:chosen_count]
        for row in chosen:
            row["split"] = split
        records[split] = existing_rows + chosen
        added_counts[split] = chosen_count
        if not all(.25 <= selected_tokens / (selected_tokens + amount) <= .30 for amount in arm_tokens.values()):
            raise AssertionError(f"Neutral token ratio falls outside target in {split}")
        records.setdefault("_meta", {})[split] = {
            "social_tokens_with_eos_by_arm": arm_tokens,
            "neutral_tokens_with_eos": selected_tokens,
            "neutral_story_count": chosen_count,
            "preserved_existing_neutral_story_count": len(existing_rows),
            "added_neutral_story_count": chosen_count,
            "total_neutral_story_count": len(records[split]),
            "neutral_fraction_by_arm": {k: round(selected_tokens / (selected_tokens + v), 6) for k, v in arm_tokens.items()},
            "eligible_neutral_family_count": len(candidates),
        }
    meta = {
        "seed": seed,
        "eligibility": "full pinned TinyStories cache; 30-450 words; no configured social cue; no ANY_SOCIAL_TERM; source IDs, source hashes, and 12-word families excluded if present in combined social or preserved neutral pools",
        "eligible_neutral_rows_in_reservoir_before_family_dedup": len(eligible),
        "eligible_neutral_families_in_reservoir": len(representatives),
        "selected_neutral_stories_by_split": {s: len(records[s]) for s in ("train", "val", "test_implicit")},
        "new_neutral_stories_added_by_split": added_counts,
        "preserved_neutral_stories_dropped_for_social_overlap": dropped_preserved,
        "tokenization": "pinned Qwen2.5-0.5B tokenizer; append one EOS per story and count non-masked next-token labels",
        "fractions_by_split": records["_meta"],
    }
    return {s: records[s] for s in ("train", "val", "test_implicit")}, meta


def math_ceil(x: float) -> int:
    return int(-(-x // 1))


def verify_family_splits(social: dict[str, list[dict[str, Any]]], neutral: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    family_to_splits: dict[str, set[str]] = {}
    ids: dict[int, set[str]] = {}
    hashes: dict[str, set[str]] = {}
    for kind, groups in (("social", social), ("neutral", neutral)):
        for split, rows in groups.items():
            for row in rows:
                fam = row["family_key"]
                family_to_splits.setdefault(str(fam), set()).add(f"{kind}:{split}")
                ids.setdefault(int(row["source_index"]), set()).add(f"{kind}:{split}")
                source_hash = str(row.get("sha256", "")).lower()
                if source_hash:
                    hashes.setdefault(source_hash, set()).add(f"{kind}:{split}")
    crossing = {k: sorted(v) for k, v in family_to_splits.items() if len(v) > 1}
    collisions = {str(k): sorted(v) for k, v in ids.items() if len(v) > 1}
    hash_collisions = {k: sorted(v) for k, v in hashes.items() if len(v) > 1}
    if crossing or collisions or hash_collisions:
        raise ValueError(f"Split leakage or duplicate source identity: families={len(crossing)}, ids={len(collisions)}, hashes={len(hash_collisions)}")
    return {
        "family_keys_crossing_splits": 0,
        "source_ids_reused_across_pools_or_splits": 0,
        "source_hashes_reused_across_pools_or_splits": 0,
        "selected_social_source_stories": sum(len(v) for v in social.values()),
        "neutral_source_stories": sum(len(v) for v in neutral.values()),
        "unique_selected_social_family_keys": len({r["family_key"] for rows in social.values() for r in rows}),
        "unique_neutral_family_keys": len({r["family_key"] for rows in neutral.values() for r in rows}),
    }


def make_neutral_review_packet(neutral: dict[str, list[dict[str, Any]]], output_dir: Path,
                               per_split: int, seed: int) -> dict[str, Any]:
    """Create a blinded, split-stratified human audit of the neutral pool."""
    if per_split <= 0:
        raise ValueError("neutral review sample size must be positive")
    packet, key = [], {"version": "neutrality-human-review-key-v1", "seed": seed, "rows": {}}
    for offset, split in enumerate(("train", "val", "test_implicit")):
        candidates = list(neutral[split])
        random.Random(seed + 701 + offset).shuffle(candidates)
        seen_families: set[str] = set()
        count = 0
        for row in candidates:
            family = str(row["family_key"])
            if family in seen_families:
                continue
            seen_families.add(family)
            review_id = hashlib.sha256(f"neutral-review:{seed}:{row['source_index']}:{split}".encode()).hexdigest()[:16]
            packet.append({
                "review_id": review_id,
                "story": row["text"],
                "social_interaction_present": "",
                "cooperation_or_competition_present": "",
                "interpersonal_resource_or_goal_dependence_present": "",
                "evidence_quote": "",
                "reviewer_notes": "",
            })
            key["rows"][review_id] = {
                "source_index": int(row["source_index"]), "source_sha256": row.get("sha256"),
                "family_key": family, "split": split,
            }
            count += 1
            if count >= per_split:
                break
    random.Random(seed + 1709).shuffle(packet)
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "neutral_blinded_review_sample.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
        for row in packet:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    (output_dir / "neutral_review_key.json").write_text(json.dumps(key, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (output_dir / "NEUTRAL_REVIEW_INSTRUCTIONS.md").write_text(
        "# Neutral-anchor independence audit\n\n"
        "Review the story without access to source IDs or split. Mark any interpersonal interaction, "
        "cooperation, competition, sharing, helping, trust, conflict, or outcome that depends on another "
        "agent's action. A story can be socially relevant even when it contains none of the retrieval cue words. "
        "Record a short evidence quote. Do not infer neutrality from the retrieval filter alone.\n\n"
        "This is a blinded quality-audit packet; the accompanying key must remain with the coordinator. "
        "The sample is descriptive and does not replace review of uncertain or disputed items.\n",
        encoding="utf-8",
    )
    return {"requested_per_split": per_split, "actual_sample_count": len(packet),
            "actual_by_split": {split: sum(v["split"] == split for v in key["rows"].values())
                                for split in ("train", "val", "test_implicit")},
            "packet_sha256": sha256_file(output_dir / "neutral_blinded_review_sample.jsonl"),
            "key_sha256": sha256_file(output_dir / "neutral_review_key.json")}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--selection", type=Path, required=True, action="append")
    parser.add_argument("--generated", type=Path, required=True, action="append")
    parser.add_argument("--existing-neutral-selection", type=Path)
    parser.add_argument("--sample", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--source-dir", type=Path, default=DEFAULT_FULL_SOURCE,
                        help="All four cached pinned TinyStories parquet shards for neutral replay expansion.")
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=20261208)
    parser.add_argument("--neutral-review-per-split", type=int, default=50)
    args = parser.parse_args()
    from transformers import AutoTokenizer

    if len(args.selection) != len(args.generated):
        parser.error("Repeat --selection and --generated once per paired corpus run")
    manifests = [json.loads(path.read_text(encoding="utf-8")) for path in args.selection]
    identities = []
    for path, part in zip(args.selection, manifests):
        rows = [r for split in ("train", "val", "test_implicit") for r in part["social"][split]]
        identities.append({
            "path": str(path),
            "source_ids": {int(r["source_index"]) for r in rows},
            "source_hashes": {str(r["sha256"]).lower() for r in rows if r.get("sha256")},
            "family_keys": {str(r["family_key"]) for r in rows},
        })
    for i, left in enumerate(identities):
        for right in identities[i + 1:]:
            for key, label in (("source_ids", "source-ID"), ("source_hashes", "source-hash"), ("family_keys", "narrative-family")):
                overlap = left[key] & right[key]
                if overlap:
                    raise ValueError(f"Cannot combine corpora: {label} overlap count={len(overlap)}")
    run_receipts = [verify_component_run(selection, generated)
                    for selection, generated in zip(args.selection, args.generated)]
    for field in ("generation_fingerprint", "validation_fingerprint", "generator_model", "validator_model", "validator_revision"):
        values = {receipt[field] for receipt in run_receipts}
        if len(values) != 1:
            raise ValueError(f"Component corpora use incompatible {field}: {sorted(str(v) for v in values)}")
    manifest = {"version": "epistemic-selection-combined-v1", "seed": manifests[0].get("seed"),
                "source_dataset": manifests[0].get("source_dataset"), "social": {s: [] for s in ("train", "val", "test_implicit")},
                "component_manifests": [], "component_runs": run_receipts,
                "assignment_policy": "retain every source-family split from its component manifest; only payoff-cell assignment is recomputed deterministically over the combined accepted families"}
    for path, part in zip(args.selection, manifests):
        manifest["component_manifests"].append({"path": str(path.resolve()), "sha256": sha256_file(path)})
        for split in manifest["social"]:
            manifest["social"][split].extend(part["social"][split])
    manifest["counts"] = {"social": {s: len(rows) for s, rows in manifest["social"].items()}}
    existing_neutral = {s: [] for s in ("train", "val", "test_implicit")}
    if args.existing_neutral_selection:
        prior_neutral_manifest = json.loads(args.existing_neutral_selection.read_text(encoding="utf-8"))
        existing_neutral = prior_neutral_manifest.get("neutral", existing_neutral)
        manifest["preserved_neutral_manifest"] = {
            "path": str(args.existing_neutral_selection.resolve()),
            "sha256": sha256_file(args.existing_neutral_selection),
        }
    # Verify the original cached sample/index provenance, but draw the expanded
    # neutral pool from the full pinned cache so replay can scale with the social corpus.
    load_verified_sample(args.sample, args.index)
    sample_rows, neutral_cache_receipt = scan_full_cache_neutral(
        args.source_dir, manifest, existing_neutral, args.seed)
    tokenizer = AutoTokenizer.from_pretrained(args.tokenizer, local_files_only=True)
    neutral, neutral_meta = select_neutral(manifest, sample_rows, args.generated, tokenizer, args.seed, existing_neutral)
    neutral_meta["full_cache_candidate_receipt"] = neutral_cache_receipt
    neutral_meta["eligible_neutral_candidates_full_cache"] = neutral_cache_receipt["eligible_neutral_candidates_after_identity_exclusions"]
    augmented = dict(manifest)
    augmented["neutral"] = neutral
    augmented["counts"] = dict(manifest["counts"])
    augmented["counts"]["neutral"] = {s: len(v) for s, v in neutral.items()}
    augmented["neutral_anchor_selection"] = neutral_meta
    augmented["neutral_anchor_selection"]["source_sample_sha256"] = sha256_file(args.sample)
    augmented["neutral_anchor_selection"]["source_index_sha256"] = sha256_file(args.index)
    args.output.mkdir(parents=True, exist_ok=True)
    augmented_path = args.output / "selection_manifest_with_neutral_anchors.json"
    augmented_path.write_text(json.dumps(augmented, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    qa = assemble_and_validate(args.selection, args.generated, args.output / "corpora", seed=args.seed,
                                neutral_selection_path=augmented_path)
    split_integrity = verify_family_splits(manifest["social"], neutral)
    split_integrity["accepted_social_training_families"] = sum(qa["splits"].values())
    split_integrity["accepted_social_training_families_by_split"] = qa["splits"]
    neutral_review = make_neutral_review_packet(neutral, args.output / "analysis", args.neutral_review_per_split, args.seed)

    tokenizer_hashes = {}
    for filename in ("tokenizer.json", "tokenizer_config.json", "special_tokens_map.json"):
        token_file = args.tokenizer / filename
        if token_file.is_file():
            tokenizer_hashes[filename] = sha256_file(token_file)
    token_receipt = {"version": "qwen25-05b-expanded-corpus-token-receipt-v1", "tokenizer": {
        "repo": "Qwen/Qwen2.5-0.5B", "revision": "060db6499f32faf8b98477b0a26969ef7d8b9987",
        "class": type(tokenizer).__name__, "vocab_size": len(tokenizer), "eos_token_id": tokenizer.eos_token_id,
        "files_sha256": tokenizer_hashes,
        "special_tokens": "one EOS appended per story; causal target count excludes each story's first token",
        "chat_template_used": False},
        "conditions": {}, "split_integrity": split_integrity, "neutral_anchor_selection": neutral_meta,
        "neutral_human_review": neutral_review,
        "component_manifests": manifest["component_manifests"],
        "prediction_token_definition": "non-masked causal next-token labels; raw story tokens predict subsequent raw tokens plus EOS"}
    train_prediction_supply = {}
    for arm in ("cooperative", "anti_cooperative", "mixed", "original"):
        token_receipt["conditions"][arm] = {}
        for split in ("train", "val", "test_implicit"):
            path = args.output / "corpora" / arm / f"{split}.jsonl"
            ids_in_split, families, total_tokens, social_tokens, neutral_tokens = set(), set(), 0, 0, 0
            prediction_tokens = 0
            row_count = 0
            for line in path.read_text(encoding="utf-8").splitlines():
                if not line:
                    continue
                row = json.loads(line)
                row_count += 1
                raw_tokens = len(tokenizer.encode(row["text"], add_special_tokens=False))
                text_tokens = raw_tokens + 1
                total_tokens += text_tokens
                prediction_tokens += raw_tokens
                if row["kind"] == "neutral":
                    neutral_tokens += text_tokens
                else:
                    social_tokens += text_tokens
                ids_in_split.add(int(row["source_index"]))
                families.add(row["family_key"])
            token_receipt["conditions"][arm][split] = {
                "story_count": row_count, "unique_source_ids": len(ids_in_split), "unique_family_keys": len(families),
                "social_tokens_with_eos": social_tokens, "neutral_tokens_with_eos": neutral_tokens,
                "total_training_tokens_with_eos": total_tokens,
                "nonmasked_prediction_tokens": prediction_tokens,
                "neutral_fraction": round(neutral_tokens / total_tokens, 6) if total_tokens else 0,
                "corpus_jsonl_sha256": sha256_bytes(path.read_bytes()),
                "matched_neutral_source_ids_sha256": sha256_bytes("\n".join(str(x["source_index"]) for x in neutral[split]).encode()),
            }
            if split == "train":
                train_prediction_supply[arm] = prediction_tokens
    synthetic_supply = [train_prediction_supply[a] for a in ("cooperative", "anti_cooperative", "mixed")]
    matched_one_pass = round(sum(synthetic_supply) / len(synthetic_supply))
    checkpoint_passes = (1, 4, 8, 16, 32)
    token_receipt["train_prediction_token_supply_by_condition"] = train_prediction_supply
    token_receipt["matched_one_pass_prediction_tokens"] = matched_one_pass
    token_receipt["checkpoint_prediction_token_budgets"] = {str(p): matched_one_pass * p for p in checkpoint_passes}
    token_receipt["token_budget_matching"] = {
        "method": "rounded mean of cooperative, anti_cooperative, and mixed training prediction-token supplies; all four arms use the same budgets",
        "original_reference_supply": train_prediction_supply["original"],
        "original_supply_relative_to_matched": round(train_prediction_supply["original"] / matched_one_pass, 6),
    }
    token_receipt["combined_selection_manifest_sha256"] = sha256_bytes(augmented_path.read_bytes())
    token_receipt["accepted_social_training_families"] = sum(qa["splits"].values())
    token_receipt["accepted_social_training_families_by_split"] = qa["splits"]
    token_receipt["corpus_qa"] = qa
    (args.output / "training_token_receipt.json").write_text(json.dumps(token_receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"integrity": split_integrity, "train": {a: token_receipt["conditions"][a]["train"] for a in token_receipt["conditions"]},
                      "neutral": neutral_meta["selected_neutral_stories_by_split"]}, indent=2))


if __name__ == "__main__":
    main()
