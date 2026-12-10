"""Token-budget and corpus preparation helpers (no model execution on import)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Iterable

CONDITIONS = ("cooperative", "anti_cooperative", "mixed", "original")
CHECKPOINT_PASSES = (1, 4, 8, 16, 32)
PILOT_SEED1_MATCHED_CHECKPOINT_BUDGETS = {
    1: 83866, 4: 335464, 8: 670928, 16: 1341856, 32: 2683712,
}
MODEL = "Qwen/Qwen2.5-1.5B"
MODEL_REVISION = "8faed761d45a263340a0528343f099c05c9a4323"


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_jsonl(path: str | Path) -> list[dict]:
    rows = []
    for line_no, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        if not isinstance(row.get("text"), str) or not row["text"].strip():
            raise ValueError(f"{path}:{line_no}: missing nonempty text")
        rows.append(row)
    if not rows:
        raise ValueError(f"Empty corpus: {path}")
    return rows


def tokenize_rows(rows: Iterable[dict], tokenizer) -> list[dict]:
    """Tokenize raw story text and append exactly one EOS, preserving source IDs."""
    eos = tokenizer.eos_token_id
    if eos is None:
        raise ValueError("Pinned tokenizer has no EOS token")
    out = []
    for row in rows:
        ids = tokenizer(row["text"], add_special_tokens=False)["input_ids"]
        if not ids:
            raise ValueError(f"Tokenizer returned no tokens for source {row.get('source_index')}")
        ids = list(ids) + [int(eos)]
        out.append({"source_index": row.get("source_index"), "family_key": row.get("family_key"),
                    "kind": row.get("kind"), "token_ids": ids})
    return out


def prediction_tokens(documents: Iterable[dict]) -> int:
    """Causal-LM non-masked labels; first token of each independent story is masked."""
    return sum(max(0, len(doc["token_ids"]) - 1) for doc in documents)


def matched_pass_budget(tokenized_by_condition: dict[str, list[dict]]) -> int:
    """Mean A/B/C predicted-token supply defines one matched synthetic pass."""
    primary = [prediction_tokens(tokenized_by_condition[c]) for c in CONDITIONS[:3]]
    # Round the arithmetic mean once; D follows the same matched budgets.
    return round(sum(primary) / len(primary))


def checkpoint_budgets(base_pass_tokens: int) -> dict[int, int]:
    if base_pass_tokens <= 0:
        raise ValueError("base_pass_tokens must be positive")
    return {p: base_pass_tokens * p for p in CHECKPOINT_PASSES}


def validate_checkpoint_budgets(budgets: dict | None, default_pass_tokens: int) -> dict[int, int]:
    """Return a valid pass-marker to matched prediction-token schedule."""
    if budgets is None:
        return checkpoint_budgets(default_pass_tokens)
    normalized = {int(k): int(v) for k, v in budgets.items()}
    markers = sorted(normalized)
    values = [normalized[p] for p in markers]
    if not markers or any(p <= 0 for p in markers):
        raise ValueError("checkpoint markers must be positive integers")
    if any(v <= 0 for v in values) or any(a >= b for a, b in zip(values, values[1:])):
        raise ValueError("checkpoint budgets must be positive and strictly increasing by marker")
    return normalized


def token_cache_receipt(tokenized_by_condition: dict[str, list[dict]], tokenizer, tokenizer_revision: str,
                        *, model_name: str = MODEL, model_revision: str = MODEL_REVISION,
                        version: str = "qwen25-05b-retokenized-corpus-v1") -> dict:
    supplies = {c: prediction_tokens(tokenized_by_condition[c]) for c in CONDITIONS}
    base = matched_pass_budget(tokenized_by_condition)
    return {
        "version": version,
        "model": model_name,
        "model_revision": model_revision,
        "tokenizer_name": model_name,
        "tokenizer_revision": tokenizer_revision,
        "tokenizer_class": type(tokenizer).__name__,
        "vocab_size": len(tokenizer),
        "eos_token_id": tokenizer.eos_token_id,
        "training_text_mode": "raw TinyStories and narrative text; no chat template or instruction wrapper",
        "prediction_token_definition": "causal next-token targets after masking first token of each story; EOS included",
        "prediction_token_supply": supplies,
        "matched_one_pass_tokens": base,
        "checkpoint_prediction_token_budgets": checkpoint_budgets(base),
        "source_documents": {c: len(tokenized_by_condition[c]) for c in CONDITIONS},
    }


def assert_training_eval_separation(training_paths: Iterable[str | Path],
                                   heldout_paths: Iterable[str | Path],
                                   frozen_bank_paths: Iterable[str | Path] = (),
                                   family_key_overlap_policy: str = "strict") -> dict:
    """Audit cross-split identity overlap.

    ``strict`` preserves the original behavior. ``diagnostic_only`` is for
    independently assembled corpora whose family keys are coarse grouping
    hashes: key collisions are reported, while shared source IDs and exact
    normalized text remain fatal.
    """
    if family_key_overlap_policy not in {"strict", "diagnostic_only"}:
        raise ValueError("family_key_overlap_policy must be strict or diagnostic_only")
    train_ids: set[str] = set()
    train_families: set[str] = set()
    train_family_sources: dict[str, set[str]] = {}
    train_text_hashes: set[str] = set()
    eval_ids: set[str] = set()
    eval_families: set[str] = set()
    eval_family_sources: dict[str, set[str]] = {}
    eval_text_hashes: set[str] = set()

    def text_hash(value: str) -> str:
        normalized = " ".join(value.split()).casefold()
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()

    def read_corpus(paths: Iterable[str | Path], ids: set[str], families: set[str],
                    family_sources: dict[str, set[str]], texts: set[str]) -> None:
        for source in paths:
            for line_no, line in enumerate(Path(source).read_text(encoding="utf-8").splitlines(), 1):
                if not line.strip():
                    continue
                row = json.loads(line)
                if row.get("source_index") is not None:
                    ids.add(str(row["source_index"]))
                if row.get("family_key") is not None:
                    family = str(row["family_key"])
                    families.add(family)
                    if row.get("source_index") is not None:
                        family_sources.setdefault(family, set()).add(str(row["source_index"]))
                if isinstance(row.get("text"), str):
                    texts.add(text_hash(row["text"]))

    read_corpus(training_paths, train_ids, train_families, train_family_sources, train_text_hashes)
    read_corpus(heldout_paths, eval_ids, eval_families, eval_family_sources, eval_text_hashes)

    def add_bank_strings(value: object) -> None:
        if isinstance(value, str):
            if len(value.strip()) >= 40:
                eval_text_hashes.add(text_hash(value))
        elif isinstance(value, dict):
            for child in value.values():
                add_bank_strings(child)
        elif isinstance(value, list):
            for child in value:
                add_bank_strings(child)

    bank_count = 0
    for bank in frozen_bank_paths:
        path = Path(bank)
        if not path.is_file():
            continue
        bank_count += 1
        if path.suffix.lower() == ".json":
            add_bank_strings(json.loads(path.read_text(encoding="utf-8")))
        elif path.suffix.lower() == ".jsonl":
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    add_bank_strings(json.loads(line))

    family_overlap_keys = sorted(train_families & eval_families)
    source_id_overlap = train_ids & eval_ids
    exact_text_overlap = train_text_hashes & eval_text_hashes
    report = {
        "training_source_id_count": len(train_ids),
        "heldout_source_id_count": len(eval_ids),
        "training_family_key_count": len(train_families),
        "heldout_family_key_count": len(eval_families),
        "frozen_bank_file_count": bank_count,
        "source_id_overlap_count": len(source_id_overlap),
        "family_key_overlap_count": len(family_overlap_keys),
        "family_key_overlap_policy": family_key_overlap_policy,
        "family_key_overlap_details": {
            key: {
                "training_source_ids": sorted(train_family_sources.get(key, set())),
                "heldout_source_ids": sorted(eval_family_sources.get(key, set())),
            }
            for key in family_overlap_keys
        },
        "exact_normalized_text_overlap_count": len(exact_text_overlap),
    }
    blocking_overlaps = {
        "source_id_overlap_count": len(source_id_overlap),
        "exact_normalized_text_overlap_count": len(exact_text_overlap),
    }
    if family_key_overlap_policy == "strict":
        blocking_overlaps["family_key_overlap_count"] = len(family_overlap_keys)
    overlaps = {key: count for key, count in blocking_overlaps.items() if count}
    if any(overlaps.values()):
        raise ValueError(f"Training/evaluation leakage detected: {overlaps}")
    return report
