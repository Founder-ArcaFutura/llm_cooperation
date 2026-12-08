"""Lexical overlap screen; it does not establish semantic contamination."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

from coupled_priors import load_jsonl


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.casefold())


def shingles(text: str, n: int = 8) -> set[tuple[str, ...]]:
    words = tokens(text)
    return {tuple(words[i:i + n]) for i in range(max(0, len(words) - n + 1))}


def record_text(row: dict) -> str:
    return "\n".join(str(row.get(key, "")) for key in
                     ("text", "story", "context", "question", "goal", "stem", "ctx"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--training-jsonl", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--shingle-words", type=int, default=8)
    args = parser.parse_args()

    train_rows = [json.loads(line) for line in args.training_jsonl.read_text(encoding="utf-8").splitlines()
                  if line.strip()]
    train_texts = [record_text(row) for row in train_rows]
    train_sets = [shingles(text, args.shingle_words) for text in train_texts]
    train_exact = {" ".join(tokens(text)): i for i, text in enumerate(train_texts)}
    summaries = []
    matches = []
    for benchmark in ("social_iqa", "bigtom", "piqa", "arc_easy", "hellaswag"):
        items = load_jsonl(args.data_dir / f"{benchmark}.jsonl", benchmark)
        exact_count = 0
        best = []
        shingle_hits = 0
        for item in items:
            text = item.prompt + "\n" + "\n".join(item.choices)
            normalized = " ".join(tokens(text))
            train_index = train_exact.get(normalized)
            if train_index is not None:
                exact_count += 1
                matches.append({"benchmark": benchmark, "item_id": item.item_id,
                                "match_type": "normalized_exact_full_text", "training_row": train_index})
            item_shingles = shingles(text, args.shingle_words)
            if not item_shingles:
                continue
            # Small training bank: exhaustive shingle overlap is transparent and deterministic.
            for ti, tr_shingles in enumerate(train_sets):
                common = len(item_shingles & tr_shingles)
                if common:
                    shingle_hits += common
                    fraction = common / len(item_shingles)
                    best.append((fraction, common, item.item_id, ti))
        best.sort(reverse=True)
        for fraction, common, item_id, train_index in best[:25]:
            matches.append({"benchmark": benchmark, "item_id": item_id,
                            "match_type": f"shared_{args.shingle_words}word_shingle",
                            "training_row": train_index, "shared_shingles": common,
                            "benchmark_shingle_fraction": fraction})
        summaries.append({"benchmark": benchmark, "benchmark_items": len(items),
                          "training_documents": len(train_rows),
                          "normalized_exact_full_text_matches": exact_count,
                          "item_training_pairs_with_shared_shingles": len(best),
                          "shared_shingle_pair_count_sum": shingle_hits,
                          "shingle_words": args.shingle_words})
    result = {"method": "casefolded alphanumeric exact-text plus exhaustive fixed-width word shingle overlap",
              "training_file": str(args.training_jsonl),
              "training_file_sha256": hashlib.sha256(args.training_jsonl.read_bytes()).hexdigest(),
              "limitations": ["lexical screen only; no semantic adjudication",
                              "top-25 pairs per benchmark are retained as review leads",
                              "no claim that any overlap changes benchmark validity"],
              "summaries": summaries, "review_leads": matches}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summaries, indent=2))


if __name__ == "__main__":
    main()
