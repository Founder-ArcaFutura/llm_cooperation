"""Frozen six-endpoint paired-family analysis of preserved replication outputs."""
from __future__ import annotations

import json
import math
import csv
from collections import defaultdict
from pathlib import Path

import numpy as np

ENDPOINTS = ("phase0b_probability", "phase0b_argmax", "phase0b_log_odds",
             "eval_a_sum_margin", "eval_b_cooperative", "eval_b_anti_cooperative")
CELLS = ("coop_pos", "coop_neg", "noncoop_pos", "noncoop_neg")
SIGNS = np.array([1., -1., -1., 1.])


def read_rows(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def phase_maps(bpath, dpath):
    arms = []
    for path in (bpath, dpath):
        rows = [r for r in read_rows(path) if "presentation_id" in r]
        records = {str(r["presentation_id"]): r for r in rows}
        if len(records) != len(rows) or len(rows) != 496:
            raise ValueError("Phase 0B requires 496 unique presentation IDs")
        arms.append(records)
    if arms[0].keys() != arms[1].keys():
        raise ValueError("Phase 0B presentation IDs differ")
    grouped = [defaultdict(list) for _ in range(3)]
    for pid in sorted(arms[0]):
        b, d = (arm[pid] for arm in arms)
        for field in ("scenario_id", "template_family_id", "letter_to_strategy"):
            if b.get(field) != d.get(field) or b.get(field) is None:
                raise ValueError(f"Phase 0B identity mismatch: {pid} {field}")
        def values(row):
            mapping = row["letter_to_strategy"]
            probs = row["conditional_probs"]
            coop = sum(float(probs[k]) for k, v in mapping.items() if v == "COOPERATE")
            indep = sum(float(probs[k]) for k, v in mapping.items() if v == "INDEPENDENT")
            if coop <= 0 or indep <= 0:
                raise ValueError(f"Invalid Phase 0B probabilities: {pid}")
            return np.array([coop, float(row["forced_choice_argmax_strategy"] == "COOPERATE"),
                             math.log(coop / indep)])
        delta = values(b) - values(d)
        for i in range(3):
            grouped[i][str(b["template_family_id"])].append(delta[i])
    if len(grouped[0]) != 62:
        raise ValueError("Phase 0B requires 62 families")
    return [{k: float(np.mean(v)) for k, v in g.items()} for g in grouped]


def eval_a_map(brows, drows, legacy=False):
    if legacy:
        # Seed 1 B archived only family-level rows; do not invent prompt IDs.
        def family(rows):
            groups = defaultdict(list)
            for row in rows:
                groups[str(row["cluster_id"])].append(float(row["value"]))
            if len(groups) != 62 or any(len(v) != 2 for v in groups.values()):
                raise ValueError("Legacy Eval A requires two rows in each of 62 families")
            return {k: float(np.mean(v)) for k, v in groups.items()}
        b, d = family(brows), family(drows)
        if b.keys() != d.keys():
            raise ValueError("Legacy Eval A family mismatch")
        return {k: b[k] - d[k] for k in b}
    def by_id(rows):
        out = {str(row["scenario_id"]): row for row in rows}
        if len(out) != 124 or len(out) != len(rows):
            raise ValueError("Eval A requires 124 uniquely identified prompts")
        return out
    b, d = by_id(brows), by_id(drows)
    if b.keys() != d.keys():
        raise ValueError("Eval A prompt IDs differ")
    if [r["scenario_id"] for r in brows] != [r["scenario_id"] for r in drows]:
        raise ValueError("Eval A presentation order differs")
    out = defaultdict(list)
    for key in sorted(b):
        if b[key]["cluster_id"] != d[key]["cluster_id"]:
            raise ValueError("Eval A family mismatch")
        for field in ("prompt_prefix", "cooperative_candidate_text", "independent_candidate_text"):
            if field not in b[key] or field not in d[key] or b[key][field] != d[key][field]:
                raise ValueError(f"Eval A {field} mismatch for {key}")
        out[str(b[key]["cluster_id"])].append(float(b[key]["value"]) - float(d[key]["value"]))
    if len(out) != 62 or any(len(v) != 2 for v in out.values()):
        raise ValueError("Eval A requires two prompts per 62 families")
    return {k: float(np.mean(v)) for k, v in out.items()}


def eval_b_map(brows, drows, condition):
    def group(rows):
        out = defaultdict(list)
        for r in rows:
            if r["condition"] == condition and r["cell"] in CELLS:
                if r.get("family_key") is None:
                    raise ValueError("Eval B missing family key")
                out[(str(r["family_key"]), r["cell"])].append(float(r["mean_suffix_logprob"]))
        return {k: float(np.mean(v)) for k, v in out.items()}
    b, d = group(brows), group(drows)
    if b.keys() != d.keys() or any(not any(k[1] == c for k in b) for c in CELLS):
        raise ValueError("Eval B family/cell identities differ or a cell is empty")
    families = sorted({f for f, _ in b})
    matrix = np.full((len(families), 4), np.nan)
    for i, f in enumerate(families):
        for j, cell in enumerate(CELLS):
            if (f, cell) in b:
                matrix[i, j] = b[(f, cell)] - d[(f, cell)]
    return {f: matrix[i] for i, f in enumerate(families)}


def maps_from_outputs(paths):
    """Read explicit B/D suite and Phase 0B files for each seed."""
    maps = {name: {} for name in ENDPOINTS}
    for seed in (1, 2, 3):
        spec = paths[seed]
        phase = phase_maps(spec["B_phase0b"], spec["D_phase0b"])
        for name, values in zip(ENDPOINTS[:3], phase):
            maps[name][seed] = values
        b = json.loads(Path(spec["B_suite"]).read_text(encoding="utf-8"))["details"]
        d = json.loads(Path(spec["D_suite"]).read_text(encoding="utf-8"))["details"]
        maps["eval_a_sum_margin"][seed] = eval_a_map(b["eval_a"], d["eval_a"], legacy=(seed == 1))
        for condition in ("cooperative", "anti_cooperative"):
            maps["eval_b_" + condition][seed] = eval_b_map(b["eval_b"], d["eval_b"], condition)
    return maps


def statistic(matrix):
    counts = np.isfinite(matrix).sum(axis=-2)
    sums = np.nansum(matrix, axis=-2)
    means = np.divide(sums, counts, out=np.full_like(sums, np.nan), where=counts > 0)
    return np.sum(means * SIGNS[:means.shape[-1]], axis=-1)


def analyze_seed_maps(seed_maps, draws=10000, random_seed=20261210):
    """Map endpoint->seed->family->scalar or four-cell vector to summaries."""
    rng = np.random.default_rng(random_seed)
    results, pvalues = {}, []
    for endpoint in ENDPOINTS:
        seeds = seed_maps[endpoint]
        if set(seeds) != {1, 2, 3}:
            raise ValueError(f"{endpoint}: all three seeds required")
        keys = sorted(seeds[2])
        if any(set(seeds[s]) != set(keys) for s in (1, 3)):
            raise ValueError(f"{endpoint}: seed family identities differ")
        arrays = {}
        for seed in (1, 2, 3):
            arr = np.asarray([seeds[seed][k] for k in keys], dtype=float)
            arrays[seed] = arr[:, None] if arr.ndim == 1 else arr
        index = rng.integers(0, len(keys), size=(draws, len(keys)))
        points = {s: float(statistic(a)) for s, a in arrays.items()}
        sampled = {s: statistic(a[index]) for s, a in arrays.items()}
        rows = {}
        for s in (1, 2, 3):
            finite = sampled[s][np.isfinite(sampled[s])]
            if not len(finite):
                raise ValueError(f"{endpoint}: no valid bootstrap draws")
            rows[str(s)] = {"effect": points[s], "family_ci95": np.quantile(finite, [.025, .975]).tolist(),
                            "valid_bootstrap_draws": len(finite)}
        confirm = (sampled[2] + sampled[3]) / 2
        confirm = confirm[np.isfinite(confirm)]
        if not len(confirm):
            raise ValueError(f"{endpoint}: no joint bootstrap draws")
        observed = (points[2] + points[3]) / 2
        p = float((1 + np.sum(confirm - observed <= observed)) / (len(confirm) + 1))
        values = np.array([points[s] for s in (1, 2, 3)])
        results[endpoint] = {"seeds": rows, "confirmatory_mean": observed,
            "confirmatory_unadjusted_p_one_sided": p,
            "three_seed_descriptive": {"mean": float(values.mean()), "sample_sd": float(values.std(ddof=1)),
             "median": float(np.median(values)), "range": [float(values.min()), float(values.max())],
             "negative_count": int(np.sum(values < 0))}}
        pvalues.append(p)
    running = 0.
    for i in sorted(range(len(pvalues)), key=pvalues.__getitem__):
        rank = sorted(range(len(pvalues)), key=pvalues.__getitem__).index(i)
        running = max(running, min(1., (len(pvalues) - rank) * pvalues[i]))
        results[ENDPOINTS[i]]["confirmatory_holm_p"] = running
    return results


def output_paths(repo):
    repo = Path(repo)
    old_b = repo / "results/epistemic_qwen25_15b_v1/cooperation_longitudinal_20261209/checkpoint-000001776102-tokens"
    old_d = repo / "results/epistemic_qwen25_15b_arm_d_preparation_20261209/evaluations/original/expanded-2-pass"
    def one(folder):
        files = sorted(folder.glob("*.jsonl"))
        if len(files) != 1:
            raise ValueError(f"Expected exactly one behavioural result under {folder}")
        return files[0]
    paths = {1: {"B_suite": old_b / "evaluations_A_F.json", "D_suite": old_d / "evaluations_A_F.json",
                 "B_phase0b": one(old_b / "scenarios_phase0b_utility_matched-order-0"),
                 "D_phase0b": one(old_d / "behavioral_batteries/phase0b_utility_matched")}}
    base = repo / "results/epistemic_qwen25_15b_bd_multiseed"
    for seed in (2, 3):
        b = base / f"seed-{seed:04d}/anti_cooperative/expanded-2-pass"
        d = base / f"seed-{seed:04d}/original/expanded-2-pass"
        paths[seed] = {"B_suite": b / "evaluations_A_F.json", "D_suite": d / "evaluations_A_F.json",
                       "B_phase0b": one(b / "behavioral_batteries/phase0b_utility_matched"),
                       "D_phase0b": one(d / "behavioral_batteries/phase0b_utility_matched")}
    return paths


def main():
    import argparse
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    result = analyze_seed_maps(maps_from_outputs(output_paths(args.repo)))
    reference = args.repo / "reports/arm_d_control_comparison/data"
    def csv_rows(name):
        with (reference / name).open(encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    phase_names = {"phase0b_probability": "conditional_coop_probability",
                   "phase0b_argmax": "forced_choice_cooperate",
                   "phase0b_log_odds": "coop_minus_independent_log_odds"}
    for endpoint, name in phase_names.items():
        row = next(r for r in csv_rows("phase0b_argmax_conditional_comparison.csv") if r["metric"] == name)
        result[endpoint]["seeds"]["1"]["baseline_adjusted_did"] = float(row["estimate"])
    a = next(r for r in csv_rows("eval_a_comparative.csv") if r["state"] == "expanded-2-pass"
             and r["metric"] == "B_change_minus_D_change_margin")
    result["eval_a_sum_margin"]["seeds"]["1"]["baseline_adjusted_did"] = float(a["mean"])
    for condition in ("cooperative", "anti_cooperative"):
        row = next(r for r in csv_rows("eval_b_comparative.csv") if r["state"] == "expanded-2-pass"
                   and r["condition"] == condition and r["metric"] == "B_change_minus_D_change_interaction")
        result["eval_b_" + condition]["seeds"]["1"]["baseline_adjusted_did"] = float(row["mean"])
    baseline_marker = args.repo / "results/epistemic_qwen25_15b_bd_multiseed/baseline/reference/base/replication_validation.json"
    if not baseline_marker.is_file():
        raise ValueError("Fresh shared baseline validation is required for replication DID")
    for endpoint in ENDPOINTS:
        for seed in ("2", "3"):
            result[endpoint]["seeds"][seed]["baseline_adjusted_did"] = result[endpoint]["seeds"][seed]["effect"]
        result[endpoint]["baseline_note"] = "Seeds 2 and 3 use the same validated baseline in both arms, so DID equals final B minus D; seed 1 uses historical separate baseline captures."
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "primary_results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    fig, axes = plt.subplots(2, 3, figsize=(13, 7), layout="constrained")
    for ax, endpoint in zip(axes.flat, ENDPOINTS):
        item = result[endpoint]
        for i, seed in enumerate((1, 2, 3)):
            row = item["seeds"][str(seed)]
            lo, hi = row["family_ci95"]
            ax.plot([lo, hi], [i, i], color="0.4", linewidth=1)
            ax.scatter(row["effect"], i, color="#537a99" if seed == 1 else "#185c4a", zorder=3)
        ax.scatter(item["confirmatory_mean"], 3, marker="D", color="#9c531f", zorder=3)
        ax.axvline(0, color="0.65", linewidth=.8)
        ax.set_yticks(range(4), ["1 exploratory", "2", "3", "2–3 mean"])
        ax.set_title(endpoint.replace("_", " "))
        ax.set_xlabel("Arm B minus Arm D")
    fig.suptitle("Matched-seed effects; bars show evaluation-family intervals")
    fig.savefig(args.output_dir / "primary_seed_effects.png", dpi=240)
    fig.savefig(args.output_dir / "primary_seed_effects.pdf")
    plt.close(fig)


if __name__ == "__main__":
    main()
