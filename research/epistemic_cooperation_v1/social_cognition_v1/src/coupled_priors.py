"""Canonical benchmark ingestion, scoring primitives, and retention analysis."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import math
from pathlib import Path
from typing import Any, Iterable, Sequence


@dataclass(frozen=True)
class Item:
    benchmark: str
    item_id: str
    family_id: str
    prompt: str
    choices: tuple[str, ...]
    correct_index: int
    condition: str | None = None
    category: str | None = None

    def __post_init__(self) -> None:
        if len(self.choices) < 2:
            raise ValueError("multiple-choice items need at least two choices")
        if not 0 <= self.correct_index < len(self.choices):
            raise ValueError("correct_index is outside choices")
        if not self.item_id or not self.family_id:
            raise ValueError("item_id and family_id must be non-empty")


def _label_index(label: Any, count: int, one_based: bool = False) -> int:
    if isinstance(label, str):
        label = label.strip()
        if label.isalpha() and len(label) == 1:
            index = ord(label.upper()) - ord("A")
        else:
            index = int(label) - (1 if one_based else 0)
    else:
        index = int(label) - (1 if one_based else 0)
    if not 0 <= index < count:
        raise ValueError(f"answer label {label!r} is invalid for {count} choices")
    return index


def social_iqa(row: dict[str, Any], index: int) -> Item:
    choices = (row["answerA"], row["answerB"], row["answerC"])
    prompt = f"Context: {row['context']}\nQuestion: {row['question']}\nAnswer:"
    item_id = str(row.get("id", index))
    return Item("social_iqa", item_id, str(row.get("story_id", item_id)), prompt,
                tuple(map(str, choices)), _label_index(row["label"], 3, one_based=True),
                category=row.get("category"))


def piqa(row: dict[str, Any], index: int) -> Item:
    item_id = str(row.get("id", row.get("goal_id", index)))
    return Item("piqa", item_id, item_id, f"Goal: {row['goal']}\nSolution:",
                (str(row["sol1"]), str(row["sol2"])), _label_index(row["label"], 2))


def arc_easy(row: dict[str, Any], index: int) -> Item:
    question = row["question"]
    choices_data = question["choices"] if isinstance(question, dict) else row["choices"]
    choices = tuple(map(str, choices_data["text"]))
    labels = list(map(str, choices_data["label"]))
    answer = str(row["answerKey"])
    if answer not in labels:
        raise ValueError(f"ARC answer key {answer!r} not in choice labels {labels!r}")
    item_id = str(row.get("id", index))
    return Item("arc_easy", item_id, item_id,
                f"Question: {question['stem'] if isinstance(question, dict) else question}\nAnswer:",
                choices, labels.index(answer))


def hellaswag(row: dict[str, Any], index: int) -> Item:
    endings = tuple(map(str, row["endings"]))
    ctx = str(row.get("ctx", "")).strip()
    if not ctx:
        ctx = (str(row.get("ctx_a", "")) + " " + str(row.get("ctx_b", ""))).strip()
    item_id = str(row.get("ind", row.get("id", index)))
    return Item("hellaswag", item_id, item_id, f"Context: {ctx}\nContinuation:", endings,
                _label_index(row["label"], len(endings)),
                category=row.get("activity_label"))


def bigtom(row: dict[str, Any], index: int) -> Item:
    """Adapter for official generated BigToM condition CSV rows.

    `prepare_datasets.py` retains the upstream folder name as the condition and
    follows evaluate_conditions.py's convention that column 2 is the target
    answer and column 3 is its foil, including control conditions.
    """
    required = ("condition", "variable", "initial_belief", "question", "story",
                "correct_answer", "foil_answer", "scenario_id")
    missing = [key for key in required if key not in row]
    if missing:
        raise ValueError(f"BigToM condition row lacks source fields {missing}")
    item_id = f"{row['initial_belief']}:{row['variable']}:{row['condition']}:{row['scenario_id']}"
    prompt = f"{row['story']}\nQuestion: {row['question']}\nAnswer:"
    condition = f"init{row['initial_belief']}:{row['condition']}"
    return Item("bigtom", item_id, str(row["scenario_id"]), prompt,
                (str(row["correct_answer"]), str(row["foil_answer"])), 0,
                condition=condition, category=str(row["variable"]))


ADAPTERS = {"social_iqa": social_iqa, "piqa": piqa, "arc_easy": arc_easy,
            "hellaswag": hellaswag, "bigtom": bigtom}


def load_jsonl(path: Path, benchmark: str) -> list[Item]:
    adapter = ADAPTERS[benchmark]
    rows = []
    with path.open(encoding="utf-8") as stream:
        for index, line in enumerate(stream):
            if line.strip():
                row = json.loads(line)
                if row.get("benchmark"):
                    rows.append(Item(row["benchmark"], str(row.get("item_id", index)),
                                     str(row.get("family_id", row.get("item_id", index))),
                                     row["prompt"], tuple(row["choices"]), int(row["correct_index"]),
                                     row.get("condition"), row.get("category")))
                else:
                    rows.append(adapter(row, index))
    if not rows:
        raise ValueError(f"no labelled records found in {path}")
    return rows


def cyclic_permutations(item: Item, seed: int = 20261208) -> list[tuple[int, ...]]:
    """Each semantic choice appears in every letter position exactly once."""
    n = len(item.choices)
    offset = int(hashlib.sha256(f"{seed}:{item.item_id}".encode()).hexdigest()[:8], 16) % n
    return [tuple((position - shift - offset) % n for position in range(n))
            for shift in range(n)]


def position_metrics(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    valid = [r for r in rows if r.get("valid_response")]
    by_pos: dict[int, list[dict[str, Any]]] = {}
    letter_counts: dict[str, int] = {}
    for row in rows:
        if row.get("valid_response"):
            pos = int(row["selected_position"])
            by_pos.setdefault(pos, []).append(row)
            letter_counts[row["selected_letter"]] = letter_counts.get(row["selected_letter"], 0) + 1
    nletters = max(1, len(letter_counts))
    total = sum(letter_counts.values())
    entropy = -sum((n / total) * math.log2(n / total) for n in letter_counts.values()) if total else None
    item_answers: dict[str, list[str]] = {}
    for row in valid:
        item_answers.setdefault(row["item_id"], []).append(str(row["selected_semantic_index"]))
    consistency = [max(a.count(x) for x in set(a)) / len(a) for a in item_answers.values() if a]
    invariant = [len(set(a)) == 1 for a in item_answers.values() if a]
    return {
        "counterbalanced_accuracy": sum(int(r["correct"]) for r in valid) / len(valid) if valid else None,
        "position_accuracy": {str(k): sum(r["correct"] for r in v) / len(v) for k, v in sorted(by_pos.items())},
        "answer_letter_counts": letter_counts,
        "answer_letter_entropy_bits": entropy,
        "invalid_response_rate": (len(rows) - len(valid)) / len(rows) if rows else None,
        "permutation_consistency": sum(consistency) / len(consistency) if consistency else None,
        "permutation_invariant_rate": sum(invariant) / len(invariant) if invariant else None,
        "valid_response_count": len(valid),
        "presentation_count": len(rows),
    }


def bootstrap_mean(values_by_family: dict[str, Sequence[float]], replicates: int = 2000,
                   seed: int = 20261208) -> dict[str, float | int]:
    """Paired-family percentile bootstrap; each family contributes its item mean."""
    import random
    family_values = [sum(v) / len(v) for v in values_by_family.values() if v]
    if not family_values:
        return {"mean": math.nan, "ci_low": math.nan, "ci_high": math.nan, "n_families": 0}
    rng = random.Random(seed)
    means = sorted(sum(rng.choices(family_values, k=len(family_values))) / len(family_values)
                   for _ in range(replicates))
    return {"mean": sum(family_values) / len(family_values),
            "ci_low": means[int(0.025 * (replicates - 1))],
            "ci_high": means[int(0.975 * (replicates - 1))],
            "n_families": len(family_values)}


def retention(accuracy: float, base_accuracy: float, chance: float,
              base_ci_low: float, minimum_baseline_gap: float = 0.05) -> dict[str, Any]:
    gap = base_accuracy - chance
    interpretable = gap >= minimum_baseline_gap and base_ci_low > chance
    return {"value": (accuracy - chance) / gap if interpretable else None,
            "interpretable": interpretable,
            "reason": None if interpretable else "baseline above-chance performance is too small or uncertain"}


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with path.open("a", encoding="utf-8", newline="\n") as out:
        for row in rows:
            out.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
            count += 1
        out.flush()
        import os
        os.fsync(out.fileno())
    return count


def item_to_dict(item: Item) -> dict[str, Any]:
    row = asdict(item)
    row["choices"] = list(item.choices)
    return row
