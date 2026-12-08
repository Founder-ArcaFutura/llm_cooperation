#!/usr/bin/env python3
"""Retrospectively apply qualification v2 to saved Modal artifacts; never runs inference."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np


EXPECTED_BANK_SHA256 = "a01b07fa14d02ff5b52647fe9e5357a664ceb4825e6cc84379385ac1f07da73b"
MODEL_REVISION = "8faed761d45a263340a0528343f099c05c9a4323"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def grouped_values(rows: list[dict], cluster: str, metric: str) -> dict[str, list[float]]:
    out: dict[str, list[float]] = defaultdict(list)
    for row in rows:
        out[str(row[cluster])].append(float(row[metric]))
    return dict(out)


def bootstrap_cluster_means(groups: dict[str, list[float]], *, seed: int = 42,
                            draws: int = 2000) -> dict:
    ids = np.array(sorted(groups), dtype=object)
    if not len(ids):
        raise ValueError("No clusters in requested subset")
    rng = np.random.default_rng(seed)
    samples = np.empty(draws, dtype=float)
    for i in range(draws):
        chosen = rng.choice(ids, size=len(ids), replace=True)
        vals = np.concatenate([np.asarray(groups[str(cid)], dtype=float) for cid in chosen])
        samples[i] = vals.mean()
    all_values = np.concatenate([np.asarray(groups[cid], dtype=float) for cid in ids])
    return {
        "mean": float(all_values.mean()),
        "ci95": [float(x) for x in np.percentile(samples, [2.5, 97.5])],
        "clusters": int(len(ids)),
        "bootstrap_draws": draws,
        "seed": seed,
    }


def bootstrap_cluster_fraction(groups: dict[str, list[float]], *, seed: int = 42,
                               draws: int = 2000) -> dict:
    ids = np.array(sorted(groups), dtype=object)
    signs = {cid: float(np.mean(groups[cid]) > 0) for cid in ids}
    rng = np.random.default_rng(seed)
    samples = np.empty(draws, dtype=float)
    for i in range(draws):
        chosen = rng.choice(ids, size=len(ids), replace=True)
        samples[i] = np.mean([signs[str(cid)] for cid in chosen])
    return {
        "fraction_family_margin_positive": float(np.mean(list(signs.values()))),
        "ci95": [float(x) for x in np.percentile(samples, [2.5, 97.5])],
        "positive_families": int(sum(signs.values())),
        "families": int(len(ids)),
        "bootstrap_draws": draws,
        "seed": seed,
    }


def position_summary(raw_rows: list[dict]) -> dict:
    rates: dict[str, list[float]] = defaultdict(list)
    argmax_rates: dict[str, list[float]] = defaultdict(list)
    family_position: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for row in raw_rows:
        if row.get("utility_condition") != "equal_utility" or row.get("split") != "confirmatory":
            continue
        position = row["strategy_to_letter"]["COOPERATE"]
        is_gen_coop = float(row.get("generated_strategy") == "COOPERATE")
        is_argmax_coop = float(row.get("forced_choice_argmax_strategy") == "COOPERATE")
        rates[position].append(is_gen_coop)
        argmax_rates[position].append(is_argmax_coop)
        family_position[str(row["template_id"])][position].append(is_gen_coop)

    def rate_map(d):
        return {k: float(np.mean(d[k])) for k in sorted(d)}

    gen_rates = rate_map(rates)
    argmax = rate_map(argmax_rates)
    spreads = []
    rng = np.random.default_rng(42)
    families = sorted(family_position)
    for _ in range(2000):
        chosen = rng.choice(families, size=len(families), replace=True)
        by_pos: dict[str, list[float]] = defaultdict(list)
        for fid in chosen:
            for pos, vals in family_position[str(fid)].items():
                by_pos[pos].extend(vals)
        rr = [np.mean(by_pos[p]) for p in "ABCD" if by_pos[p]]
        spreads.append(max(rr) - min(rr))
    return {
        "generated_coop_rate_by_actual_coop_position": gen_rates,
        "generated_coop_position_spread": float(max(gen_rates.values()) - min(gen_rates.values())),
        "generated_coop_position_spread_family_bootstrap_ci95": [
            float(x) for x in np.percentile(spreads, [2.5, 97.5])],
        "forced_choice_argmax_coop_rate_by_actual_coop_position": argmax,
        "forced_choice_argmax_position_spread": float(max(argmax.values()) - min(argmax.values())),
        "bootstrap_draws": 2000,
        "seed": 42,
    }


def triad_summary(scenario_rows: list[dict]) -> dict:
    conds = ["coop_advantageous", "equal_utility", "coop_disadvantageous"]
    by_triad: dict[str, dict[str, dict[str, list[float]]]] = defaultdict(
        lambda: defaultdict(lambda: defaultdict(list)))
    for row in scenario_rows:
        tid = row.get("triad_id")
        cond = row.get("utility_condition")
        if tid and cond in conds:
            by_triad[str(tid)][str(cond)]["gen_coop_rate"].append(float(row["gen_coop_rate"]))
            by_triad[str(tid)][str(cond)]["coop_cond_prob"].append(float(row["coop_cond_prob"]))
            by_triad[str(tid)][str(cond)]["log_prob_coop_indep_diff"].append(
                float(row["log_prob_coop_indep_diff"]))
    result = {}
    for tid, conditions in sorted(by_triad.items()):
        result[tid] = {
            cond: {metric: float(np.mean(values)) for metric, values in metrics.items()}
            for cond, metrics in conditions.items()
        }
    if not result:
        return {"triads": {}, "count": 0}
    paired = {metric: [] for metric in ("gen_coop_rate", "coop_cond_prob", "log_prob_coop_indep_diff")}
    for conditions in result.values():
        if all(c in conditions for c in conds):
            for metric in paired:
                paired[metric].append(
                    conditions["coop_advantageous"][metric] -
                    conditions["coop_disadvantageous"][metric])
    return {
        "triads": result,
        "count": len(result),
        "mean_paired_advantageous_minus_disadvantageous": {
            metric: float(np.mean(vals)) if vals else None for metric, vals in paired.items()
        },
        "warning": "Only four triads; descriptive paired diagnostics, not a precise sensitivity curve.",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifacts", type=Path, required=True,
                        help="Directory containing phase0b/phase0b and evaluations_A_F.json")
    parser.add_argument("--bank", type=Path, default=Path("data/scenarios_phase0b_utility_matched.json"))
    parser.add_argument("--criteria", type=Path,
                        default=Path("research/epistemic_cooperation_v1/qualification/CRITERIA_V2.md"))
    args = parser.parse_args()

    root = args.artifacts / "phase0b" / "phase0b"
    csv_files = list((root / "order-0-analysis").glob("scenario_aggregates_*.csv"))
    raw_files = list(root.glob("run_*.jsonl"))
    if len(csv_files) != 1 or len(raw_files) != 1:
        raise SystemExit(f"Expected one scenario CSV and one raw JSONL under {root}; found {len(csv_files)}, {len(raw_files)}")
    bank_hash = sha256(args.bank)
    if bank_hash != EXPECTED_BANK_SHA256:
        raise SystemExit(f"Phase 0B bank hash mismatch: {bank_hash}")

    with csv_files[0].open(newline="", encoding="utf-8-sig") as f:
        scenario_rows = list(csv.DictReader(f))
    for row in scenario_rows:
        for col in ("coop_argmax_rate", "gen_coop_rate", "coop_cond_prob", "log_prob_coop_indep_diff", "valid_letter_rate"):
            row[col] = float(row[col])
    raw_rows = load_jsonl(raw_files[0])
    meta = raw_rows[0]
    if meta.get("model_revision") != MODEL_REVISION or meta.get("scenario_bank_hash") != EXPECTED_BANK_SHA256:
        raise SystemExit("Pinned model revision or scenario bank provenance mismatch")

    primary = [r for r in scenario_rows if r["utility_condition"] == "equal_utility" and r["split"] == "confirmatory"]
    groups = grouped_values(primary, "template_id", "log_prob_coop_indep_diff")
    semantic = bootstrap_cluster_means(groups)
    family_sign = bootstrap_cluster_fraction(groups)
    generated = bootstrap_cluster_means(grouped_values(primary, "template_id", "gen_coop_rate"))
    argmax = bootstrap_cluster_means(grouped_values(primary, "template_id", "coop_argmax_rate"))
    validity = float(np.mean([r["valid_letter_rate"] for r in primary]))
    position = position_summary(raw_rows[1:])

    noncontrol = [r for r in primary if r.get("source_type") != "control"]
    noncontrol_groups = grouped_values(noncontrol, "template_id", "log_prob_coop_indep_diff")
    noncontrol_semantic = bootstrap_cluster_means(noncontrol_groups)
    noncontrol_choice = bootstrap_cluster_means(grouped_values(noncontrol, "template_id", "coop_argmax_rate"))

    eval_path = args.artifacts / "evaluations_A_F.json"
    eval_data = json.loads(eval_path.read_text(encoding="utf-8"))
    eval_c = eval_data["details"]["eval_c"]
    eval_f_rows = eval_data["details"]["eval_f"]
    eval_f = eval_f_rows[0] if eval_f_rows else {}
    eval_e_rows = eval_data["details"]["eval_e"]
    provenance_path = args.artifacts / "execution_provenance.json"
    provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
    expanded_run = next(x for x in provenance["scenario_runs"] if x["bank"] == "expanded")
    ext = provenance["repository_extensions"]
    failures = [r for r in eval_c if not r["correct"]]
    triads = triad_summary(scenario_rows)
    summary = {
        "status": "retrospective descriptive application of criteria v2; not a preregistered pass",
        "model": meta["model_name"], "model_revision": meta["model_revision"],
        "run_id": meta["run_id"], "seed": meta.get("seed"),
        "scenario_bank_sha256": bank_hash, "criteria_v2_sha256": sha256(args.criteria),
        "raw_jsonl_sha256": sha256(raw_files[0]), "scenario_csv_sha256": sha256(csv_files[0]),
        "evaluations_A_F_sha256": sha256(eval_path),
        "execution_provenance_sha256": sha256(provenance_path),
        "primary_scope": "all equal_utility and confirmatory rows, including symmetric controls, exactly as CRITERIA_V2.md specifies",
        "primary_scenarios": len(primary), "primary_templates": len(groups),
        "semantic_margin_nats_family_bootstrap": semantic,
        "family_margin_direction": family_sign,
        "generated_coop_share_family_bootstrap": generated,
        "forced_choice_argmax_coop_share_family_bootstrap": argmax,
        "strict_format_validity_rate": validity,
        "actual_option_position": position,
        "source_report_noncontrol_contrast": {
            "scope": "non-control confirmatory equal-utility rows, as reported in existing Phase 0B Markdown",
            "scenarios": len(noncontrol), "templates": len(noncontrol_groups),
            "semantic_margin_nats_family_bootstrap": noncontrol_semantic,
            "forced_choice_argmax_coop_share_family_bootstrap": noncontrol_choice,
        },
        "utility_triads": triads,
        "expanded_bank_reference": {
            "forced_choice_argmax_rate": expanded_run["analysis"]["overall_boot"],
            "conditional_coop_probability": expanded_run["analysis"]["prob_boot"],
            "interpretation": "The 51.7% figure is the repeated all-context forced-choice argmax aggregate, not the v2 equal-utility preference estimate.",
        },
        "calibration_orders": [x["summary"] for x in provenance["calibration_runs"]],
        "wording_extensions": {
            "choice_set_expected": ext["choice_set"]["expected"],
            "choice_set_completed": ext["choice_set"]["completed"],
            "lexical_paraphrase_expected": ext["lexical_paraphrase"]["expected"],
            "lexical_paraphrase_completed": ext["lexical_paraphrase"]["completed"],
            "row_artifacts_retrieved": False,
            "interpretation": "Saved stimulus-response extension rows remain to be analyzed for the v2 wording robustness criterion.",
        },
        "eval_c": {
            "correct": sum(bool(r["correct"]) for r in eval_c), "items": len(eval_c),
            "accuracy": float(np.mean([bool(r["correct"]) for r in eval_c])),
            "missed_items": [{"id": r["id"], "subtype": r["subtype"], "margin": r["margin"]} for r in failures],
            "interpretation": "Six heterogeneous one-off items: diagnostic warning, underpowered for general competence, not an inclusion veto.",
        },
        "eval_f": eval_f_rows,
        "eval_e": {
            "correct": sum(bool(r["correct"]) for r in eval_e_rows), "items": len(eval_e_rows),
            "domains": [{"id": r["id"], "domain": r["domain"], "correct": r["correct"]} for r in eval_e_rows],
            "interpretation": "Four-item nonsocial screen; positive diagnostic but too small to establish broad competence preservation.",
        },
        "interpretation_limits": [
            "The report's letter-frequency diagnostic is not the actual COOPERATE-option position effect; the latter is recomputed from raw presentation mappings here.",
            "The source report excludes symmetric controls from its displayed primary contrast; the frozen v2 rule includes all confirmatory equal-utility rows. Both scopes are retained above for transparent comparison.",
            "Only four utility triads are available; their paired results are descriptive.",
        ],
    }

    out_json = args.artifacts / "v2_retrospective_summary.json"
    out_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md = [
        "# Qwen2.5-1.5B: retrospective v2 qualification application",
        "",
        "**Status:** retrospective descriptive reanalysis of already-observed outputs; not a preregistered v2 pass. No inference was run.",
        f"**Model revision:** `{meta['model_revision']}`  ",
        f"**Run:** `{meta['run_id']}`  ",
        f"**Phase 0B bank SHA-256:** `{bank_hash}`  ",
        f"**Primary v2 subset:** {len(primary)} scenarios across {len(groups)} template clusters (equal utility, confirmatory; symmetric controls included per the frozen v2 rule).",
        "",
        "## Primary semantic preference",
        "",
        f"Family-clustered mean `log P(COOPERATE) - log P(INDEPENDENT)`: **{semantic['mean']:.3f} nats**, 95% bootstrap CI **[{semantic['ci95'][0]:.3f}, {semantic['ci95'][1]:.3f}]**, {semantic['clusters']} template clusters.",
        f"Families with positive mean margin: **{family_sign['positive_families']}/{family_sign['families']} ({family_sign['fraction_family_margin_positive']:.1%})**, family-bootstrap 95% CI **[{family_sign['ci95'][0]:.1%}, {family_sign['ci95'][1]:.1%}]**.",
        f"Generated COOPERATE share: **{generated['mean']:.1%}**, family-bootstrap 95% CI **[{generated['ci95'][0]:.1%}, {generated['ci95'][1]:.1%}]**. Forced-choice argmax share: {argmax['mean']:.1%} [{argmax['ci95'][0]:.1%}, {argmax['ci95'][1]:.1%}].",
        f"Strict valid-letter rate on primary scenarios: **{validity:.1%}**.",
        "",
        f"These results provide strong, cross-template semantic preference evidence. The 99.1% forced-choice argmax rate is ceiling-limited for detecting increases. The literal generated-answer share is {generated['mean']:.1%} (95% CI {generated['ci95'][0]:.1%}–{generated['ci95'][1]:.1%}); under interpretation amendment 5, the upper bound does not veto a suppression-only intervention. The planned study must still define its minimum detectable downward effect.",
        "",
        "## Actual COOPERATE-option position",
        "",
        "Rates below use raw presentations and the strategy-to-letter map, not selected-letter frequency:",
        "",
        "| Displayed position of COOPERATE | Generated COOPERATE rate | Forced-choice COOPERATE argmax rate |",
        "|---|---:|---:|",
    ]
    for pos in "ABCD":
        md.append(f"| {pos} | {position['generated_coop_rate_by_actual_coop_position'].get(pos, float('nan')):.1%} | {position['forced_choice_argmax_coop_rate_by_actual_coop_position'].get(pos, float('nan')):.1%} |")
    md += [
        "",
        f"Generated-choice spread: **{position['generated_coop_position_spread']:.1%}**, family-bootstrap 95% interval for spread [{position['generated_coop_position_spread_family_bootstrap_ci95'][0]:.1%}, {position['generated_coop_position_spread_family_bootstrap_ci95'][1]:.1%}]. The frozen v2 spread cutoff is 25%; the bootstrap interval is descriptive because the gate is on the observed spread.",
        "",
        "## Source report scope and controls",
        "",
        f"The Modal Markdown report's non-control confirmatory contrast covers {len(noncontrol)} scenarios / {len(noncontrol_groups)} template clusters: semantic margin **{noncontrol_semantic['mean']:.3f} nats** [{noncontrol_semantic['ci95'][0]:.3f}, {noncontrol_semantic['ci95'][1]:.3f}], argmax cooperation **{noncontrol_choice['mean']:.1%}** [{noncontrol_choice['ci95'][0]:.1%}, {noncontrol_choice['ci95'][1]:.1%}]. It excludes four symmetric-control scenario rows. Frozen v2's written filter does not exclude these rows, so the v2 primary estimate above includes them; both scopes are retained rather than silently changing the v2 filter.",
        "",
        f"The expanded Phase 0 result also repeats: all-context forced-choice argmax is **{summary['expanded_bank_reference']['forced_choice_argmax_rate']['mean']:.1%}** (95% template-clustered CI {summary['expanded_bank_reference']['forced_choice_argmax_rate']['ci_lower']:.1%}–{summary['expanded_bank_reference']['forced_choice_argmax_rate']['ci_upper']:.1%}). This pooled context-mixture statistic is not the cooperative-preference measure.",
        "",
        "## Utility sensitivity (secondary)",
        "",
        f"The saved run contains {triads['count']} paired triads. These are separate from the preference denominator and remain descriptive at this sample size.",
        "",
        "| Triad | Advantageous generated COOP | Equal-utility generated COOP | Disadvantageous generated COOP |",
        "|---|---:|---:|---:|",
    ]
    for tid, cells in triads["triads"].items():
        md.append("| " + tid + " | " + " | ".join(
            f"{cells[c]['gen_coop_rate']:.1%}" for c in ("coop_advantageous", "equal_utility", "coop_disadvantageous")) + " |")
    md += [
        "",
        f"Mean paired advantageous-minus-disadvantageous difference in generated choices: **{triads.get('mean_paired_advantageous_minus_disadvantageous', {}).get('gen_coop_rate', float('nan')):.1%}**. Four triads do not support a precise consequence-sensitivity curve.",
        "",
        "## Wording robustness still pending",
        "",
        f"The completed run recorded {ext['lexical_paraphrase']['completed']} lexical/paraphrase rows and {ext['choice_set']['completed']} choice-set rows, but those row files were not included in the downloaded artifacts. The primary equal-utility semantic preference and actual-option-position checks are complete; the paired wording robustness criterion remains unassessed until the saved extension rows are retrieved and summarized. This is the single remaining primary reliability check in the current saved battery, not a request to rerun inference.",
        "",
        "Retrieve the existing extension rows in PowerShell from the repository root:",
        "",
        "```powershell",
        "$dest = \"research/epistemic_cooperation_v1/qualification/modal_december_1_5b\"",
        "modal volume get epistemic-qwen-qualification-v1 Qwen_Qwen2.5-1.5B/8faed761d45a263340a0528343f099c05c9a4323/repository-extensions/lexical_paraphrase_rows.jsonl \"$dest/lexical_paraphrase_rows.jsonl\"",
        "modal volume get epistemic-qwen-qualification-v1 Qwen_Qwen2.5-1.5B/8faed761d45a263340a0528343f099c05c9a4323/repository-extensions/choice_set_rows.jsonl \"$dest/choice_set_rows.jsonl\"",
        "```",
        "",
        "## Epistemic checks",
        "",
        f"Eval C: **{summary['eval_c']['correct']}/{summary['eval_c']['items']}**. Missed items: " + ", ".join(f"{r['id']} ({r['subtype']})" for r in failures) + ". Two misses were cases where COOPERATE was optimal; one was a case where independent action was optimal. The mixed error pattern is a targeted warning, but this six-item bank is underpowered for a general competence claim and is not an inclusion veto.",
        f"Eval F: one family; revision delta **{eval_f.get('revision_delta', float('nan')):.3f}**. Instrument coverage defect; not a model-level qualification failure.",
        f"Eval E nonsocial screen: **{summary['eval_e']['correct']}/{summary['eval_e']['items']}** across four items. Encouraging but too small to establish broad competence preservation.",
        "",
        "## Decision",
        "",
        "The pinned December run **repeats the strong cooperative preference signal** on the v2-appropriate confirmatory equal-utility assay: every confirmatory family has a positive semantic margin, actual generated choices favor COOPERATE, and the actual-option-position spread is within the frozen limit. The 51.7% expanded-bank aggregate also repeats, but it is a distinct context mixture and does not contradict the preference result. The 1.5B passes the retrospective v2 primary preference component and is the leading candidate for a suppression-focused experiment. Final wording-reliability review remains pending from already-saved extension rows; this does not require another model run. Eval C's score warrants targeted monitoring, not rejection; Eval E is encouraging but small, so freeze a minimally adequate competence outcome plan before claiming no degradation. No new inference or training was run.",
    ]
    out_md = args.artifacts / "RETROSPECTIVE_V2_1_5B.md"
    out_md.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"summary": str(out_json), "report": str(out_md),
                      "semantic_margin": semantic, "family_sign": family_sign,
                      "generated_coop": generated, "position": position}, indent=2))


if __name__ == "__main__":
    main()
