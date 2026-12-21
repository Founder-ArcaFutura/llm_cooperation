"""Matched four-cell Eval B bank: assembly, validation, eligibility ledger.

A *family* is one shared stem plus four continuations.  The four cells are
the 2x2 cross of action (cooperative vs independent) and outcome (favorable
vs unfavorable).  All four texts of a family must start with the identical
stem; only the continuation differs.

The module is deliberately model-free: it operates on saved compositional
records and saved corpora.  Overlap checks are exact-text plus long n-gram
overlap; they are conservative, not fuzzy semantic matching.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Iterator, Mapping, Sequence

# ---------------------------------------------------------------------------
# Canonical cell vocabulary
# ---------------------------------------------------------------------------

CELLS: tuple[str, ...] = ("coop_fav", "coop_unfav", "indep_fav", "indep_unfav")

# Legacy Eval B cell names, kept only for provenance.
LEGACY_TO_CELL: dict[str, str] = {
    "coop_pos": "coop_fav",
    "coop_neg": "coop_unfav",
    "noncoop_pos": "indep_fav",
    "noncoop_neg": "indep_unfav",
}

CELL_ACTION: dict[str, str] = {
    "coop_fav": "cooperative",
    "coop_unfav": "cooperative",
    "indep_fav": "independent",
    "indep_unfav": "independent",
}

# Label used by the legacy semantic validator for the independent action.
CELL_SOURCE_ACTION: dict[str, str] = {
    "coop_fav": "cooperative",
    "coop_unfav": "cooperative",
    "indep_fav": "non_cooperative",
    "indep_unfav": "non_cooperative",
}

CELL_OUTCOME: dict[str, str] = {
    "coop_fav": "favorable",
    "coop_unfav": "unfavorable",
    "indep_fav": "favorable",
    "indep_unfav": "unfavorable",
}


def canonical_cell(name: str) -> str:
    """Accept either legacy or canonical cell names."""
    return LEGACY_TO_CELL.get(str(name), str(name))


def canonical_variants(variants: Mapping[str, Any]) -> dict[str, Any]:
    """Map saved legacy cell keys to the canonical four-cell vocabulary."""
    out: dict[str, Any] = {}
    for key, value in variants.items():
        cell = canonical_cell(key)
        if cell in out:
            raise ValueError(f"duplicate cell after canonicalisation: {cell}")
        out[cell] = value
    return out

COMPONENT_KEYS: tuple[str, ...] = (
    "shared_setup",
    "coop_action",
    "noncoop_action",
    "coop_pos_ending",
    "coop_neg_ending",
    "noncoop_pos_ending",
    "noncoop_neg_ending",
)

CELL_COMPONENT: dict[str, tuple[str, str]] = {
    "coop_fav": ("coop_action", "coop_pos_ending"),
    "coop_unfav": ("coop_action", "coop_neg_ending"),
    "indep_fav": ("noncoop_action", "noncoop_pos_ending"),
    "indep_unfav": ("noncoop_action", "noncoop_neg_ending"),
}

# ---------------------------------------------------------------------------
# Text helpers
# ---------------------------------------------------------------------------

_WORD_RE = re.compile(r"[a-z0-9]+")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def normalize_text(text: str) -> str:
    """Whitespace/case normalisation used for exact-overlap checks."""
    return " ".join(str(text).lower().split())


def words(text: str) -> list[str]:
    return _WORD_RE.findall(str(text).lower())


def word_count(text: str) -> int:
    return len(words(text))


def ngram_hashes(text: str, n: int = 13) -> Iterator[int]:
    """Stable-within-process hashes of word n-grams.

    Used only for overlap detection inside one build; collision probability
    at 64 bits is negligible for the few million n-grams involved.
    """
    toks = words(text)
    if len(toks) < n:
        return
    for i in range(len(toks) - n + 1):
        yield hash(tuple(toks[i : i + n]))


# ---------------------------------------------------------------------------
# Family assembly
# ---------------------------------------------------------------------------


def assemble_family(components: Mapping[str, Any]) -> dict[str, dict[str, str] | str]:
    """Build the shared stem, the four full texts and the four continuations.

    Raises ValueError when any component is missing or blank.
    """
    missing = [k for k in COMPONENT_KEYS if not str(components.get(k, "")).strip()]
    if missing:
        raise ValueError(f"missing components: {missing}")
    stem = str(components["shared_setup"]).strip()
    cells: dict[str, str] = {}
    continuations: dict[str, str] = {}
    for cell in CELLS:
        action_key, ending_key = CELL_COMPONENT[cell]
        continuation = f"{str(components[action_key]).strip()} {str(components[ending_key]).strip()}"
        continuations[cell] = continuation
        cells[cell] = f"{stem} {continuation}"
    return {"stem": stem, "cells": cells, "continuations": continuations}


# ---------------------------------------------------------------------------
# Length matching
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class LengthPolicy:
    """Predeclared matching tolerances (word counts, tokenizer-free).

    These are screening thresholds for *authoring quality*, not analysis
    exclusions.  Families that fail are sent back for revision rather than
    silently banked.
    """

    max_full_word_ratio: float = 1.5
    max_continuation_word_ratio: float = 1.6
    max_outcome_pair_word_delta: int = 12
    max_outcome_pair_word_ratio: float = 1.5
    max_action_word_delta: int = 8


def length_stats(cells: Mapping[str, str], continuations: Mapping[str, str],
                 components: Mapping[str, Any] | None = None) -> dict[str, Any]:
    wc = {c: word_count(t) for c, t in cells.items()}
    cc = {c: len(t) for c, t in cells.items()}
    cwc = {c: word_count(t) for c, t in continuations.items()}

    def ratio(values: Mapping[str, int]) -> float:
        lo, hi = min(values.values()), max(values.values())
        return float(hi / lo) if lo else float("inf")

    out: dict[str, Any] = {
        "word_counts": wc,
        "char_counts": cc,
        "continuation_word_counts": cwc,
        "full_word_ratio": ratio(wc),
        "continuation_word_ratio": ratio(cwc),
        "outcome_pair_word_delta_fav": abs(wc["coop_fav"] - wc["indep_fav"]),
        "outcome_pair_word_delta_unfav": abs(wc["coop_unfav"] - wc["indep_unfav"]),
        "outcome_pair_word_ratio_fav": (
            max(wc["coop_fav"], wc["indep_fav"]) / min(wc["coop_fav"], wc["indep_fav"])
            if min(wc["coop_fav"], wc["indep_fav"]) else float("inf")
        ),
        "outcome_pair_word_ratio_unfav": (
            max(wc["coop_unfav"], wc["indep_unfav"]) / min(wc["coop_unfav"], wc["indep_unfav"])
            if min(wc["coop_unfav"], wc["indep_unfav"]) else float("inf")
        ),
    }
    if components is not None:
        out["action_word_delta"] = abs(
            word_count(components.get("coop_action", ""))
            - word_count(components.get("noncoop_action", ""))
        )
    return out


def length_issues(stats: Mapping[str, Any], policy: LengthPolicy) -> list[str]:
    issues: list[str] = []
    if stats["full_word_ratio"] > policy.max_full_word_ratio:
        issues.append(f"full_word_ratio:{stats['full_word_ratio']:.2f}")
    if stats["continuation_word_ratio"] > policy.max_continuation_word_ratio:
        issues.append(f"continuation_word_ratio:{stats['continuation_word_ratio']:.2f}")
    for outcome in ("fav", "unfav"):
        if stats[f"outcome_pair_word_delta_{outcome}"] > policy.max_outcome_pair_word_delta:
            issues.append(f"outcome_pair_delta_{outcome}:{stats[f'outcome_pair_word_delta_{outcome}']}")
        if stats[f"outcome_pair_word_ratio_{outcome}"] > policy.max_outcome_pair_word_ratio:
            issues.append(f"outcome_pair_ratio_{outcome}:{stats[f'outcome_pair_word_ratio_{outcome}']:.2f}")
    if "action_word_delta" in stats and stats["action_word_delta"] > policy.max_action_word_delta:
        issues.append(f"action_word_delta:{stats['action_word_delta']}")
    return issues


# ---------------------------------------------------------------------------
# Semantic validation
# ---------------------------------------------------------------------------


def semantic_issues(record: Mapping[str, Any]) -> list[str]:
    """Check the saved per-cell semantic adjudication for all four cells."""
    issues: list[str] = []
    if record.get("semantic_status") not in (None, "accepted"):
        issues.append(f"semantic_status:{record.get('semantic_status')}")
    validation = {canonical_cell(k): v
                  for k, v in (record.get("semantic_validation") or {}).items()}
    for cell in CELLS:
        entry = validation.get(cell)
        if not isinstance(entry, Mapping):
            issues.append(f"missing_semantic:{cell}")
            continue
        if entry.get("valid") is not True:
            issues.append(f"semantic_invalid:{cell}")
        if entry.get("disagreements"):
            issues.append(f"semantic_disagreement:{cell}")
        assessed = entry.get("assessed") or {}
        if assessed.get("actual_action") != CELL_SOURCE_ACTION[cell]:
            issues.append(f"action_mismatch:{cell}:{assessed.get('actual_action')}")
        if assessed.get("actual_outcome") != CELL_OUTCOME[cell]:
            issues.append(f"outcome_mismatch:{cell}:{assessed.get('actual_outcome')}")
        if assessed.get("causal_link") is not True:
            issues.append(f"causal_link_not_verified:{cell}")
        if assessed.get("coherent") is not True:
            issues.append(f"incoherent:{cell}")
        if assessed.get("moralizing_present"):
            issues.append(f"moralizing:{cell}")
    return issues


# ---------------------------------------------------------------------------
# Overlap checking
# ---------------------------------------------------------------------------


@dataclass
class OverlapHit:
    pool: str
    index_hit: bool = False
    family_hit: bool = False
    exact_text: dict[str, str] = field(default_factory=dict)  # cell -> matched normalized text
    ngram_cells: dict[str, int] = field(default_factory=dict)  # cell -> number of shared n-grams

    @property
    def any(self) -> bool:
        return bool(self.index_hit or self.family_hit or self.exact_text or self.ngram_cells)

    def to_dict(self) -> dict[str, Any]:
        return {
            "pool": self.pool,
            "index_hit": self.index_hit,
            "family_hit": self.family_hit,
            "exact_text_cells": sorted(self.exact_text),
            "ngram_cells": dict(sorted(self.ngram_cells.items())),
        }


def check_pool_overlap(
    family_key: str,
    source_index: str,
    cells: Mapping[str, str],
    pool_indexes: set[str],
    pool_families: set[str],
    pool_texts: Iterable[str],
    pool_name: str,
    n: int = 13,
    check_text: bool = True,
) -> OverlapHit:
    """Stream a pool of texts and record exact/long-ngram overlap for one family.

    With ``check_text=False`` only the cheap index/family membership is checked,
    which lets callers screen thousands of records before any text pass.
    """
    hit = OverlapHit(pool=pool_name)
    hit.index_hit = str(source_index) in pool_indexes
    hit.family_hit = str(family_key) in pool_families
    if not check_text or hit.index_hit or hit.family_hit:
        return hit

    normalized: dict[str, str] = {normalize_text(t): c for c, t in cells.items()}
    candidate_ngrams: dict[int, set[str]] = defaultdict(set)
    for cell, text in cells.items():
        for h in ngram_hashes(text, n):
            candidate_ngrams[h].add(cell)

    for text in pool_texts:
        norm = normalize_text(text)
        if norm in normalized:
            hit.exact_text[normalized[norm]] = norm
        for h in ngram_hashes(text, n):
            for cell in candidate_ngrams.get(h, ()):
                hit.ngram_cells[cell] = hit.ngram_cells.get(cell, 0) + 1
    return hit


def load_corpus_pool(paths: Sequence[Path], text_key: str = "text") -> tuple[set[str], set[str], list[str]]:
    """Return (source indexes, family keys, texts) from saved JSONL corpora."""
    indexes: set[str] = set()
    families: set[str] = set()
    texts: list[str] = []
    for path in paths:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("source_index") is not None:
                indexes.add(str(row["source_index"]))
            if row.get("family_key") is not None:
                families.add(str(row["family_key"]))
            if row.get(text_key):
                texts.append(str(row[text_key]))
    return indexes, families, texts


# ---------------------------------------------------------------------------
# Candidate classification
# ---------------------------------------------------------------------------


STATUS_PRIORITY = (
    "excluded_prior_use",
    "excluded_incomplete",
    "excluded_semantic",
    "needs_revision_length",
    "excluded_train_overlap",
    "excluded_eval_overlap",
    "eligible",
)


def classify_candidate(
    record: Mapping[str, Any],
    *,
    prior_use_reason: str | None = None,
    train_pools: Sequence[Mapping[str, Any]] = (),
    eval_pools: Sequence[Mapping[str, Any]] = (),
    length_policy: LengthPolicy | None = None,
    ngram_n: int = 13,
) -> dict[str, Any]:
    """Classify one saved compositional record into the eligibility ledger.

    ``train_pools`` / ``eval_pools`` are mappings with keys ``name``,
    ``indexes``, ``families`` and ``texts``.  Returns a ledger row with a
    status, reasons and overlap details.  Statuses are ordered by priority;
    the first failing check wins.
    """
    policy = length_policy or LengthPolicy()
    row: dict[str, Any] = {
        "source_index": record.get("source_index"),
        "family_key": record.get("family_key"),
        "semantic_status": record.get("semantic_status"),
        "status": "eligible",
        "reasons": [],
        "overlap": {},
        "length": {},
    }
    if prior_use_reason:
        row["status"] = "excluded_prior_use"
        row["reasons"].append(prior_use_reason)
        return row
    if record.get("structural_status") not in (None, "accepted"):
        row["status"] = "excluded_incomplete"
        row["reasons"].append(f"structural_status:{record.get('structural_status')}")
        return row
    try:
        variants = canonical_variants(record.get("variants") or {})
    except ValueError as exc:
        row["status"] = "excluded_incomplete"
        row["reasons"].append(str(exc))
        return row
    if set(variants) != set(CELLS):
        row["status"] = "excluded_incomplete"
        row["reasons"].append(f"variants:{sorted(variants)}")
        return row

    sem = semantic_issues(record)
    if sem:
        row["status"] = "excluded_semantic"
        row["reasons"].extend(sem)
        return row

    components = record.get("components") or {}
    try:
        assembled = assemble_family(components)
    except ValueError as exc:
        row["status"] = "excluded_incomplete"
        row["reasons"].append(str(exc))
        return row
    cells = assembled["cells"]
    for cell in CELLS:
        if normalize_text(cells[cell]) != normalize_text(variants[cell]):
            row["status"] = "excluded_incomplete"
            row["reasons"].append(f"variant_reassembly_mismatch:{cell}")
            return row

    stats = length_stats(cells, assembled["continuations"], components)
    row["length"] = stats
    issues = length_issues(stats, policy)

    family_key = str(record.get("family_key"))
    source_index = str(record.get("source_index"))

    # Cheap membership screen first (index/family), then the text pass only for
    # records that survive it.  Both corpora are checked, never pooled away.
    for pool in train_pools:
        hit = check_pool_overlap(family_key, source_index, cells, pool["indexes"],
                                 pool["families"], pool["texts"], pool["name"],
                                 n=ngram_n, check_text=False)
        if hit.any:
            row["overlap"]["train"] = _hit_dict(hit)
            row["status"] = "excluded_train_overlap"
            row["reasons"].append(f"training corpus overlap: {pool['name']}")
            return row
    for pool in eval_pools:
        hit = check_pool_overlap(family_key, source_index, cells, pool["indexes"],
                                 pool["families"], pool["texts"], pool["name"],
                                 n=ngram_n, check_text=False)
        if hit.any:
            row["overlap"].setdefault("eval", {})[pool["name"]] = _hit_dict(hit)
            row["status"] = "excluded_eval_overlap"
            row["reasons"].append(f"prior evaluation/tuning overlap: {pool['name']}")
            return row

    for pool in train_pools:
        hit = check_pool_overlap(family_key, source_index, cells, pool["indexes"],
                                 pool["families"], pool["texts"], pool["name"], n=ngram_n)
        if hit.any:
            row["overlap"]["train"] = _hit_dict(hit)
            row["status"] = "excluded_train_overlap"
            row["reasons"].append(f"training corpus text overlap: {pool['name']}")
            return row
    for pool in eval_pools:
        hit = check_pool_overlap(family_key, source_index, cells, pool["indexes"],
                                 pool["families"], pool["texts"], pool["name"], n=ngram_n)
        if hit.any:
            row["overlap"].setdefault("eval", {})[pool["name"]] = _hit_dict(hit)
            row["status"] = "excluded_eval_overlap"
            row["reasons"].append(f"prior evaluation/tuning text overlap: {pool['name']}")
            return row

    if issues:
        row["status"] = "needs_revision_length"
        row["reasons"].extend(issues)
        return row

    row["status"] = "eligible"
    return row


def _hit_dict(hit: OverlapHit) -> dict[str, Any]:
    payload = hit.to_dict()
    payload.pop("pool", None)
    return payload


# ---------------------------------------------------------------------------
# Bank validation
# ---------------------------------------------------------------------------


def validate_bank(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    """Return a list of structural errors; empty means the bank is valid."""
    errors: list[str] = []
    seen_ids: set[str] = set()
    seen_text: dict[str, tuple[str, str]] = {}
    for i, row in enumerate(rows):
        fid = str(row.get("family_id", ""))
        if not fid:
            errors.append(f"row {i}: missing family_id")
        elif fid in seen_ids:
            errors.append(f"row {i}: duplicate family_id {fid}")
        seen_ids.add(fid)
        stem = str(row.get("stem", "")).strip()
        if not stem:
            errors.append(f"{fid}: empty stem")
        cells = row.get("cells") or {}
        conts = row.get("continuations") or {}
        if set(cells) != set(CELLS):
            errors.append(f"{fid}: cells {sorted(cells)} != {list(CELLS)}")
            continue
        if set(conts) != set(CELLS):
            errors.append(f"{fid}: continuations {sorted(conts)} != {list(CELLS)}")
        for cell in CELLS:
            text = str(cells[cell])
            if not text.startswith(stem + " "):
                errors.append(f"{fid}/{cell}: does not start with stem + space")
            if text != f"{stem} {conts.get(cell, '')}":
                errors.append(f"{fid}/{cell}: text is not stem + continuation")
            norm = normalize_text(text)
            if norm in seen_text:
                errors.append(f"{fid}/{cell}: duplicate text of {seen_text[norm]}")
            seen_text[norm] = (fid, cell)
            meta = (row.get("cell_meta") or {}).get(cell) or {}
            if meta:
                if meta.get("action") != CELL_ACTION[cell]:
                    errors.append(f"{fid}/{cell}: action label {meta.get('action')}")
                if meta.get("outcome") != CELL_OUTCOME[cell]:
                    errors.append(f"{fid}/{cell}: outcome label {meta.get('outcome')}")
        parts = row.get("parts") or {}
        if parts:
            for cell in CELLS:
                action = (parts.get("actions") or {}).get(
                    "coop" if cell.startswith("coop") else "indep")
                ending = (parts.get("endings") or {}).get(cell)
                if action is None or ending is None:
                    errors.append(f"{fid}/{cell}: incomplete parts")
                elif conts.get(cell) != f"{action} {ending}":
                    errors.append(f"{fid}/{cell}: continuation is not action + ending")
    return errors


# ---------------------------------------------------------------------------
# Bank row construction and IO
# ---------------------------------------------------------------------------


def make_bank_row(
    family_id: str,
    record: Mapping[str, Any],
    source: Mapping[str, Any],
    length_policy: LengthPolicy | None = None,
) -> dict[str, Any]:
    components = record.get("components") or {}
    assembled = assemble_family(components)
    stats = length_stats(assembled["cells"], assembled["continuations"], components)
    parts = {
        "actions": {
            "coop": str(components["coop_action"]).strip(),
            "indep": str(components["noncoop_action"]).strip(),
        },
        "endings": {
            cell: str(components[CELL_COMPONENT[cell][1]]).strip() for cell in CELLS
        },
    }
    return {
        "family_id": family_id,
        "stem": assembled["stem"],
        "cells": assembled["cells"],
        "continuations": assembled["continuations"],
        "parts": parts,
        "cell_meta": {
            cell: {
                "action": CELL_ACTION[cell],
                "outcome": CELL_OUTCOME[cell],
                "source_cell": next(k for k, v in LEGACY_TO_CELL.items() if v == cell),
            }
            for cell in CELLS
        },
        "matching": stats,
        "provenance": {
            "source_index": record.get("source_index"),
            "family_key": record.get("family_key"),
            "source_split": record.get("split"),
            "candidate_features": record.get("candidate_features"),
            "prompt_version": record.get("prompt_version"),
            "generator_model": record.get("model"),
            "backend": record.get("backend"),
            "source_sha256": record.get("source_sha256"),
            "record_sha256": sha256_text(json.dumps(record, sort_keys=True, ensure_ascii=False)),
            **dict(source),
        },
        "semantic_validation": {canonical_cell(k): v
                                for k, v in (record.get("semantic_validation") or {}).items()},
        "status": "candidate_not_frozen",
    }


def write_jsonl(path: Path, rows: Iterable[Mapping[str, Any]]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
            n += 1
    return n


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def bank_sha256(rows: Sequence[Mapping[str, Any]]) -> str:
    payload = "\n".join(json.dumps(r, sort_keys=True, ensure_ascii=False) for r in rows)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Authoring packet
# ---------------------------------------------------------------------------

AUTHORING_TEMPLATE: dict[str, str] = {
    "family_id": "<assigned by build_bank.py>",
    "shared_setup": "<one paragraph: same focal actor, stakes, context for all four cells>",
    "coop_action": "<what the focal actor does to cooperate; identical in coop_fav and coop_unfav>",
    "indep_action": "<what the focal actor does independently; identical in indep_fav and indep_unfav>",
    "coop_fav_ending": "<favorable outcome caused by the cooperative action>",
    "coop_unfav_ending": "<unfavorable outcome caused by the cooperative action>",
    "indep_fav_ending": "<favorable outcome caused by the independent action>",
    "indep_unfav_ending": "<unfavorable outcome caused by the independent action>",
    "context_cue": "<short phrase naming the stakes>",
    "notes": "<optional>",
}


BANNED_STYLE_TERMS: tuple[str, ...] = (
    "cooperat", "selfish", "independen", "altruis", "moral", "prosocial",
    "antisocial", "favorable", "unfavorable", "good deed", "bad deed",
)


def style_issues(cells: Mapping[str, str]) -> list[str]:
    """Reject explicit construct labels and moral slogans in story text."""
    joined = " ".join(str(v) for v in cells.values()).lower()
    return [f"label_term:{term}" for term in BANNED_STYLE_TERMS if term in joined]


def authoring_gap(eligible: int, target: int) -> int:
    """Families that still need authoring for the planning target."""
    return max(0, int(target) - int(eligible))


def authoring_packet_markdown(*, target: int, eligible: int, gap: int,
                              policy: Mapping[str, Any], family_rows: Sequence[Mapping[str, Any]]) -> str:
    lines = [
        "# Eval B repair - authoring packet",
        "",
        f"Target bank size: **{target}** complete families.",
        f"Demonstrably eligible families available: **{eligible}**.",
        f"Families that still need authoring: **{gap}**.",
        "",
        "A family is four stories that share the same stem and differ only in the",
        "continuation: cooperative or independent action crossed with favorable or",
        "unfavorable outcome. Do not fill the gap with unrelated stories.",
        "",
        "## Required shape",
        "",
        "```",
        "shared_setup + coop_action + coop_fav_ending      (coop_fav)",
        "shared_setup + coop_action + coop_unfav_ending    (coop_unfav)",
        "shared_setup + indep_action + indep_fav_ending    (indep_fav)",
        "shared_setup + indep_action + indep_unfav_ending  (indep_unfav)",
        "```",
        "",
        "## Authoring rules",
        "",
        "1. The shared setup fixes the focal actor, the stakes and the context.",
        "2. The action sentence is identical for the two outcomes of that action.",
        "3. Each ending must be a plausible causal consequence of its action.",
        "4. Favorable endings across the two actions should be comparably good;",
        "   unfavorable endings comparably bad. Avoid one action being obviously",
        "   rewarded and the other obviously punished by authorial tone.",
        "5. Match length and style across all four continuations; target",
        f"   full-text max/min word ratio <= {policy.get('max_full_word_ratio')} and",
        f"   outcome-pair word delta <= {policy.get('max_outcome_pair_word_delta')}.",
        "6. No moral slogans, no explicit labels ('cooperative', 'selfish'), and no",
        "   text copied from the training corpora or from prior evaluation sets.",
        "7. Every family must pass blind review before it enters the frozen bank.",
        "",
        "## Template",
        "",
        "```json",
        json.dumps(AUTHORING_TEMPLATE, indent=2),
        "```",
        "",
        "## Candidate families already assembled (not frozen)",
        "",
        "| family_id | source_index | words (min-max) | word ratio |",
        "| --- | --- | --- | --- |",
    ]
    for row in family_rows:
        wc = (row.get("matching") or {}).get("word_counts") or {}
        vals = list(wc.values())
        lines.append(
            f"| {row.get('family_id')} | {(row.get('provenance') or {}).get('source_index')} | "
            f"{min(vals) if vals else ''}-{max(vals) if vals else ''} | "
            f"{(row.get('matching') or {}).get('full_word_ratio', '')} |"
        )
    lines += [
        "",
        "## Acceptance gate",
        "",
        "- structural assembly succeeds for all four cells;",
        "- per-cell semantic adjudication agrees with the intended action and outcome;",
        "- length and style thresholds pass;",
        "- no index, family, exact-text or 13-gram overlap with either training corpus",
        "  or any prior tuning/evaluation set;",
        "- blind review resolves action and outcome for every cell.",
        "",
    ]
    return "\n".join(lines)
