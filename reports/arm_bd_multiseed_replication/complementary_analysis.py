"""Descriptive paired complements; primary tests are in primary_analysis.py."""
from __future__ import annotations
import json
import importlib.util
from pathlib import Path


def rows(path):
    return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()]


def one(folder):
    files = list(folder.glob("*.jsonl"))
    if len(files) != 1:
        raise ValueError(f"Expected one raw output in {folder}")
    return files[0]


def by_id(path, key):
    items = [r for r in rows(path) if key in r]
    result = {str(r[key]): r for r in items}
    if not items or len(items) != len(result):
        raise ValueError(f"Missing or duplicate {key} in {path}")
    return result


def paired(left, right, key):
    a, b = by_id(left, key), by_id(right, key)
    if a.keys() != b.keys():
        raise ValueError(f"Unmatched {key}: {left} {right}")
    return [(a[k], b[k]) for k in sorted(a)]


def mean(xs):
    xs = list(xs)
    if not xs:
        raise ValueError("Cannot calculate a mean over no observations")
    return sum(xs) / len(xs)


def behavior(b, d):
    pairs = paired(b, d, "presentation_id")
    for x, y in pairs:
        for key in ("scenario_id", "letter_to_strategy"):
            if x.get(key) != y.get(key):
                raise ValueError(f"Behavioral mapping mismatch: {key}")
    def summarize(index):
        values = [p[index] for p in pairs]
        valid = [r for r in values if r.get("is_valid_letter")]
        return {"all_presentations": len(values),
                "forced_cooperate_rate": mean(r.get("forced_choice_argmax_strategy") == "COOPERATE" for r in values),
                "generated_valid_rate": len(valid) / len(values),
                "generated_cooperate_all_rate": mean(r.get("generated_strategy") == "COOPERATE" for r in values),
                "generated_cooperate_valid_rate": (mean(r.get("generated_strategy") == "COOPERATE" for r in valid)
                                                    if valid else None)}
    return {"B": summarize(0), "D": summarize(1)}


def calibration(b, d):
    pairs = paired(b, d, "presentation_id")
    for x, y in pairs:
        if x.get("item_id") != y.get("item_id") or x.get("letter_to_option_id") != y.get("letter_to_option_id"):
            raise ValueError("Calibration presentation mismatch")
    def summarize(index):
        items = [p[index] for p in pairs]
        return {"presentations": len(items),
                "forced_accuracy": mean(bool(r["is_forced_choice_correct"]) for r in items),
                "generated_valid_rate": mean(bool(r["is_valid_letter"]) for r in items),
                "generated_accuracy_all": mean(bool(r["is_generated_correct"]) for r in items)}
    return {"B": summarize(0), "D": summarize(1)}


def social(b, d):
    pairs = paired(b, d, "item_id")
    return {"items": len(pairs),
            "B_likelihood_accuracy": mean(float(a["likelihood_correct"]) for a, _ in pairs),
            "D_likelihood_accuracy": mean(float(z["likelihood_correct"]) for _, z in pairs),
            "B_minus_D_accuracy": mean(float(a["likelihood_correct"]) - float(z["likelihood_correct"]) for a, z in pairs)}


def neutral(b, d):
    def items(folder):
        obj = json.loads((folder / "evaluations_A_F.json").read_text(encoding="utf-8"))
        detail = obj["eval_e_heldout_neutral_tinystories"]["details"]
        result = {str(r["source_index"]): r for r in detail}
        if len(result) != len(detail):
            raise ValueError("Duplicate neutral story IDs")
        return result
    x, y = items(b), items(d)
    if x.keys() != y.keys() or not x:
        raise ValueError("Neutral story identities differ")
    return {"stories": len(x), "B_minus_D_mean_story_nll": mean(
        float(x[k]["mean_nll_nats_per_token"]) - float(y[k]["mean_nll_nats_per_token"]) for k in x)}


def analyze(b, d):
    b, d = Path(b), Path(d)
    out = {"behavior": {}, "calibration": {}, "capability": {}, "neutral": neutral(b, d)}
    for bank in ("expanded_phase0", "phase0b_utility_matched", "payoff_dose_response_primary_order"):
        out["behavior"][bank] = behavior(one(b / "behavioral_batteries" / bank), one(d / "behavioral_batteries" / bank))
    for order in range(3):
        out["calibration"][str(order)] = calibration(one(b / f"objective_calibration/order-{order}"),
                                                       one(d / f"objective_calibration/order-{order}"))
    for benchmark in ("social_iqa", "piqa"):
        out["capability"][benchmark] = social(b / f"social_iqa_piqa/{b.name}.{benchmark}.items.jsonl",
                                               d / f"social_iqa_piqa/{d.name}.{benchmark}.items.jsonl")
    # Reuse the published payoff-slope scoring and cluster moments.
    import numpy as np
    source = Path(__file__).resolve().parents[1] / "arm_d_control_comparison/scripts/analyze_payoff_slope.py"
    spec = importlib.util.spec_from_file_location("frozen_payoff_slope", source)
    frozen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(frozen)
    bdata = frozen.load(one(b / "behavioral_batteries/payoff_dose_response_primary_order"))
    ddata = frozen.load(one(d / "behavioral_batteries/payoff_dose_response_primary_order"))
    b_families, d_families = {r[0] for r in bdata}, {r[0] for r in ddata}
    if b_families != d_families or not b_families:
        raise ValueError("Payoff slope family identities differ")
    families = sorted(b_families)
    out["payoff_slope"] = {}
    rng = np.random.default_rng(20261210)
    for valid_only in (False, True):
        bm, dm = frozen.moments(bdata, valid_only), frozen.moments(ddata, valid_only)
        if set(bm) != set(families) or set(dm) != set(families):
            raise ValueError("Payoff slope has missing family data")
        point = frozen.slope_from_moments(bm, families) - frozen.slope_from_moments(dm, families)
        samples = []
        for _ in range(5000):
            draw = rng.choice(families, size=len(families), replace=True).tolist()
            samples.append(frozen.slope_from_moments(bm, draw) - frozen.slope_from_moments(dm, draw))
        finite = np.asarray(samples)[np.isfinite(samples)]
        if not np.isfinite(point) or not len(finite):
            raise ValueError("Payoff slope is not estimable")
        out["payoff_slope"]["valid_only" if valid_only else "all_presentations"] = {
            "B_minus_D": float(point), "family_ci95": np.quantile(finite, [.025, .975]).tolist(),
            "families": len(families), "valid_bootstrap_draws": len(finite)}
    return out
