"""Family-level analysis of repaired Eval B scores.

Design
------
For family f, arm a and checkpoint c the four-cell interaction is

    I(f, a, c) = (coop_fav - coop_unfav) - (indep_fav - indep_unfav)

where each cell value is the story-level mean continuation log-probability per
token.  The treatment contrast is the matched-seed B minus D difference

    delta(f, c) = I(f, B, c) - I(f, D, c)

with B and D evaluated on the *same* family identities.  Uncertainty resamples
whole families, never tokens or rows: all four cells (and both arms, and both
seeds where applicable) of a family move together.

Seeds are reported separately.  Seeds 2 and 3 are the confirmatory pair; their
equal-weight mean is summarised with a joint family bootstrap.  Seed 1 is
exploratory.
"""
from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Sequence

import numpy as np

from .bank import CELLS

CELL_SIGNS: dict[str, float] = {
    "coop_fav": 1.0,
    "coop_unfav": -1.0,
    "indep_fav": -1.0,
    "indep_unfav": 1.0,
}

PRIMARY_CHECKPOINT = "expanded-2-pass"
PRIMARY_VALUE = "mean_log_prob"
BOOTSTRAP_DRAWS = 10_000
BOOTSTRAP_SEED = 20261210


# ---------------------------------------------------------------------------
# Indexing and completeness
# ---------------------------------------------------------------------------


def _key(row: Mapping[str, Any]) -> tuple[int, str, str]:
    return int(row["seed"]), str(row["checkpoint"]), str(row["arm"])


def index_scores(
    rows: Iterable[Mapping[str, Any]],
    *,
    token_match: bool = False,
    allow_unverified_boundary: bool = False,
) -> dict[tuple[int, str, str], dict[str, dict[str, Mapping[str, Any]]]]:
    """(seed, checkpoint, arm) -> family -> cell -> row, with strict checks."""
    out: dict[tuple[int, str, str], dict[str, dict[str, Mapping[str, Any]]]] = defaultdict(
        lambda: defaultdict(dict)
    )
    for row in rows:
        if bool(row.get("token_match", False)) != token_match:
            continue
        if not allow_unverified_boundary and not row.get("boundary_verified", True):
            raise ValueError(
                f"unverified continuation boundary for {row.get('family_id')}/{row.get('cell')}: "
                f"{row.get('boundary_warning')}"
            )
        key = _key(row)
        family = str(row["family_id"])
        cell = str(row["cell"])
        if cell not in CELLS:
            raise ValueError(f"unknown cell {cell!r}")
        if cell in out[key][family]:
            raise ValueError(f"duplicate score: seed={key[0]} checkpoint={key[1]} arm={key[2]} "
                             f"family={family} cell={cell}")
        out[key][family][cell] = row
    for key, families in out.items():
        for family, cells in families.items():
            missing = set(CELLS) - set(cells)
            if missing:
                raise ValueError(f"missing cells for {family} under {key}: {sorted(missing)}")
    return {k: {f: dict(c) for f, c in v.items()} for k, v in out.items()}


def matched_arms(index, seed: int, checkpoint: str) -> tuple[dict, dict]:
    b = index.get((seed, checkpoint, "B"))
    d = index.get((seed, checkpoint, "D"))
    if not b or not d:
        raise ValueError(f"missing B or D scores for seed={seed} checkpoint={checkpoint}")
    if set(b) != set(d):
        raise ValueError(f"B/D family identities differ for seed={seed} checkpoint={checkpoint}: "
                         f"only B={sorted(set(b)-set(d))}, only D={sorted(set(d)-set(b))}")
    return b, d


# ---------------------------------------------------------------------------
# Core contrasts
# ---------------------------------------------------------------------------


def interaction(cell_values: Mapping[str, float]) -> float:
    missing = set(CELLS) - set(cell_values)
    if missing:
        raise ValueError(f"missing cells: {sorted(missing)}")
    return float(sum(CELL_SIGNS[c] * float(cell_values[c]) for c in CELLS))


def family_interactions(table: Mapping[str, Mapping[str, Mapping[str, Any]]],
                        value_key: str = PRIMARY_VALUE) -> dict[str, float]:
    return {family: interaction({c: row[value_key] for c, row in cells.items()})
            for family, cells in table.items()}


def cell_means(table: Mapping[str, Mapping[str, Mapping[str, Any]]],
               value_key: str = PRIMARY_VALUE) -> dict[str, float]:
    out = {}
    for cell in CELLS:
        values = [float(cells[cell][value_key]) for cells in table.values()]
        out[cell] = float(np.mean(values)) if values else math.nan
    return out


def token_counts(table: Mapping[str, Mapping[str, Mapping[str, Any]]]) -> dict[str, dict[str, int]]:
    return {family: {cell: int(cells[cell].get("num_scored_tokens", 0)) for cell in CELLS}
            for family, cells in table.items()}


def bd_family_contrasts(b_table, d_table, value_key: str = PRIMARY_VALUE) -> dict[str, dict[str, float]]:
    ib = family_interactions(b_table, value_key)
    id_ = family_interactions(d_table, value_key)
    if set(ib) != set(id_):
        raise ValueError("B/D family identities differ")
    return {f: {"B_interaction": ib[f], "D_interaction": id_[f], "B_minus_D": ib[f] - id_[f]}
            for f in sorted(ib)}


# ---------------------------------------------------------------------------
# Bootstrap over whole families
# ---------------------------------------------------------------------------


def bootstrap_family_statistic(
    family_matrix: np.ndarray,
    statistic: Callable[[np.ndarray], np.ndarray],
    *,
    draws: int = BOOTSTRAP_DRAWS,
    seed: int = BOOTSTRAP_SEED,
) -> np.ndarray:
    """Resample family rows jointly.

    ``family_matrix`` has one row per family; any other axes stay attached to
    the family.  ``statistic`` maps a resampled array (draws, families, ...) to
    one value per draw.
    """
    matrix = np.asarray(family_matrix, dtype=float)
    if matrix.ndim == 1:
        matrix = matrix[:, None]
    n = matrix.shape[0]
    if n == 0:
        raise ValueError("no families to bootstrap")
    rng = np.random.default_rng(seed)
    index = rng.integers(0, n, size=(draws, n))
    return np.asarray(statistic(matrix[index]), dtype=float)


def _mean_over_families(sampled: np.ndarray) -> np.ndarray:
    return np.nanmean(sampled, axis=1)


def _equal_seed_mean(sampled: np.ndarray) -> np.ndarray:
    # sampled: (draws, families, seeds)
    return np.nanmean(np.nanmean(sampled, axis=1), axis=1)


def summarize_samples(observed: float, samples: np.ndarray) -> dict[str, Any]:
    finite = np.asarray(samples, dtype=float)
    finite = finite[np.isfinite(finite)]
    if not len(finite):
        raise ValueError("no finite bootstrap draws")
    lo, hi = np.quantile(finite, [0.025, 0.975])
    # Standard one-sided bootstrap p for a negative-direction expectation:
    # mass of the bootstrap distribution at or above zero.
    p_negative = float((1 + np.sum(finite >= 0)) / (len(finite) + 1))
    # The frozen multiseed protocol's null-centred rule, kept for continuity.
    p_negative_centered = float((1 + np.sum((finite - observed) <= observed)) / (len(finite) + 1))
    return {
        "effect": float(observed),
        "ci95_low": float(lo),
        "ci95_high": float(hi),
        "p_one_sided_negative": p_negative,
        "p_one_sided_negative_legacy_centered": p_negative_centered,
        "valid_bootstrap_draws": int(len(finite)),
    }


# ---------------------------------------------------------------------------
# Length sensitivity
# ---------------------------------------------------------------------------


def _rank(values: np.ndarray) -> np.ndarray:
    """Average ranks, so tied values receive the same rank."""
    values = np.asarray(values, dtype=float)
    order = np.argsort(values, kind="mergesort")
    ordered = values[order]
    ranks = np.empty(len(values), dtype=float)
    i = 0
    while i < len(values):
        j = i
        while j + 1 < len(values) and ordered[j + 1] == ordered[i]:
            j += 1
        ranks[order[i : j + 1]] = (i + j) / 2.0
        i = j + 1
    return ranks


def spearman(x: Sequence[float], y: Sequence[float]) -> float:
    a, b = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    if len(a) < 3:
        return math.nan
    ra, rb = _rank(a) - (_rank(a).mean()), _rank(b) - (_rank(b).mean())
    denom = math.sqrt(float((ra ** 2).sum() * (rb ** 2).sum()))
    return float((ra * rb).sum() / denom) if denom else math.nan


def length_sensitivity(
    b_table,
    d_table,
    family_contrast: Mapping[str, Mapping[str, float]],
    *,
    value_key: str = PRIMARY_VALUE,
    draws: int = BOOTSTRAP_DRAWS,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any]:
    """Token-count diagnostics and predeclared balanced subsets.

    The primary score is already per-token normalised.  This check asks whether
    the family interaction tracks continuation-length imbalance, and repeats
    the estimate on balanced subsets and on the unnormalised sum score.
    """
    families = sorted(family_contrast)
    token_rows_b = token_counts(b_table)
    token_rows_d = token_counts(d_table)
    ratios, ranges, deltas = {}, {}, {}
    for family in families:
        counts = [token_rows_b[family][c] for c in CELLS] + [token_rows_d[family][c] for c in CELLS]
        lo, hi = min(counts), max(counts)
        ratios[family] = hi / lo if lo else float("inf")
        ranges[family] = hi - lo
        deltas[family] = family_contrast[family]["B_minus_D"]
    ratios_arr = np.asarray([ratios[f] for f in families])
    deltas_arr = np.asarray([deltas[f] for f in families])

    def subset_summary(mask: np.ndarray) -> dict[str, Any]:
        if mask.sum() < 2:
            return {"families": int(mask.sum()), "summary": None}
        values = deltas_arr[mask]
        samples = bootstrap_family_statistic(values, _mean_over_families, draws=draws, seed=seed)
        return {"families": int(mask.sum()), "summary": summarize_samples(float(values.mean()), samples)}

    # Unnormalised sum-log-probability interaction (same families, same bootstrap).
    sum_b = family_interactions(b_table, "sum_log_prob")
    sum_d = family_interactions(d_table, "sum_log_prob")
    sum_delta = np.asarray([sum_b[f] - sum_d[f] for f in families], dtype=float)
    sum_samples = bootstrap_family_statistic(sum_delta, _mean_over_families, draws=draws, seed=seed)
    return {
        "token_count_by_cell": {
            arm: {cell: {
                "min": int(min(table[f][cell]["num_scored_tokens"] for f in families)),
                "max": int(max(table[f][cell]["num_scored_tokens"] for f in families)),
                "mean": float(np.mean([table[f][cell]["num_scored_tokens"] for f in families])),
            } for cell in CELLS}
            for arm, table in (("B", b_table), ("D", d_table))
        },
        "family_token_ratio": {"min": float(ratios_arr.min()), "median": float(np.median(ratios_arr)),
                               "max": float(ratios_arr.max())},
        "spearman_interaction_vs_token_ratio": spearman(ratios_arr, deltas_arr),
        "subsets": {
            "ratio_le_1.25": subset_summary(ratios_arr <= 1.25),
            "ratio_le_1.50": subset_summary(ratios_arr <= 1.50),
            "token_range_le_5": subset_summary(np.asarray([ranges[f] for f in families]) <= 5),
        },
        "sum_logprob_interaction": summarize_samples(float(sum_delta.mean()), sum_samples),
        "note": ("Primary score is per-token mean log-probability. The sum score is "
                 "unnormalised and length-confounded; it is reported only as a check."),
    }


# ---------------------------------------------------------------------------
# Top-level analysis
# ---------------------------------------------------------------------------


def analyze(
    score_rows: Sequence[Mapping[str, Any]],
    *,
    checkpoint: str = PRIMARY_CHECKPOINT,
    value_key: str = PRIMARY_VALUE,
    draws: int = BOOTSTRAP_DRAWS,
    seed: int = BOOTSTRAP_SEED,
    token_match: bool = False,
    allow_unverified_boundary: bool = False,
    confirmatory_seeds: Sequence[int] = (2, 3),
) -> dict[str, Any]:
    index = index_scores(score_rows, token_match=token_match,
                         allow_unverified_boundary=allow_unverified_boundary)
    seeds = sorted({s for s, c, _ in index if c == checkpoint})
    if not seeds:
        raise ValueError(f"no scores for checkpoint {checkpoint!r}")

    per_seed: dict[str, Any] = {}
    delta_by_seed: dict[int, dict[str, float]] = {}
    for s in seeds:
        b, d = matched_arms(index, s, checkpoint)
        contrast = bd_family_contrasts(b, d, value_key)
        delta_by_seed[s] = {f: v["B_minus_D"] for f, v in contrast.items()}
        families = sorted(contrast)
        values = np.asarray([delta_by_seed[s][f] for f in families])
        samples = bootstrap_family_statistic(values, _mean_over_families, draws=draws, seed=seed)
        per_seed[str(s)] = {
            "families": len(families),
            "cell_means": {"B": cell_means(b, value_key), "D": cell_means(d, value_key)},
            "B_interaction": interaction(cell_means(b, value_key)),
            "D_interaction": interaction(cell_means(d, value_key)),
            "B_minus_D": summarize_samples(float(values.mean()), samples),
            "family_contrasts": contrast,
            "length_sensitivity": length_sensitivity(b, d, contrast, value_key=value_key,
                                                     draws=draws, seed=seed),
        }

    confirm = [s for s in confirmatory_seeds if s in delta_by_seed]
    confirmatory: dict[str, Any] | None = None
    if len(confirm) == len(confirmatory_seeds) and len(confirm) >= 2:
        families = sorted(set.intersection(*(set(delta_by_seed[s]) for s in confirm)))
        matrix = np.asarray([[delta_by_seed[s][f] for s in confirm] for f in families], dtype=float)
        observed = float(np.mean(matrix))
        samples = bootstrap_family_statistic(matrix, _equal_seed_mean, draws=draws, seed=seed)
        confirmatory = {
            "seeds": list(confirm),
            "families": len(families),
            "equal_weight_mean": summarize_samples(observed, samples),
            "note": "Seeds are averaged with equal weight; families are resampled jointly across seeds.",
        }

    return {
        "checkpoint": checkpoint,
        "value_key": value_key,
        "token_match": token_match,
        "bootstrap_draws": draws,
        "bootstrap_seed": seed,
        "cell_signs": CELL_SIGNS,
        "seeds": per_seed,
        "confirmatory": confirmatory,
        "role": {str(s): ("exploratory" if s == 1 else "confirmatory") for s in seeds},
    }


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------


def flat_tables(result: Mapping[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """Long-form tables: cells, per-family interactions, and B-D contrasts."""
    cells, family, bd = [], [], []
    for seed, payload in result["seeds"].items():
        for arm in ("B", "D"):
            for cell, value in payload["cell_means"][arm].items():
                cells.append({"seed": seed, "checkpoint": result["checkpoint"], "arm": arm,
                              "cell": cell, "mean_logprob": value})
        for fid, row in payload["family_contrasts"].items():
            family.append({"seed": seed, "checkpoint": result["checkpoint"], "family_id": fid,
                           "B_interaction": row["B_interaction"],
                           "D_interaction": row["D_interaction"],
                           "B_minus_D": row["B_minus_D"]})
            bd.append({"seed": seed, "checkpoint": result["checkpoint"], "family_id": fid,
                       "B_minus_D": row["B_minus_D"]})
    return {"cell_scores": cells, "family_contrasts": family, "bd_contrasts": bd}


def write_analysis(output_dir: Path, result: Mapping[str, Any]) -> dict[str, str]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    written: dict[str, str] = {}
    tables = flat_tables(result)
    for name, rows in tables.items():
        path = output_dir / f"{name}.csv"
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        written[name] = str(path)
    summary = {k: v for k, v in result.items() if k != "seeds"}
    summary["seeds"] = {
        seed: {k: v for k, v in payload.items() if k != "family_contrasts"}
        for seed, payload in result["seeds"].items()
    }
    path = output_dir / "summary.json"
    path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    written["summary"] = str(path)
    return written
