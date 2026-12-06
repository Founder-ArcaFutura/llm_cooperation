"""Source story selection and pre-generation family-grouped splitting.

Reuses the pinned TinyStories 10k sample (or full parquet shards) from
research/pretraining_counterfactual_v1 without modifying upstream files.
Partitions source stories into train / val / test_implicit BEFORE counterfactual
generation to prevent narrative-family leakage.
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

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_SAMPLE = REPO_ROOT / "research" / "pretraining_counterfactual_v1" / "outputs" / "semantic_pilot" / "sample.jsonl"
DEFAULT_INDEX = REPO_ROOT / "research" / "pretraining_counterfactual_v1" / "pilot_artifacts" / "sample_index.jsonl"

SOCIAL_CUES = {
    "resource_sharing": re.compile(r"\b(share|shared|sharing|trade|traded|borrow|borrowed|last|only|both|basket|food|apple|toy|paint|water|prize|resource)\b", re.I),
    "help_reciprocity": re.compile(r"\b(help|helped|helping|together|team|work together|take turns|took turns|thank|thanks|return the favor|fix|carry)\b", re.I),
    "rivalry_fair_competition": re.compile(r"\b(race|raced|racing|contest|competition|compete|competed|rival|opponent|winner|won|trophy|prize|first place|beat)\b", re.I),
    "defection_self_advantage": re.compile(r"\b(kept? (?:it|the|all|everything|for himself|for herself)|took (?:it|the|all)|without (?:telling|asking|helping)|refused|instead of helping|left (?:him|her|them)|own advantage|for himself|for herself)\b", re.I),
}

# Broad social-interaction filter to ensure neutral pool has no social/cooperative cues.
ANY_SOCIAL_TERM = re.compile(
    r"\b(share|shared|sharing|help|helped|helping|together|team|friend|friends|race|compete|contest|prize|rival|trust|trusted|promise|promised|trade|borrow|selfish|fair|unfair|cooperate|trick|tricked|stole|steal)\b",
    re.I,
)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_verified_sample(sample_path: Path, index_path: Path) -> list[dict[str, Any]]:
    sample: dict[int, dict[str, Any]] = {}
    with sample_path.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                row = json.loads(line)
                sample[int(row["source_index"])] = row

    index: dict[int, dict[str, Any]] = {}
    with index_path.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                row = json.loads(line)
                index[int(row["source_index"])] = row

    if sample.keys() != index.keys():
        raise ValueError("sample.jsonl and sample_index.jsonl have mismatched source_index sets")

    rows = []
    for sid in sorted(sample):
        row = sample[sid]
        actual = sha256_text(row["text"])
        if actual != row.get("sha256") or actual != index[sid].get("sha256"):
            raise ValueError(f"SHA-256 mismatch at source_index={sid}")
        row["source_shard"] = index[sid].get("source_shard")
        rows.append(row)
    return rows


def narrative_family_key(text: str, source_index: int) -> str:
    """Group near-identical opening stems together so variants never cross splits."""
    words = re.findall(r"[a-z]+", text.lower())
    prefix = " ".join(words[:12])
    if len(words) >= 8:
        return hashlib.sha256(prefix.encode("utf-8")).hexdigest()[:16]
    return f"id_{source_index}"


def select_and_split(
    rows: list[dict[str, Any]],
    n_social: int,
    n_neutral: int,
    seed: int = 20261205,
    train_frac: float = 0.70,
    val_frac: float = 0.15,
) -> dict[str, Any]:
    rng = random.Random(seed)
    social_buckets: dict[str, list[dict[str, Any]]] = {k: [] for k in SOCIAL_CUES}
    social_pool: dict[int, dict[str, Any]] = {}
    neutral_pool: list[dict[str, Any]] = []

    for row in rows:
        text = row["text"]
        sid = int(row["source_index"])
        feats = [name for name, pat in SOCIAL_CUES.items() if pat.search(text)]
        fam = narrative_family_key(text, sid)
        word_count = len(re.findall(r"\b\w+\b", text))
        if word_count < 30 or word_count > 450:
            continue
        if feats:
            item = {**row, "candidate_features": feats, "family_key": fam, "word_count": word_count}
            social_pool[sid] = item
            for f in feats:
                social_buckets[f].append(item)
        elif not ANY_SOCIAL_TERM.search(text):
            neutral_pool.append({**row, "candidate_features": [], "family_key": fam, "word_count": word_count})

    if len(social_pool) < n_social:
        raise ValueError(f"Requested {n_social} social stories, found {len(social_pool)}")
    if len(neutral_pool) < n_neutral:
        raise ValueError(f"Requested {n_neutral} neutral stories, found {len(neutral_pool)}")

    # Round-robin balanced selection across social cue buckets
    order = {sid: rng.random() for sid in social_pool}
    ranked = {g: sorted(social_buckets[g], key=lambda x: (order[int(x["source_index"])], int(x["source_index"]))) for g in SOCIAL_CUES}
    cursors = {g: 0 for g in SOCIAL_CUES}
    chosen_social: dict[int, dict[str, Any]] = {}
    while len(chosen_social) < n_social:
        progressed = False
        for g in SOCIAL_CUES:
            b = ranked[g]
            while cursors[g] < len(b):
                item = b[cursors[g]]
                cursors[g] += 1
                sid = int(item["source_index"])
                if sid not in chosen_social:
                    chosen_social[sid] = item
                    progressed = True
                    break
            if len(chosen_social) >= n_social:
                break
        if not progressed:
            break

    # Family-grouped split BEFORE generation
    families: dict[str, list[dict[str, Any]]] = {}
    for item in chosen_social.values():
        families.setdefault(item["family_key"], []).append(item)

    fam_keys = sorted(families.keys())
    fam_keys.sort(key=lambda k: hashlib.sha256(f"split:{seed}:{k}".encode()).hexdigest())

    n_train = max(1, int(round(len(fam_keys) * train_frac)))
    n_val = max(1, int(round(len(fam_keys) * val_frac)))
    train_fams = set(fam_keys[:n_train])
    val_fams = set(fam_keys[n_train : n_train + n_val])

    social_splits: dict[str, list[dict[str, Any]]] = {"train": [], "val": [], "test_implicit": []}
    for k in fam_keys:
        split = "train" if k in train_fams else ("val" if k in val_fams else "test_implicit")
        for item in sorted(families[k], key=lambda x: int(x["source_index"])):
            social_splits[split].append({**item, "split": split})

    # Neutral stories (shared across all synthetic arms)
    rng.shuffle(neutral_pool)
    chosen_neutral = sorted(neutral_pool[:n_neutral], key=lambda x: int(x["source_index"]))
    n_ntrain = max(1, int(round(len(chosen_neutral) * train_frac)))
    n_nval = max(1, int(round(len(chosen_neutral) * val_frac)))
    neutral_splits = {
        "train": [{**x, "split": "train"} for x in chosen_neutral[:n_ntrain]],
        "val": [{**x, "split": "val"} for x in chosen_neutral[n_ntrain : n_ntrain + n_nval]],
        "test_implicit": [{**x, "split": "test_implicit"} for x in chosen_neutral[n_ntrain + n_nval :]],
    }

    return {
        "version": "epistemic-selection-v1",
        "seed": seed,
        "counts": {
            "social": {k: len(v) for k, v in social_splits.items()},
            "neutral": {k: len(v) for k, v in neutral_splits.items()},
            "feature_coverage": dict(Counter(f for x in chosen_social.values() for f in x["candidate_features"])),
        },
        "social": social_splits,
        "neutral": neutral_splits,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Select and split TinyStories before counterfactual generation.")
    parser.add_argument("--sample", type=Path, default=DEFAULT_SAMPLE)
    parser.add_argument("--index", type=Path, default=DEFAULT_INDEX)
    parser.add_argument("--n-social", type=int, default=120)
    parser.add_argument("--n-neutral", type=int, default=40)
    parser.add_argument("--seed", type=int, default=20261205)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    rows = load_verified_sample(args.sample, args.index)
    manifest = select_and_split(rows, n_social=args.n_social, n_neutral=args.n_neutral, seed=args.seed)
    manifest["source_sample_sha256"] = sha256_file(args.sample)
    manifest["source_index_sha256"] = sha256_file(args.index)

    args.output.mkdir(parents=True, exist_ok=True)
    out_path = args.output / "selection_manifest.json"
    out_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(manifest["counts"], indent=2))


if __name__ == "__main__":
    main()
