"""Tests for family-level Eval B analysis: sign, completeness, length sensitivity."""
from __future__ import annotations

import math

import pytest

from llm_cooperation.eval_b_repair.analysis import (
    CELL_SIGNS,
    analyze,
    interaction,
    summarize_samples,
)
from llm_cooperation.eval_b_repair.bank import CELLS


def score_row(family, cell, arm, seed, mean, tokens=10, checkpoint="expanded-2-pass", token_match=False):
    return {
        "family_id": family,
        "cell": cell,
        "arm": arm,
        "seed": seed,
        "checkpoint": checkpoint,
        "token_match": token_match,
        "mean_log_prob": float(mean),
        "sum_log_prob": float(mean) * tokens,
        "num_scored_tokens": tokens,
        "boundary_verified": True,
    }


def family_scores(family, arm, seed, values, tokens=None):
    tokens = tokens or {}
    return [score_row(family, cell, arm, seed, values[cell], tokens.get(cell, 10))
            for cell in CELLS]


def synthetic_rows(*, b_interaction=0.2, d_interaction=0.05, n_families=6, seeds=(2, 3),
                   tokens=None):
    """Give every family the same interaction through the signed cell sum."""
    rows = []
    for seed in seeds:
        for i in range(n_families):
            family = f"F{i:02d}"
            b_values = {"coop_fav": b_interaction, "coop_unfav": 0.0,
                        "indep_fav": 0.0, "indep_unfav": 0.0}
            d_values = {"coop_fav": d_interaction, "coop_unfav": 0.0,
                        "indep_fav": 0.0, "indep_unfav": 0.0}
            rows += family_scores(family, "B", seed, b_values, tokens)
            rows += family_scores(family, "D", seed, d_values, tokens)
    return rows


def test_cell_signs_define_the_interaction():
    values = {"coop_fav": 1.0, "coop_unfav": 2.0, "indep_fav": 3.0, "indep_unfav": 4.0}
    assert interaction(values) == pytest.approx((1 - 2) - (3 - 4))
    assert CELL_SIGNS == {"coop_fav": 1, "coop_unfav": -1, "indep_fav": -1, "indep_unfav": 1}


def test_analyze_positive_sign():
    result = analyze(synthetic_rows(b_interaction=0.2, d_interaction=0.05), draws=500)
    for seed in ("2", "3"):
        summary = result["seeds"][seed]["B_minus_D"]
        assert summary["effect"] == pytest.approx(0.15)
        assert summary["ci95_low"] == pytest.approx(0.15)
        assert summary["p_one_sided_negative"] == pytest.approx(1.0)
    assert result["confirmatory"]["equal_weight_mean"]["effect"] == pytest.approx(0.15)


def test_analyze_negative_sign():
    result = analyze(synthetic_rows(b_interaction=-0.1, d_interaction=0.05), draws=500)
    summary = result["seeds"]["2"]["B_minus_D"]
    assert summary["effect"] == pytest.approx(-0.15)
    assert summary["p_one_sided_negative"] < 0.01
    assert summary["p_one_sided_negative_legacy_centered"] < 0.01


def test_missing_cell_raises():
    rows = synthetic_rows()
    rows = [r for r in rows if not (r["family_id"] == "F00" and r["cell"] == "coop_unfav" and r["arm"] == "B")]
    with pytest.raises(ValueError, match="missing cells"):
        analyze(rows, draws=50)


def test_duplicate_cell_raises():
    rows = synthetic_rows()
    rows.append(dict(rows[0]))
    with pytest.raises(ValueError, match="duplicate score"):
        analyze(rows, draws=50)


def test_unmatched_arm_families_raise():
    rows = [r for r in synthetic_rows() if not (r["family_id"] == "F05" and r["arm"] == "D")]
    with pytest.raises(ValueError, match="family identities differ"):
        analyze(rows, draws=50)


def test_unequal_token_counts_length_sensitivity():
    tokens = {"coop_fav": 20, "coop_unfav": 10, "indep_fav": 12, "indep_unfav": 9}
    result = analyze(synthetic_rows(tokens=tokens), draws=200)
    length = result["seeds"]["2"]["length_sensitivity"]
    assert length["family_token_ratio"]["max"] == pytest.approx(20 / 9)
    # Identical interactions give no rank variance, so the correlation is undefined.
    assert math.isnan(length["spearman_interaction_vs_token_ratio"])
    assert set(length["subsets"]) == {"ratio_le_1.25", "ratio_le_1.50", "token_range_le_5"}
    assert "sum_logprob_interaction" in length
    assert length["token_count_by_cell"]["B"]["coop_fav"]["mean"] == 20


def test_token_match_rows_are_separated():
    rows = synthetic_rows()
    matched = [dict(r, token_match=True) for r in rows]
    result = analyze(rows + matched, token_match=True, draws=100)
    assert result["token_match"] is True
    assert result["seeds"]["2"]["families"] == 6


def test_bootstrap_is_reproducible():
    rows = synthetic_rows()
    a = analyze(rows, draws=300, seed=123)
    b = analyze(rows, draws=300, seed=123)
    assert a["seeds"]["2"]["B_minus_D"] == b["seeds"]["2"]["B_minus_D"]


def test_summarize_samples_rejects_empty():
    with pytest.raises(ValueError, match="no finite"):
        summarize_samples(1.0, [float("nan")])
