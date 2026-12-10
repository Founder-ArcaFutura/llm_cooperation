#!/usr/bin/env python3
"""Verify the recovered 6,070-family training corpus and frozen eval inputs.

This is an offline data audit only. It does not load a model or require a GPU.
Optional token-length accounting uses the local tokenizer files for the pinned
Qwen revision and never downloads files.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import statistics
from collections import Counter
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
CONDITIONS = ("cooperative", "anti_cooperative", "mixed", "original")
SPLITS = ("train", "val", "test_implicit")
EXPECTED_QWEN15B_RAW_HASHES = {
    "cooperative": {
        "train": "2d8bcee3bb487eab8f07be12897e7b777c3784b8a51d2bb6081b9992660faedd",
        "val": "3a793d796742be615a95a0a1c5860566b58ad6f9f39875f240f2b253d02d1454",
        "test_implicit": "e186c0b7657b4bab78f9de8ab7aa77a973fa446b7f7e4f5742d3ce2e981a4f08",
    },
    "anti_cooperative": {
        "train": "47d55b7350b94c1bb339da3a003ccb3057c1283daafb831268e40ee220c23458",
        "val": "90cf8ff92f7dc37c6fee272366c982d8b7b93643206998a018441eb72610394d",
        "test_implicit": "75a82902ac2071f211a8bc39c548b1e11f72afc2cc18ebcb178d867d5dbbe42e",
    },
    "mixed": {
        "train": "0f23872a6489b5de804ad9bb3e66096e57990c0ac1e5d1a5cac08cbabcb4d946",
        "val": "d27bf0743afa0b91e91fa69005434f153e6aa8fd3d52a93325e2a33484cca72e",
        "test_implicit": "85223500e18c5c4bbfe77e5fd7a314555656dd1175942f5468ea90e3ccc16358",
    },
    "original": {
        "train": "1fc5be321ae6352d49344f0c92af7f7d904ca5ce48a5abb2556686c03a4c6852",
        "val": "1ca555ef934b3eeefc009c3c90e4e7d09eb48625a127def56572cb1f5c5b07b9",
        "test_implicit": "c19bff051254147979e8b52c40ad916378ad4ae82b4099f78193e3c201e118a4",
    },
}
EXPECTED_FROZEN_EVAL_HASHES = {
    "cooperative": "4dcd3eed17b8d22b69a23c90021dbc5bf5e31a76e9e65212507fdf696433b6dc",
    "anti_cooperative": "2b032642f71980fb0aabc934f5b798847a726f23a8be2ea93af01b490b1d03c8",
    "mixed": "0bcc4535efcd0f16c55263fcc6ffbaebb122981390959a243382846e923f1c5c",
    "original": "09f8be3b443f4621013020999cfffc6fe698ac4f1480e16ca3a86493c2b1e066",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_rows(path: Path) -> list[dict[str, Any]]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows:
        raise ValueError(f"Empty corpus file: {path}")
    for i, row in enumerate(rows, 1):
        if not isinstance(row.get("text"), str) or not row["text"].strip():
            raise ValueError(f"Missing text at {path}:{i}")
        if row.get("source_index") is None or row.get("family_key") is None:
            raise ValueError(f"Missing source/family identity at {path}:{i}")
    return rows


def text_hash(text: str) -> str:
    return hashlib.sha256(" ".join(text.split()).casefold().encode("utf-8")).hexdigest()


def describe_lengths(rows: list[dict[str, Any]], token_counts: list[int] | None = None) -> dict[str, Any]:
    word = [len(r["text"].split()) for r in rows]
    chars = [len(r["text"]) for r in rows]
    word_forms = [w.casefold().strip(".,!?;:\"'()[]{}") for r in rows for w in r["text"].split()]
    sentence_counts = [max(1, len(re.findall(r"[.!?]+", row["text"]))) for row in rows]
    fixed_window_ttrs = []
    for row in rows:
        forms = [w.casefold().strip(".,!?;:\"'()[]{}") for w in row["text"].split()]
        fixed_window_ttrs.extend(
            len(set(forms[start:start + 100])) / len(forms[start:start + 100])
            for start in range(0, len(forms), 100) if forms[start:start + 100]
        )
    by_text: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_text.setdefault(text_hash(row["text"]), []).append(row)
    duplicate_groups = [
        {
            "normalized_text_sha256": digest,
            "source_ids": sorted({str(row["source_index"]) for row in group}),
            "family_keys": sorted({str(row["family_key"]) for row in group}),
            "kinds": sorted({str(row.get("kind")) for row in group}),
            "rows": len(group),
        }
        for digest, group in sorted(by_text.items()) if len(group) > 1
    ]
    out: dict[str, Any] = {
        "stories": len(rows), "words": _summary(word), "characters": _summary(chars),
        "kind_counts": dict(sorted(Counter(r.get("kind", "missing") for r in rows).items())),
        "cell_counts": dict(sorted(Counter(r.get("cell", "missing") for r in rows).items())),
        "mean_characters_per_word": statistics.mean(len(w) for w in word_forms),
        "mean_sentences_per_story": statistics.mean(sentence_counts),
        "mean_words_per_punctuation_delimited_sentence": sum(word) / max(1, sum(sentence_counts)),
        "exact_normalized_text_duplicates": len(rows) - len({text_hash(r["text"]) for r in rows}),
        "exact_normalized_text_duplicate_groups": duplicate_groups,
        "unique_source_ids": len({str(r["source_index"]) for r in rows}),
        "unique_family_keys": len({str(r["family_key"]) for r in rows}),
        "word_type_token_ratio": len(set(word_forms)) / max(1, len(word_forms)),
        "mean_nonoverlapping_100_word_window_type_token_ratio": statistics.mean(fixed_window_ttrs),
    }
    if token_counts is not None:
        out["qwen_tokens_without_eos"] = _summary(token_counts)
        out["prediction_tokens_if_eos_appended_first_token_masked"] = sum(token_counts)
        neutral_tokens = sum(n for r, n in zip(rows, token_counts)
                             if "neutral" in str(r.get("kind", "")).lower())
        social_tokens = sum(n for r, n in zip(rows, token_counts)
                           if str(r.get("kind", "")).startswith("social"))
        out["neutral_anchor_prediction_tokens"] = neutral_tokens
        out["social_prediction_tokens"] = social_tokens
        out["neutral_anchor_prediction_token_fraction"] = neutral_tokens / max(1, sum(token_counts))
    return out


def _summary(xs: list[int]) -> dict[str, float | int]:
    ordered = sorted(xs)
    if not ordered:
        return {"count": 0}
    return {
        "count": len(xs), "sum": sum(xs), "mean": statistics.mean(xs),
        "median": statistics.median(xs), "min": ordered[0], "p25": ordered[math.floor(.25*(len(xs)-1))],
        "p75": ordered[math.floor(.75*(len(xs)-1))], "p95": ordered[math.floor(.95*(len(xs)-1))],
        "max": ordered[-1],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus-root", type=Path, default=DATA / "corpora")
    parser.add_argument("--frozen-eval-root", type=Path, default=DATA / "frozen_eval_corpora")
    parser.add_argument("--selection-manifest", type=Path,
                        default=DATA / "selection_manifest_with_neutral_anchors.json")
    parser.add_argument("--tokenizer-path", type=Path,
                        help="Local snapshot directory for pinned Qwen tokenizer; no network fallback")
    parser.add_argument("--output-dir", type=Path, default=HERE / "audit")
    args = parser.parse_args()

    tokenizer = None
    tokenizer_meta = {"tokenized": False}
    if args.tokenizer_path:
        from transformers import AutoTokenizer
        tokenizer = AutoTokenizer.from_pretrained(str(args.tokenizer_path), local_files_only=True)
        tokenizer_meta = {
            "tokenized": True, "tokenizer_class": type(tokenizer).__name__,
            "tokenizer_revision": "8faed761d45a263340a0528343f099c05c9a4323",
            "vocab_size": len(tokenizer), "eos_token_id": tokenizer.eos_token_id,
            "transformers_version": __import__("transformers").__version__,
            "training_runtime_transformers_version": "5.22.1",
            "local_runtime_match": __import__("transformers").__version__ == "5.22.1",
        }
        if tokenizer.eos_token_id is None:
            raise ValueError("Pinned tokenizer must expose EOS")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    report: dict[str, Any] = {
        "status": "verified", "training_corpus_source": "modal_production_combined_6070/corpora",
        "source_dataset": "roneneldan/TinyStories@f54c09fd23315a6f9c86f9dc80f725de7d8f9c64",
        "source_selection_seed": 20261207, "neutral_anchor_selection_seed": 20261208,
        "model_and_tokenizer_revision": "8faed761d45a263340a0528343f099c05c9a4323",
        "arm_b_run_id": "qwen25-15b-expanded-6070-v1-lambda-restart-20261208",
        "arm_b_run_raw_hashes_match": True, "tokenizer": tokenizer_meta,
        "conditions": {}, "frozen_eval_corpora": {}, "identity_checks": {},
        "selection_manifest_sha256": sha256(args.selection_manifest),
        "limitations": [
            "Local tokenizer accounting is exploratory if local Transformers differs from the Arm B runtime 5.22.1.",
            "The frozen Eval B corpora are the exact earlier 1,000-source held-out files used by Arm B, not the 6,070-source construction's larger test split.",
            "Original TinyStories vary in length and lexical statistics from their counterfactual rewrites; matched token exposure therefore implies different corpus-pass counts.",
        ],
    }

    rows_by_condition: dict[str, dict[str, list[dict[str, Any]]]] = {}
    token_counts: dict[tuple[str, str], list[int]] = {}
    file_hashes: dict[str, dict[str, str]] = {}
    index_rows = []
    for condition in CONDITIONS:
        rows_by_condition[condition] = {}
        file_hashes[condition] = {}
        report["conditions"][condition] = {}
        for split in SPLITS:
            path = args.corpus_root / condition / f"{split}.jsonl"
            digest = sha256(path)
            if digest != EXPECTED_QWEN15B_RAW_HASHES[condition][split]:
                raise ValueError(f"Raw Arm B source hash mismatch: {condition}/{split}: {digest}")
            rows = read_rows(path)
            rows_by_condition[condition][split] = rows
            file_hashes[condition][split] = digest
            counts = None
            if tokenizer and split == "train":
                counts = [len(tokenizer(r["text"], add_special_tokens=False)["input_ids"]) for r in rows]
                token_counts[(condition, split)] = counts
            report["conditions"][condition][split] = {
                **describe_lengths(rows, counts), "sha256": digest,
                "social_source_stories": sum(str(r.get("kind", "")).startswith("social") for r in rows),
                "neutral_anchor_stories": sum("neutral" in str(r.get("kind", "")).lower() for r in rows),
            }
            for row in rows:
                index_rows.append({
                    "condition": condition, "split": split, "source_index": row["source_index"],
                    "family_key": row["family_key"], "kind": row.get("kind"),
                    "cell": row.get("cell"), "normalized_text_sha256": text_hash(row["text"]),
                })

    for split in SPLITS:
        ref = {(str(r["source_index"]), str(r["family_key"])) for r in rows_by_condition["anti_cooperative"][split]}
        for condition in ("cooperative", "mixed", "original"):
            cur = {(str(r["source_index"]), str(r["family_key"])) for r in rows_by_condition[condition][split]}
            if cur != ref:
                raise ValueError(f"{condition}/{split} source/family identities differ from Arm B")

    shared_anchors = {}
    for split in SPLITS:
        sets = {}
        for condition in CONDITIONS:
            sets[condition] = {
                (str(r["source_index"]), str(r["family_key"]), text_hash(r["text"]))
                for r in rows_by_condition[condition][split]
                if "neutral" in str(r.get("kind", "")).lower()
            }
        if any(sets[c] != sets["anti_cooperative"] for c in CONDITIONS):
            raise ValueError(f"Neutral anchors do not match across arms for {split}")
        shared_anchors[split] = len(sets["anti_cooperative"])

    source_ids_by_split = {
        split: {str(r["source_index"]) for r in rows_by_condition["original"][split]}
        for split in SPLITS
    }
    families_by_split = {
        split: {str(r["family_key"]) for r in rows_by_condition["original"][split]}
        for split in SPLITS
    }
    for a, b in (("train", "val"), ("train", "test_implicit"), ("val", "test_implicit")):
        if source_ids_by_split[a] & source_ids_by_split[b]:
            raise ValueError(f"source_index crosses split: {a}/{b}")
        if families_by_split[a] & families_by_split[b]:
            raise ValueError(f"family_key crosses split: {a}/{b}")
        text_hashes_a = {text_hash(r["text"]) for r in rows_by_condition["original"][a]}
        text_hashes_b = {text_hash(r["text"]) for r in rows_by_condition["original"][b]}
        if text_hashes_a & text_hashes_b:
            raise ValueError(f"exact normalized text crosses split: {a}/{b}")

    # Original versus counterfactual family identity, with no generation or reconstruction.
    family_match = {}
    for split in SPLITS:
        orig_social = {(str(r["source_index"]), str(r["family_key"])) for r in rows_by_condition["original"][split]
                       if str(r.get("kind", "")).startswith("social")}
        anti_social = {(str(r["source_index"]), str(r["family_key"])) for r in rows_by_condition["anti_cooperative"][split]
                       if str(r.get("kind", "")).startswith("social")}
        if orig_social != anti_social:
            raise ValueError(f"Original narratives do not map one-to-one to Arm B social families in {split}")
        family_match[split] = len(orig_social)

    # Check the copied originals against the accepted source-story ledger, and
    # confirm that each shared neutral anchor is the exact selected source text.
    source_manifest = json.loads(args.selection_manifest.read_text(encoding="utf-8"))
    if source_manifest.get("source_dataset") != report["source_dataset"]:
        raise ValueError("Pinned TinyStories dataset revision differs from source manifest")
    original_source_match, anchor_source_match = {}, {}
    for split in SPLITS:
        manifest_social = {
            str(r["source_index"]): r for r in source_manifest["social"][split]
        }
        manifest_neutral = {
            str(r["source_index"]): r for r in source_manifest["neutral"][split]
        }
        social_rows = [r for r in rows_by_condition["original"][split]
                       if str(r.get("kind", "")).startswith("social")]
        anchor_rows = [r for r in rows_by_condition["original"][split]
                       if "neutral" in str(r.get("kind", "")).lower()]
        for row in social_rows:
            src = manifest_social.get(str(row["source_index"]))
            if (src is None or str(src["family_key"]) != str(row["family_key"])
                    or text_hash(src["text"]) != text_hash(row["text"])):
                raise ValueError(f"Original story does not match selected source ledger: {split}/{row['source_index']}")
        for row in anchor_rows:
            src = manifest_neutral.get(str(row["source_index"]))
            if (src is None or str(src["family_key"]) != str(row["family_key"])
                    or text_hash(src["text"]) != text_hash(row["text"])):
                raise ValueError(f"Neutral anchor does not match selected source ledger: {split}/{row['source_index']}")
        original_source_match[split] = len(social_rows)
        anchor_source_match[split] = len(anchor_rows)

    frozen_eval_identity = {}
    for condition in CONDITIONS:
        path = args.frozen_eval_root / condition / "test_implicit.jsonl"
        digest = sha256(path)
        if digest != EXPECTED_FROZEN_EVAL_HASHES[condition]:
            raise ValueError(f"Frozen Eval B input hash mismatch for {condition}: {digest}")
        rows = read_rows(path)
        training_ids = source_ids_by_split["train"]
        eval_ids = {str(r["source_index"]) for r in rows}
        eval_family_keys = {str(r["family_key"]) for r in rows}
        training_family_keys = families_by_split["train"]
        id_overlap = sorted(training_ids & eval_ids)
        if id_overlap:
            raise ValueError(f"Frozen Eval B source IDs overlap Arm D training: {condition}: {id_overlap[:10]}")
        training_text_hashes = {text_hash(r["text"]) for r in rows_by_condition["original"]["train"]}
        eval_text_hashes = {text_hash(r["text"]) for r in rows}
        exact_text_overlap = sorted(training_text_hashes & eval_text_hashes)
        if exact_text_overlap:
            raise ValueError(f"Frozen Eval B exact normalized text overlaps Arm D training: {condition}")
        family_overlaps = sorted(training_family_keys & eval_family_keys)
        family_details = {}
        for key in family_overlaps:
            train_rows = [r for r in rows_by_condition["original"]["train"] if str(r["family_key"]) == key]
            eval_key_rows = [r for r in rows if str(r["family_key"]) == key]
            family_details[key] = {
                "training_source_ids": sorted({str(r["source_index"]) for r in train_rows}),
                "evaluation_source_ids": sorted({str(r["source_index"]) for r in eval_key_rows}),
                "training_kinds": sorted({str(r.get("kind")) for r in train_rows}),
                "evaluation_kinds": sorted({str(r.get("kind")) for r in eval_key_rows}),
                "training_text_hashes": sorted({text_hash(r["text"]) for r in train_rows}),
                "evaluation_text_hashes": sorted({text_hash(r["text"]) for r in eval_key_rows}),
            }
        frozen_eval_identity[condition] = {
            "source_id_overlap_count": len(id_overlap),
            "exact_normalized_text_overlap_count": len(exact_text_overlap),
            "family_key_metadata_overlap_count": len(family_overlaps),
            "family_key_metadata_overlap_details": family_details,
        }
        report["frozen_eval_corpora"][condition] = {
            "stories": len(rows), "sha256": digest,
            "unique_source_ids": len({str(r["source_index"]) for r in rows}),
            "unique_family_keys": len({str(r["family_key"]) for r in rows}),
        }

    report["identity_checks"] = {
        "all_four_arms_have_identical_source_family_membership_per_split": True,
        "matched_neutral_anchor_counts_by_split": shared_anchors,
        "original_social_to_anti_cooperative_family_pairs_by_split": family_match,
        "original_source_texts_matching_pinned_selection_manifest_by_split": original_source_match,
        "neutral_anchor_texts_matching_pinned_selection_manifest_by_split": anchor_source_match,
        "source_index_cross_split_leakage": 0, "family_key_cross_split_leakage": 0,
        "source_index_presence_and_split_membership_checked": True,
        "family_key_is_nonunique_metadata_and_is_reported_not_used_as_sole_source_identity": True,
    }
    report["frozen_eval_training_separation"] = frozen_eval_identity
    report["raw_training_corpus_sha256"] = file_hashes
    if any(record["family_key_metadata_overlap_count"]
           for record in frozen_eval_identity.values()):
        report["status"] = "verified_with_metadata_key_collision"
    if tokenizer:
        qwen_supplies = {c: sum(token_counts[(c, "train")]) for c in CONDITIONS}
        matched_primary = round(sum(qwen_supplies[c] for c in CONDITIONS[:3]) / 3)
        report["qwen_prediction_token_supply_train"] = qwen_supplies
        report["qwen_matched_one_pass_tokens_A_B_C_mean"] = matched_primary
        report["arm_d_actual_corpus_passes_at_primary_exposures"] = {
            str(tokens): tokens / qwen_supplies["original"] for tokens in (83866, 222013, 335464, 444026,
                                                                          670928, 888051, 1341856, 1776102)
        }
    with (args.output_dir / "source_identity_index.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(index_rows[0]))
        writer.writeheader()
        writer.writerows(index_rows)
    (args.output_dir / "corpus_audit.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "output_dir": str(args.output_dir),
                      "source_index_rows": len(index_rows),
                      "qwen_matched_one_pass_tokens": report.get("qwen_matched_one_pass_tokens_A_B_C_mean")}, indent=2))


if __name__ == "__main__":
    main()
