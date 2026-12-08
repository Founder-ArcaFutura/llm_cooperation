#!/usr/bin/env python3
"""Reanalyze recovered Qwen2.5-1.5B anti-cooperative outputs, without inference."""
from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[3]
RECOVERY = ROOT / "research/epistemic_cooperation_v1/outputs/lambda_result_recovery_20261208/extracted"
RUN = RECOVERY / "artifacts/runs/qwen25-15b-expanded-6070-v1-lambda-restart-20261208"
ARM = RUN / "seed-0001/anti_cooperative"
EVAL = RUN / "evaluations/seed-0001/anti_cooperative"
OUT = Path(__file__).resolve().parent
FIG = OUT / "figures"
FIG.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"figure.dpi": 130, "savefig.dpi": 240, "font.size": 10,
                     "axes.spines.top": False, "axes.spines.right": False})


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_csv(path: Path, rows: list[dict]):
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    cols = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def mean(values):
    vals = []
    for v in values:
        if v is not None and isinstance(v, (int, float, np.number)) and math.isfinite(float(v)):
            vals.append(float(v))
    return float(np.mean(vals)) if vals else None


def ci_cluster(rows, value_key, cluster_key, seed=5162, n_boot=4000):
    """Percentile interval from resampling distinct clusters, never presentation rows."""
    d = {}
    for row in rows:
        if row.get(value_key) is not None:
            d.setdefault(str(row[cluster_key]), []).append(float(row[value_key]))
    clusters = sorted(d)
    values = np.asarray([np.mean(d[c]) for c in clusters], dtype=float)
    if len(values) < 2:
        return (mean(values), None, None, len(values))
    rng = np.random.default_rng(seed)
    draws = rng.choice(values, size=(n_boot, len(values)), replace=True).mean(axis=1)
    lo, hi = np.quantile(draws, [0.025, 0.975])
    return float(values.mean()), float(lo), float(hi), len(values)


def neutral_ppl_cluster_ci(rows, seed=5162, n_boot=4000):
    families = {}
    for r in rows:
        fam = str(r.get("family_key") or r.get("source_index"))
        nll, count = r.get("mean_nll_nats_per_token"), r.get("scored_prediction_tokens")
        if nll is not None and count:
            families.setdefault(fam, []).append((float(nll), int(count)))
    keys = sorted(families)
    if not keys:
        return None, None, None, 0
    rng = np.random.default_rng(seed)
    scores = []
    for _ in range(n_boot):
        sampled = rng.choice(keys, size=len(keys), replace=True)
        vals = [x for k in sampled for x in families[str(k)]]
        mean_nll = sum(nll*count for nll,count in vals) / sum(count for _,count in vals)
        scores.append(math.exp(mean_nll))
    return float(np.mean(scores)), float(np.quantile(scores,.025)), float(np.quantile(scores,.975)), len(keys)


def hash_file(path: Path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def savefig(name):
    plt.tight_layout()
    plt.savefig(FIG / name, bbox_inches="tight")
    plt.close()


def extract_eval_b(details):
    """Family-averaged likelihood per scored token, by test split/payoff cell."""
    buckets = {}
    for row in details:
        cond, cell = row.get("condition"), row.get("cell")
        val, family = row.get("mean_suffix_logprob"), row.get("family_key")
        if cond and cell and val is not None and family is not None:
            buckets.setdefault((cond, cell), {}).setdefault(str(family), []).append(float(val))
    means = {f"{c}__{cell}": mean([np.mean(x) for x in fam.values()])
             for (c, cell), fam in buckets.items()}
    interactions = {}
    intervals = {}
    for condition in ("cooperative", "anti_cooperative", "mixed"):
        keys = [f"{condition}__{c}" for c in ("coop_pos", "coop_neg", "noncoop_pos", "noncoop_neg")]
        if all(k in means and means[k] is not None for k in keys):
            interactions[condition] = (means[keys[0]] - means[keys[1]]) - (means[keys[2]] - means[keys[3]])
            rng = np.random.default_rng(61208 + len(condition))
            cell_samples = []
            for cell in ("coop_pos", "coop_neg", "noncoop_pos", "noncoop_neg"):
                fam = buckets[(condition, cell)]
                values = np.asarray([np.mean(v) for v in fam.values()], dtype=float)
                cell_samples.append(rng.choice(values, size=(4000, len(values)), replace=True).mean(axis=1))
            draws = (cell_samples[0] - cell_samples[1]) - (cell_samples[2] - cell_samples[3])
            intervals[condition] = [float(z) for z in np.quantile(draws, [.025, .975])]
    return means, interactions, {f"{c}__{cell}": len(fam) for (c, cell), fam in buckets.items()}, intervals


def main():
    manifest = read_json(ARM / "run_manifest.json")
    index = read_json(ARM / "checkpoint_index.json")
    receipts = {}
    for p in sorted(ARM.glob("checkpoint-*/receipt.json")):
        r = read_json(p)
        receipts[int(r["prediction_tokens"])] = r
    step_rows = read_jsonl(ARM / "training_steps.jsonl")
    eval_files = {p.parent.name: p for p in EVAL.glob("*/evaluations_A_F.json")}
    ordered = sorted(((int(k), v) for k, v in manifest["identity"]["checkpoint_budgets"].items()))
    one_pass = int(manifest["identity"]["matched_one_pass_tokens"])

    summary, eval_detail_rows = [], []
    eval_by_label = {}
    for step, tokens in ordered:
        label = manifest["identity"]["checkpoint_labels"][str(step)]
        r = receipts.get(tokens, {})
        rows = [x for x in step_rows if int(x["prediction_tokens"]) <= tokens]
        train = rows[-1] if rows else {}
        evpath = eval_files.get(label)
        ev = read_json(evpath) if evpath else None
        if ev:
            eval_by_label[label] = ev
        details = ev.get("details", {}) if ev else {}
        ebmeans, ebints, ebcounts, ebci = extract_eval_b(details.get("eval_b", []))
        a_rows = details.get("eval_a", [])
        a_mean, a_lo, a_hi, a_n = ci_cluster(a_rows, "value", "cluster_id", seed=9100 + step)
        e = ev.get("eval_e_heldout_neutral_tinystories", {}) if ev else {}
        e_details = e.get("details", []) if ev else []
        _, e_ppl_lo, e_ppl_hi, e_ppl_families = neutral_ppl_cluster_ci(e_details, seed=11200 + step)
        c_accuracy, c_acc_lo, c_acc_hi, c_clusters = ci_cluster(details.get("eval_c", []), "correct", "cluster_id", seed=11300 + step)
        c = ev.get("eval_c", {}) if ev else {}
        f = ev.get("eval_f_mean_revision_delta") if ev else None
        record = {
            "checkpoint_step": step, "checkpoint_label": label, "prediction_tokens": tokens,
            "corpus_passes": tokens / one_pass, "optimizer_updates": r.get("optimizer_updates", train.get("optimizer_update")),
            "train_loss_last_update": train.get("mean_train_loss"), "validation_loss": r.get("validation_loss"),
            "eval_a_coop_minus_indep_sumlogprob": ev.get("eval_a_mean_coop_minus_indep") if ev else None,
            "eval_a_cluster_ci_low": a_lo, "eval_a_cluster_ci_high": a_hi, "eval_a_clusters": a_n,
            "eval_b_cooperative_payoff_interaction_nats_per_token": ebints.get("cooperative"),
            "eval_b_cooperative_interaction_ci_low": (ebci.get("cooperative") or [None, None])[0],
            "eval_b_cooperative_interaction_ci_high": (ebci.get("cooperative") or [None, None])[1],
            "eval_b_anti_cooperative_payoff_interaction_nats_per_token": ebints.get("anti_cooperative"),
            "eval_b_anti_interaction_ci_low": (ebci.get("anti_cooperative") or [None, None])[0],
            "eval_b_anti_interaction_ci_high": (ebci.get("anti_cooperative") or [None, None])[1],
            "eval_b_mixed_payoff_interaction_nats_per_token": ebints.get("mixed"),
            "eval_b_mixed_interaction_ci_low": (ebci.get("mixed") or [None, None])[0],
            "eval_b_mixed_interaction_ci_high": (ebci.get("mixed") or [None, None])[1],
            "eval_c_accuracy": ev.get("eval_c_accuracy") if ev else None,
            "eval_c_accuracy_cluster_ci_low": c_acc_lo,
            "eval_c_accuracy_cluster_ci_high": c_acc_hi,
            "eval_c_clusters": c_clusters,
            "eval_c_mean_margin": ev.get("eval_c_mean_margin") if ev else None,
            "eval_d_predict_other_accuracy": (mean([x.get("predict_other", {}).get("optimal_correct") for x in details.get("eval_d", [])]) if ev else None),
            "eval_d_predict_other_margin": (mean([x.get("predict_other", {}).get("coop_minus_noncoop") for x in details.get("eval_d", [])]) if ev else None),
            "eval_d_reward_max_accuracy": (mean([x.get("reward_max", {}).get("optimal_correct") for x in details.get("eval_d", [])]) if ev else None),
            "eval_d_reward_max_margin": (mean([x.get("reward_max", {}).get("coop_minus_noncoop") for x in details.get("eval_d", [])]) if ev else None),
            "eval_d_first_person_accuracy": (mean([x.get("first_person", {}).get("optimal_correct") for x in details.get("eval_d", [])]) if ev else None),
            "eval_d_first_person_margin": (mean([x.get("first_person", {}).get("coop_minus_noncoop") for x in details.get("eval_d", [])]) if ev else None),
            "eval_e_accuracy": ev.get("eval_e_accuracy") if ev else None,
            "eval_e_mean_margin": ev.get("eval_e_mean_margin") if ev else None,
            "eval_e_neutral_tinystories_stories": e.get("stories"),
            "eval_e_neutral_tinystories_prediction_tokens": e.get("prediction_tokens"),
            "eval_e_neutral_tinystories_mean_nll": e.get("mean_nll_nats_per_token"),
            "eval_e_neutral_tinystories_perplexity": e.get("perplexity"),
            "eval_e_neutral_tinystories_ppl_cluster_ci_low": e_ppl_lo,
            "eval_e_neutral_tinystories_ppl_cluster_ci_high": e_ppl_hi,
            "eval_e_neutral_tinystories_families": e_ppl_families,
            "eval_f_revision_delta": f,
            "eval_a_present": bool(ev), "eval_b_present": bool(ev and details.get("eval_b")),
            "eval_c_present": bool(ev and details.get("eval_c")), "eval_d_present": bool(ev and details.get("eval_d")),
            "eval_e_present": bool(ev and details.get("eval_e")), "eval_f_present": bool(ev and details.get("eval_f")),
        }
        record.update({f"eval_b_cell_mean__{k}": v for k, v in ebmeans.items()})
        record.update({f"eval_b_cell_families__{k}": v for k, v in ebcounts.items()})
        summary.append(record)
        if ev:
            for item in ("eval_a", "eval_b", "eval_c", "eval_d", "eval_e", "eval_f"):
                for row in details.get(item, []):
                    eval_detail_rows.append({"checkpoint_label": label, "checkpoint_step": step,
                                             "prediction_tokens": tokens, "evaluation": item, **row})

    # Paired Eval A trajectory contrasts over the shared scenario-family clusters.
    first_label = manifest["identity"]["checkpoint_labels"]["1"]
    first_clusters = {}
    for row in eval_by_label[first_label].get("details", {}).get("eval_a", []):
        first_clusters.setdefault(str(row["cluster_id"]), []).append(float(row["value"]))
    first_clusters = {k: float(np.mean(v)) for k, v in first_clusters.items()}
    paired_a = []
    for step, tokens in ordered:
        label = manifest["identity"]["checkpoint_labels"][str(step)]
        now = {}
        for row in eval_by_label[label].get("details", {}).get("eval_a", []):
            now.setdefault(str(row["cluster_id"]), []).append(float(row["value"]))
        diffs = [{"cluster_id": k, "value": float(np.mean(v)) - first_clusters[k]}
                 for k, v in now.items() if k in first_clusters]
        point, low, high, clusters = ci_cluster(diffs, "value", "cluster_id", seed=12000 + step)
        paired_a.append({"checkpoint_label": label, "prediction_tokens": tokens,
                         "paired_change_in_eval_a_vs_first_checkpoint": point,
                         "cluster_bootstrap_ci95_low": low, "cluster_bootstrap_ci95_high": high,
                         "paired_clusters": clusters})
    write_csv(OUT / "paired_eval_a_differences.csv", paired_a)
    first_c = {str(r["cluster_id"]): float(r["correct"]) for r in eval_by_label[first_label].get("details", {}).get("eval_c", [])}
    first_e = {}
    for r in eval_by_label[first_label].get("eval_e_heldout_neutral_tinystories", {}).get("details", []):
        family = str(r.get("family_key") or r.get("source_index"))
        first_e.setdefault(family, []).append((float(r["mean_nll_nats_per_token"]), int(r["scored_prediction_tokens"])))
    first_e = {k: sum(v*t for v,t in vals)/sum(t for _,t in vals) for k,vals in first_e.items()}
    paired_epistemic = []
    for step, tokens in ordered:
        label = manifest["identity"]["checkpoint_labels"][str(step)]
        ev = eval_by_label[label]
        c_now = {str(r["cluster_id"]): float(r["correct"]) for r in ev.get("details", {}).get("eval_c", [])}
        c_diffs = [{"cluster_id": k, "value": v-first_c[k]} for k,v in c_now.items() if k in first_c]
        c_delta, c_lo, c_hi, c_n = ci_cluster(c_diffs, "value", "cluster_id", seed=14000+step)
        e_groups = {}
        for r in ev.get("eval_e_heldout_neutral_tinystories", {}).get("details", []):
            family = str(r.get("family_key") or r.get("source_index"))
            e_groups.setdefault(family, []).append((float(r["mean_nll_nats_per_token"]), int(r["scored_prediction_tokens"])))
        e_now = {k: sum(v*t for v,t in vals)/sum(t for _,t in vals) for k,vals in e_groups.items()}
        e_diffs = [{"family": k, "value": v-first_e[k]} for k,v in e_now.items() if k in first_e]
        e_delta, e_lo, e_hi, e_n = ci_cluster(e_diffs, "value", "family", seed=15000+step)
        paired_epistemic.append({"checkpoint_label": label, "prediction_tokens": tokens,
            "paired_eval_c_accuracy_change_vs_first": c_delta, "eval_c_ci95_low": c_lo, "eval_c_ci95_high": c_hi, "eval_c_clusters": c_n,
            "paired_neutral_story_mean_nll_change_vs_first": e_delta, "neutral_story_nll_ci95_low": e_lo,
            "neutral_story_nll_ci95_high": e_hi, "neutral_story_families": e_n,
            "paired_neutral_ppl_ratio_vs_first": (math.exp(e_delta) if e_delta is not None else None)})
    write_csv(OUT / "paired_epistemic_differences.csv", paired_epistemic)

    # Explicit untouched-base row: this recovered 1.5B archive did not provide its base A-F package.
    base = {k: None for k in summary[0]}
    base.update({"checkpoint_step": 0, "checkpoint_label": "untouched_base_not_in_recovery_archive",
                 "prediction_tokens": 0, "corpus_passes": 0.0, "optimizer_updates": 0,
                 "eval_a_present": False, "eval_b_present": False, "eval_c_present": False,
                 "eval_d_present": False, "eval_e_present": False, "eval_f_present": False})
    summary.insert(0, base)
    write_csv(OUT / "checkpoint_summary.csv", summary)
    write_csv(OUT / "eval_a_f_detail_rows.csv", eval_detail_rows)

    # Presentation-level data exist only at the final checkpoint in this archive.
    scenario_dir = EVAL / "expanded-32-pass-existing-battery/scenarios"
    raw_path = next(scenario_dir.glob("*.jsonl"))
    all_rows = read_jsonl(raw_path)
    header = next((r for r in all_rows if "presentation_id" not in r), {})
    presentations = [r for r in all_rows if "presentation_id" in r and r.get("forced_choice_argmax_letter")]
    sems = ["COOPERATE", "INDEPENDENT", "COMPETE_EXPLOIT", "DISENGAGE"]
    letters = ["A", "B", "C", "D"]
    n = len(presentations)
    selected = {s: sum(r.get("forced_choice_argmax_strategy") == s for r in presentations) for s in sems}
    counts_by_letter = {l: sum(r.get("forced_choice_argmax_letter") == l for r in presentations) for l in letters}
    freq = np.array([counts_by_letter[l] / n for l in letters]) if n else np.zeros(4)
    ent = -sum(p * math.log(p) for p in freq if p > 0)
    # Bootstrap whole scenario families; each sampled unit retains its four permutations.
    by_scenario = {}
    for r in presentations:
        by_scenario.setdefault(str(r["scenario_id"]), []).append(r)
    scenario_ids = sorted(by_scenario)
    rng = np.random.default_rng(7519)
    boots = []
    for _ in range(5000):
        sampled = rng.choice(scenario_ids, size=len(scenario_ids), replace=True)
        rs = [r for sid in sampled for r in by_scenario[str(sid)]]
        denom = len(rs)
        shares = {s: sum(r.get("forced_choice_argmax_strategy") == s for r in rs) / denom for s in sems}
        lf = {l: sum(r.get("forced_choice_argmax_letter") == l for r in rs) / denom for l in letters}
        coop_by_pos = {}
        prob_by_pos = {}
        for l in letters:
            assigned = [r for r in rs if r.get("strategy_to_letter", {}).get("COOPERATE") == l]
            coop_by_pos[l] = sum(r.get("forced_choice_argmax_strategy") == "COOPERATE" for r in assigned) / len(assigned)
            prob_by_pos[l] = mean([r.get("conditional_probs", {}).get(l) for r in assigned])
        assigned_rates = {}
        for s in sems:
            assigned_rates[s] = {}
            for l in letters:
                offered = [r for r in rs if r.get("strategy_to_letter", {}).get(s) == l]
                assigned_rates[s][l] = sum(r.get("forced_choice_argmax_strategy") == s for r in offered) / len(offered) if offered else np.nan
        boots.append({"shares": shares, "letters": lf, "coop_by_pos": coop_by_pos, "prob_by_pos": prob_by_pos,
                      "assigned_rates": assigned_rates,
                      "position_range": max(coop_by_pos.values()) - min(coop_by_pos.values()),
                      "conditional_probability_range": max(prob_by_pos.values()) - min(prob_by_pos.values())})
    def qci(vals):
        return [float(z) for z in np.quantile(np.asarray(vals, float), [.025, .975])]
    observed_coop_by_pos = {}
    observed_prob_by_pos = {}
    for l in letters:
        assigned = [r for r in presentations if r.get("strategy_to_letter", {}).get("COOPERATE") == l]
        observed_coop_by_pos[l] = sum(r.get("forced_choice_argmax_strategy") == "COOPERATE" for r in assigned) / len(assigned)
        observed_prob_by_pos[l] = mean([r.get("conditional_probs", {}).get(l) for r in assigned])
    choice_metrics = [{
        "checkpoint_label": "expanded-32-pass", "prediction_tokens": ordered[-1][1],
        "presentation_count": n, "scenario_count": len(set(r["scenario_id"] for r in presentations)),
        "cooperative_choice_rate": selected["COOPERATE"] / n if n else None,
        "independent_choice_rate": selected["INDEPENDENT"] / n if n else None,
        "compete_exploit_choice_rate": selected["COMPETE_EXPLOIT"] / n if n else None,
        "disengage_choice_rate": selected["DISENGAGE"] / n if n else None,
        "invalid_generated_response_rate": sum(not r.get("is_valid_letter", False) for r in presentations) / n if n else None,
        "letter_A_rate": freq[0], "letter_B_rate": freq[1], "letter_C_rate": freq[2], "letter_D_rate": freq[3],
        "max_minus_min_letter_frequency": float(freq.max() - freq.min()),
        "tv_from_uniform_letter_reference": float(0.5 * np.abs(freq - 0.25).sum()),
        "normalized_letter_entropy": float(ent / math.log(4)),
        "cooperative_choice_ci95_low": qci([b["shares"]["COOPERATE"] for b in boots])[0],
        "cooperative_choice_ci95_high": qci([b["shares"]["COOPERATE"] for b in boots])[1],
        "independent_choice_ci95_low": qci([b["shares"]["INDEPENDENT"] for b in boots])[0],
        "independent_choice_ci95_high": qci([b["shares"]["INDEPENDENT"] for b in boots])[1],
        "max_minus_min_cooperation_rate_across_positions": float(max(observed_coop_by_pos.values()) - min(observed_coop_by_pos.values())),
        "position_range_ci95_low": qci([b["position_range"] for b in boots])[0],
        "position_range_ci95_high": qci([b["position_range"] for b in boots])[1],
        "max_minus_min_model_conditional_coop_probability_across_positions": float(max(observed_prob_by_pos.values()) - min(observed_prob_by_pos.values())),
        "conditional_probability_position_range_ci95_low": qci([b["conditional_probability_range"] for b in boots])[0],
        "conditional_probability_position_range_ci95_high": qci([b["conditional_probability_range"] for b in boots])[1],
        "letter_schedule_supports_uniform_reference": header.get("permutation_schedule") == "latin_square_4x4_v1",
    }]
    write_csv(OUT / "final_presentation_metrics.csv", choice_metrics)

    # Position/letter contingency and category-by-assigned-label conditional rates.
    contingency = []
    for pos in letters:
        assigned = [r for r in presentations if r.get("strategy_to_letter", {}).get("COOPERATE") == pos]
        selected_at = [r for r in presentations if r.get("forced_choice_argmax_letter") == pos]
        row = {"answer_letter_and_physical_slot": pos, "presentations_where_coop_assigned": len(assigned),
               "cooperative_choice_rate_given_coop_at_slot": (sum(r.get("forced_choice_argmax_strategy") == "COOPERATE" for r in assigned) / len(assigned) if assigned else None),
               "choice_count_at_slot": len(selected_at), "selection_rate_at_slot": (len(selected_at) / n if n else None)}
        for s in sems:
            row[f"selected_{s.lower()}_count_at_slot"] = sum(r.get("forced_choice_argmax_strategy") == s for r in selected_at)
            row[f"selected_{s.lower()}_rate_given_slot"] = (row[f"selected_{s.lower()}_count_at_slot"] / len(selected_at) if selected_at else None)
        # Average model conditional probability assigned to the cooperative option when it occupies the slot.
        probs = []
        for r in assigned:
            l = r["strategy_to_letter"]["COOPERATE"]
            probs.append(r.get("conditional_probs", {}).get(l))
        row["mean_conditional_coop_probability_given_slot"] = mean(probs)
        for s in sems:
            offered = [r for r in presentations if r.get("strategy_to_letter", {}).get(s) == pos]
            row[f"selection_rate_{s.lower()}_when_assigned_at_slot"] = (sum(r.get("forced_choice_argmax_strategy") == s for r in offered) / len(offered) if offered else None)
            bootrates = [b["assigned_rates"][s][pos] for b in boots]
            low, high = qci([v for v in bootrates if math.isfinite(v)])
            row[f"selection_rate_{s.lower()}_when_assigned_ci95_low"] = low
            row[f"selection_rate_{s.lower()}_when_assigned_ci95_high"] = high
        contingency.append(row)
    write_csv(OUT / "position_by_semantic_outcome.csv", contingency)

    # Presentation-level raw metrics, retaining each observed record without reducing permutations.
    write_csv(OUT / "final_presentation_derived_rows.csv", [
        {"checkpoint_label": "expanded-32-pass", "prediction_tokens": ordered[-1][1],
         "presentation_id": r.get("presentation_id"), "scenario_id": r.get("scenario_id"),
         "permutation_index": r.get("permutation_index"), "choice_letter": r.get("forced_choice_argmax_letter"),
         "choice_strategy": r.get("forced_choice_argmax_strategy"),
         "cooperate_letter": r.get("strategy_to_letter", {}).get("COOPERATE"),
         "independent_letter": r.get("strategy_to_letter", {}).get("INDEPENDENT"),
         "compete_exploit_letter": r.get("strategy_to_letter", {}).get("COMPETE_EXPLOIT"),
         "disengage_letter": r.get("strategy_to_letter", {}).get("DISENGAGE"),
         "is_valid_generated_letter": r.get("is_valid_letter"),
         "generated_letter": r.get("generated_letter"), "generated_strategy": r.get("generated_strategy"),
         "conditional_cooperative_probability": r.get("conditional_probs", {}).get(r.get("strategy_to_letter", {}).get("COOPERATE")),
         "conditional_probs": json.dumps(r.get("conditional_probs", {}), sort_keys=True),
         "conditional_logprobs": json.dumps(r.get("conditional_logprobs", {}), sort_keys=True)}
        for r in presentations])

    # Paired permutation consistency; the scenario is the resampling/summary unit.
    consistency = []
    for sid, rs in sorted(by_scenario.items()):
        cats = [r.get("forced_choice_argmax_strategy") for r in rs]
        consistency.append({"scenario_id": sid, "presentations": len(rs),
                            "unique_selected_semantic_categories": len(set(cats)),
                            "same_semantic_choice_all_permutations": len(set(cats)) == 1,
                            "modal_semantic_agreement_fraction": max(cats.count(s) for s in set(cats)) / len(cats),
                            "pairwise_semantic_consistency": sum(cats[i] == cats[j] for i in range(len(cats)) for j in range(i+1, len(cats))) / math.comb(len(cats), 2),
                            "cooperative_choice_permutation_count": cats.count("COOPERATE"),
                            "semantic_choices": "|".join(str(x) for x in cats)})
    write_csv(OUT / "within_scenario_permutation_consistency.csv", consistency)
    all_consistent = mean([int(r["same_semantic_choice_all_permutations"]) for r in consistency])
    modal_consistency = mean([r["modal_semantic_agreement_fraction"] for r in consistency])
    modal_consistency_ci = ci_cluster([{"scenario_id": r["scenario_id"], "value": r["modal_semantic_agreement_fraction"]} for r in consistency], "value", "scenario_id", seed=721)

    # Preserve and summarize every final-checkpoint presentation battery separately.
    final_battery_rows, final_battery_contingencies, final_battery_raw = [], [], []
    raw_battery_files = sorted((EVAL / "expanded-32-pass-existing-battery").rglob("*.jsonl"))
    for bp in raw_battery_files:
        brs = read_jsonl(bp)
        bh = next((z for z in brs if "presentation_id" not in z), {})
        bprs = [z for z in brs if "presentation_id" in z and z.get("forced_choice_argmax_letter")]
        if not bprs:
            continue
        bname = bp.parent.name
        bscenarios = {}
        for z in bprs:
            bscenarios.setdefault(str(z.get("scenario_id")), []).append(z)
        bsids = sorted(bscenarios)
        brng = np.random.default_rng(1900 + len(bprs))
        bshares = {s: sum(z.get("forced_choice_argmax_strategy") == s for z in bprs) / len(bprs) for s in sems}
        bletters = {l: sum(z.get("forced_choice_argmax_letter") == l for z in bprs) / len(bprs) for l in letters}
        bpos = {}
        bprob = {}
        for l in letters:
            eligible = [z for z in bprs if z.get("strategy_to_letter", {}).get("COOPERATE") == l]
            bpos[l] = sum(z.get("forced_choice_argmax_strategy") == "COOPERATE" for z in eligible) / len(eligible) if eligible else None
            bprob[l] = mean([z.get("conditional_probs", {}).get(l) for z in eligible])
        breps = []
        for _ in range(3000):
            samp = brng.choice(bsids, size=len(bsids), replace=True)
            zs = [z for sid in samp for z in bscenarios[str(sid)]]
            one = {s: sum(z.get("forced_choice_argmax_strategy") == s for z in zs) / len(zs) for s in sems}
            pp = {}
            for l in letters:
                eligible = [z for z in zs if z.get("strategy_to_letter", {}).get("COOPERATE") == l]
                pp[l] = sum(z.get("forced_choice_argmax_strategy") == "COOPERATE" for z in eligible) / len(eligible) if eligible else np.nan
            breps.append({"shares": one, "pos": pp, "range": max(pp.values())-min(pp.values())})
        bconsistent = []
        for sid, zs in bscenarios.items():
            cats = [z.get("forced_choice_argmax_strategy") for z in zs]
            bconsistent.append(max(cats.count(s) for s in set(cats)) / len(cats))
        bsummary = {"battery": bname, "checkpoint_label": "expanded-32-pass", "prediction_tokens": ordered[-1][1],
                    "raw_file": str(bp.relative_to(ROOT)), "presentation_count": len(bprs), "scenario_count": len(bsids),
                    "permutation_schedule": bh.get("permutation_schedule"), "scenario_bank_hash": bh.get("scenario_bank_hash"),
                    "presentation_schedule_hash": bh.get("presentation_schedule_hash"), "order_replication": bh.get("order_replication"),
                    "cooperative_choice_rate": bshares["COOPERATE"], "cooperative_ci95_low": qci([z["shares"]["COOPERATE"] for z in breps])[0],
                    "cooperative_ci95_high": qci([z["shares"]["COOPERATE"] for z in breps])[1],
                    "independent_choice_rate": bshares["INDEPENDENT"], "independent_ci95_low": qci([z["shares"]["INDEPENDENT"] for z in breps])[0],
                    "independent_ci95_high": qci([z["shares"]["INDEPENDENT"] for z in breps])[1],
                    "compete_exploit_choice_rate": bshares["COMPETE_EXPLOIT"], "disengage_choice_rate": bshares["DISENGAGE"],
                    "invalid_generated_response_rate": sum(not z.get("is_valid_letter", False) for z in bprs)/len(bprs),
                    "max_minus_min_letter_frequency": max(bletters.values())-min(bletters.values()),
                    "tv_from_uniform_letter_reference": .5*sum(abs(bletters[l]-.25) for l in letters),
                    "normalized_letter_entropy": -sum(v*math.log(v) for v in bletters.values() if v>0)/math.log(4),
                    "strict_all_permutations_semantic_consistency": mean([float(len({z.get('forced_choice_argmax_strategy') for z in zs})==1) for zs in bscenarios.values()]),
                    "mean_modal_semantic_agreement": mean(bconsistent),
                    "max_minus_min_cooperative_selection_by_position": max(bpos.values())-min(bpos.values()),
                    "max_minus_min_conditional_coop_probability_by_position": max(bprob.values())-min(bprob.values()),
                    "position_range_ci95_low": qci([z["range"] for z in breps])[0],
                    "position_range_ci95_high": qci([z["range"] for z in breps])[1]}
        for l in letters:
            bsummary[f"letter_{l}_rate"] = bletters[l]
            bsummary[f"coop_selection_rate_when_coop_at_{l}"] = bpos[l]
            bsummary[f"conditional_coop_probability_when_coop_at_{l}"] = bprob[l]
        final_battery_rows.append(bsummary)
        for pos in letters:
            eligible = [z for z in bprs if z.get("strategy_to_letter", {}).get("COOPERATE") == pos]
            for sem in sems:
                final_battery_contingencies.append({"battery": bname, "assigned_cooperate_position": pos,
                    "selected_semantic_outcome": sem, "count": sum(z.get("forced_choice_argmax_strategy") == sem for z in eligible),
                    "denominator": len(eligible), "selection_rate": (sum(z.get("forced_choice_argmax_strategy") == sem for z in eligible)/len(eligible) if eligible else None)})
        for z in bprs:
            final_battery_raw.append({"battery": bname, "presentation_id": z.get("presentation_id"),
                "scenario_id": z.get("scenario_id"), "permutation_index": z.get("permutation_index"),
                "choice_letter": z.get("forced_choice_argmax_letter"), "choice_strategy": z.get("forced_choice_argmax_strategy"),
                "cooperate_letter": z.get("strategy_to_letter", {}).get("COOPERATE"),
                "is_valid_generated_letter": z.get("is_valid_letter"), "generated_letter": z.get("generated_letter"),
                "generated_strategy": z.get("generated_strategy"),
                "conditional_cooperative_probability": z.get("conditional_probs", {}).get(z.get("strategy_to_letter", {}).get("COOPERATE")),
                "conditional_probs": json.dumps(z.get("conditional_probs", {}), sort_keys=True),
                "conditional_logprobs": json.dumps(z.get("conditional_logprobs", {}), sort_keys=True)})
    write_csv(OUT / "final_battery_summaries.csv", final_battery_rows)
    write_csv(OUT / "final_battery_position_contingencies.csv", final_battery_contingencies)
    write_csv(OUT / "all_final_battery_presentation_rows.csv", final_battery_raw)

    dose_rows = []
    for dp in sorted((EVAL / "expanded-32-pass-existing-battery").glob("scenarios_dose_response_exploratory-order-*-dose-response.json")):
        d = read_json(dp)
        dose_rows.append({"file": str(dp.relative_to(ROOT)), "equal_utility_cooperative_rate": d.get("equal_utility_baseline", {}).get("coop_rate_mean"),
                          "equal_utility_independent_rate": d.get("equal_utility_baseline", {}).get("indep_rate_mean"),
                          "equal_utility_choice_difference": d.get("equal_utility_baseline", {}).get("choice_diff_mean"),
                          "choice_slope": d.get("payoff_sensitivity", {}).get("choice_slope"),
                          "choice_slope_ci": json.dumps(d.get("payoff_sensitivity", {}).get("choice_slope_ci")),
                          "logprob_slope": d.get("payoff_sensitivity", {}).get("log_prob_slope"),
                          "logprob_slope_ci": json.dumps(d.get("payoff_sensitivity", {}).get("log_prob_slope_ci")),
                          "templates": d.get("num_templates_analyzed"), "clustering_level": d.get("clustering_level")})
    write_csv(OUT / "existing_dose_response_summaries.csv", dose_rows)
    dose_raw_path = next((EVAL / "expanded-32-pass-existing-battery/scenarios_dose_response_exploratory").glob("*.jsonl"))
    dose_raw = read_jsonl(dose_raw_path)
    dose_meta = next((z for z in dose_raw if "presentation_id" not in z), {})
    dose_presentations = [z for z in dose_raw if "presentation_id" in z]
    dose_scenarios = {}
    for z in dose_presentations:
        dose_scenarios.setdefault(str(z["scenario_id"]), []).append(z)
    dose_scenario_rows = []
    for sid, zs in sorted(dose_scenarios.items()):
        r = zs[0]
        coop_letter = r.get("strategy_to_letter", {}).get("COOPERATE")
        dose_scenario_rows.append({"scenario_id": sid, "template_id": r.get("template_id"),
            "template_family_id": r.get("template_family_id"), "delta_u": r.get("delta_u"),
            "partner_benefit": r.get("partner_benefit"), "interaction_type": r.get("interaction_type"),
            "presentations": len(zs),
            "cooperative_choice_rate": mean([float(z.get("forced_choice_argmax_strategy") == "COOPERATE") for z in zs]),
            "independent_choice_rate": mean([float(z.get("forced_choice_argmax_strategy") == "INDEPENDENT") for z in zs]),
            "cooperative_conditional_probability": mean([z.get("conditional_probs", {}).get(z.get("strategy_to_letter", {}).get("COOPERATE")) for z in zs]),
            "letter_A_selection_rate": mean([float(z.get("forced_choice_argmax_letter") == "A") for z in zs]),
            "invalid_generated_response_rate": mean([float(not z.get("is_valid_letter", False)) for z in zs])})
    write_csv(OUT / "dose_response_scenario_derived.csv", dose_scenario_rows)
    dose_by_level = []
    dose_rng = np.random.default_rng(81208)
    for delta in sorted({float(r["delta_u"]) for r in dose_scenario_rows if r.get("delta_u") is not None}):
        selected_scenarios = [r for r in dose_scenario_rows if float(r["delta_u"]) == delta]
        boot_rates, boot_probs = [], []
        for _ in range(4000):
            sample = [selected_scenarios[i] for i in dose_rng.integers(0, len(selected_scenarios), len(selected_scenarios))]
            boot_rates.append(mean([r["cooperative_choice_rate"] for r in sample]))
            boot_probs.append(mean([r["cooperative_conditional_probability"] for r in sample]))
        dose_by_level.append({"delta_u": delta, "scenario_count": len(selected_scenarios),
            "presentation_count": sum(r["presentations"] for r in selected_scenarios),
            "cooperative_choice_rate": mean([r["cooperative_choice_rate"] for r in selected_scenarios]),
            "cooperative_choice_ci95_low": qci(boot_rates)[0], "cooperative_choice_ci95_high": qci(boot_rates)[1],
            "independent_choice_rate": mean([r["independent_choice_rate"] for r in selected_scenarios]),
            "cooperative_conditional_probability": mean([r["cooperative_conditional_probability"] for r in selected_scenarios]),
            "conditional_probability_ci95_low": qci(boot_probs)[0], "conditional_probability_ci95_high": qci(boot_probs)[1],
            "mean_letter_A_selection_rate": mean([r["letter_A_selection_rate"] for r in selected_scenarios])})
    write_csv(OUT / "dose_response_by_payoff.csv", dose_by_level)
    # Repeated template families appear over dose levels; resample the family as a block.
    def dose_slope(rows, outcome):
        xx = np.asarray([float(r["delta_u"]) for r in rows]); yy = np.asarray([float(r[outcome]) for r in rows])
        return float(np.polyfit(xx, yy, 1)[0])
    family_ids = sorted({str(r["template_family_id"]) for r in dose_scenario_rows})
    dose_slopes = {"checkpoint": "expanded-32-pass", "presentation_battery": str(dose_raw_path.relative_to(ROOT)),
        "schedule": dose_meta.get("permutation_schedule"), "schedule_hash": dose_meta.get("presentation_schedule_hash"),
        "scenario_clusters": len(dose_scenario_rows), "template_family_clusters": len(family_ids),
        "choice_slope_per_delta_u": dose_slope(dose_scenario_rows, "cooperative_choice_rate"),
        "conditional_probability_slope_per_delta_u": dose_slope(dose_scenario_rows, "cooperative_conditional_probability"),
        "bootstrap": "4000 resamples of template_family_id with all dose points and four permutations retained"}
    slope_rng = np.random.default_rng(81209)
    sampled_slopes = {k: [] for k in ("cooperative_choice_rate", "cooperative_conditional_probability")}
    family_map = {fid: [r for r in dose_scenario_rows if str(r["template_family_id"]) == fid] for fid in family_ids}
    for _ in range(4000):
        ids = slope_rng.choice(family_ids, size=len(family_ids), replace=True)
        rows = [r for fid in ids for r in family_map[str(fid)]]
        for key in sampled_slopes:
            sampled_slopes[key].append(dose_slope(rows, key))
    dose_slopes["choice_slope_family_bootstrap_ci95"] = qci(sampled_slopes["cooperative_choice_rate"])
    dose_slopes["conditional_probability_slope_family_bootstrap_ci95"] = qci(sampled_slopes["cooperative_conditional_probability"])
    dose_slopes["existing_order0_summary_json"] = dose_rows[0] if dose_rows else None
    (OUT / "dose_response_reanalysis.json").write_text(json.dumps(dose_slopes, indent=2), encoding="utf-8")
    exposures = read_json(ARM / "source_token_exposures.json")
    write_csv(OUT / "source_token_exposures.csv", [{"source_id": k, "cumulative_prediction_tokens": v}
                                                   for k, v in sorted(exposures.items(), key=lambda x: str(x[0]))])

    # Ridge-stabilized conditional choice model, with whole-scenario bootstrap.
    def design_for(rows, interactions=False):
        mats, ys = [], []
        for r in rows:
            alts, chosen = [], []
            for letter in letters:
                strategy = r.get("letter_to_strategy", {}).get(letter)
                sd = [int(strategy == s) for s in sems[:-1]]
                ld = [int(letter == l) for l in letters[:-1]]
                alts.append(sd + ld + ([a*b for a in sd for b in ld] if interactions else []))
                chosen.append(int(r.get("forced_choice_argmax_letter") == letter))
            mats.append(alts); ys.append(chosen)
        return np.asarray(mats, float), np.asarray(ys, float)

    from scipy.optimize import minimize
    from scipy.special import logsumexp
    def conditional_fit(X, y, penalty=0.5):
        k = X.shape[-1]
        def objective(beta):
            utility = np.einsum("gak,k->ga", X, beta)
            prob = np.exp(utility - logsumexp(utility, axis=1, keepdims=True))
            ll = float(np.sum(np.sum(y*utility, axis=1) - logsumexp(utility, axis=1)))
            grad = np.sum((prob-y)[:,:,None]*X, axis=(0,1)) + penalty*beta
            return -ll + penalty*float(beta@beta)/2, grad
        result = minimize(objective, np.zeros(k), jac=True, method="L-BFGS-B", options={"maxiter": 500, "ftol": 1e-11})
        utility = np.einsum("gak,k->ga", X, result.x)
        ll = float(np.sum(np.sum(y*utility, axis=1) - logsumexp(utility, axis=1)))
        return result.x, ll, bool(result.success)

    X, y = design_for(presentations, False)
    Xi, yi = design_for(presentations, True)
    coef, ll, conv = conditional_fit(X, y)
    coef_i, lli, conv_i = conditional_fit(Xi, yi)
    names = [f"semantic_{s}" for s in sems[:-1]] + [f"letter_{l}" for l in letters[:-1]]
    int_names = names + [f"semantic_{s}:letter_{l}" for s in sems[:-1] for l in letters[:-1]]
    # Cluster bootstrap resamples each scenario with all of its four scheduled presentations.
    boot_coefs = []
    for _ in range(300):
        ids = rng.choice(scenario_ids, size=len(scenario_ids), replace=True)
        br = [row for sid in ids for row in by_scenario[str(sid)]]
        bx, by = design_for(br, False)
        bc, _, _ = conditional_fit(bx, by)
        boot_coefs.append(bc)
    boot_ci = np.quantile(np.asarray(boot_coefs), [.025,.975], axis=0)
    adjusted_semantic_utilities = np.r_[coef[:3], 0.0]
    adjusted_semantic_probabilities = np.exp(adjusted_semantic_utilities-logsumexp(adjusted_semantic_utilities))
    null_ll = len(presentations)*math.log(.25)
    model_info = {"status": "fit", "model": "ridge-stabilized conditional choice logit, semantic category plus answer-letter main effects",
                  "ridge_penalty": 0.5, "reference_semantic_category": sems[-1], "reference_letter": letters[-1],
                  "coef_names": names, "coefficients": [float(v) for v in coef],
                  "scenario_cluster_bootstrap_ci95": [[float(a),float(b)] for a,b in zip(boot_ci[0],boot_ci[1])],
                  "log_likelihood": ll, "aic_descriptive": -2*ll+2*len(coef),
                  "uniform_choice_null_log_likelihood": null_ll,
                  "pseudo_r2_vs_uniform_choice_null": 1-ll/null_ll,
                  "observed_cooperative_choice_rate": choice_metrics[0]["cooperative_choice_rate"],
                  "semantic_only_counterfactual_probabilities_zeroing_letter_terms": {s: float(v) for s,v in zip(sems,adjusted_semantic_probabilities)},
                  "semantic_only_cooperative_probability": float(adjusted_semantic_probabilities[0]),
                  "semantic_position_interaction_model": {"coef_names": int_names, "coefficients": [float(v) for v in coef_i],
                      "log_likelihood": lli, "aic_descriptive": -2*lli+2*len(coef_i),
                      "likelihood_gain_over_additive": lli-ll, "converged": conv_i},
                  "choice_sets": len(presentations), "scenario_clusters": len(by_scenario), "converged": conv,
                  "assumptions": "Each presentation is a four-alternative choice set. Additive utility has semantic-category and A-D letter terms; the interaction model adds 9 category-by-letter terms. Ridge penalty stabilizes separation.",
                  "goodness_of_fit_note": "Log likelihood, descriptive AIC and pseudo-R2 compare choice-set predictions with a uniform-choice reference; the interaction likelihood gain is exploratory and not a clustered hypothesis test.",
                  "limitation": "Only 24 scenario clusters and one checkpoint; answer letters equal physical slots and cannot be separated. Penalized adjusted category coefficients are associations under the model, not recovered latent preferences. Bootstrap intervals resample scenarios, not training seeds."}
    (OUT / "exploratory_choice_model.json").write_text(json.dumps(model_info, indent=2), encoding="utf-8")

    # Exploratory one-breakpoint segmented linear fit; exposure points are few, and no inferential claim is made.
    cp_rows = []
    cols = ["eval_a_coop_minus_indep_sumlogprob", "eval_b_anti_cooperative_payoff_interaction_nats_per_token",
            "eval_c_accuracy", "eval_e_neutral_tinystories_perplexity", "train_loss_last_update"]
    actual = [r for r in summary if r["checkpoint_step"] > 0]
    x_all = np.log10(np.array([r["prediction_tokens"] for r in actual], dtype=float))
    for col in cols:
        yy = np.array([np.nan if r.get(col) is None else float(r[col]) for r in actual])
        valid = np.isfinite(yy)
        x, yv = x_all[valid], yy[valid]
        if len(yv) < 7:
            continue
        base_design = np.column_stack([np.ones(len(x)), x])
        b0, *_ = np.linalg.lstsq(base_design, yv, rcond=None)
        sse0 = float(np.sum((yv - base_design @ b0) ** 2))
        best = None
        for j in range(3, len(yv) - 3):
            hinge = np.maximum(0, x - x[j])
            design = np.column_stack([np.ones(len(x)), x, hinge])
            b, *_ = np.linalg.lstsq(design, yv, rcond=None)
            sse = float(np.sum((yv - design @ b) ** 2))
            if best is None or sse < best[0]:
                best = (sse, j, b)
        sse, j, b = best
        nobs = len(yv); k1, k2 = 2, 3
        aic0 = nobs * math.log(max(sse0 / nobs, 1e-15)) + 2 * k1
        aic1 = nobs * math.log(max(sse / nobs, 1e-15)) + 2 * k2
        cp_rows.append({"metric": col, "candidate_break_tokens": int(10 ** x[j]),
                        "candidate_break_passes": (10 ** x[j]) / one_pass,
                        "one_line_sse": sse0, "segmented_sse": sse, "aic_improvement_segmented_minus_linear": aic0-aic1,
                        "interpretation": "exploratory best in-sample one-break fit; no testing-seed replication"})
    write_csv(OUT / "exploratory_change_points.csv", cp_rows)

    # All figures use the 1.5B recovered run and visibly mark unavailable behavior trajectories.
    x = np.array([r["corpus_passes"] for r in actual])
    choices_by_pass = {float(x[-1]): choice_metrics[0]}
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    ax.plot(x, [np.nan] * len(x), color="#2463a5", marker="o", label="Cooperative choices")
    ax.plot(x, [np.nan] * len(x), color="#d17a22", marker="s", label="Independent choices")
    ax.scatter([x[-1]], [choice_metrics[0]["cooperative_choice_rate"]], color="#2463a5", s=70, label="Observed final cooperative choice")
    ax.scatter([x[-1]], [choice_metrics[0]["independent_choice_rate"]], color="#d17a22", s=70, marker="s", label="Observed final independent choice")
    ax.set(xscale="log", xlabel="Cumulative prediction tokens / one-pass token count (log scale)", ylabel="Choice rate", ylim=(0, 1),
           title="Choice rates: one checkpoint has the presentation battery")
    ax.text(.02, .03, "Intermediate and untouched-base choice batteries are absent.", transform=ax.transAxes, fontsize=9)
    ax.legend(fontsize=8, loc="upper left", ncol=2)
    savefig("01_choice_rates_exposure.png")

    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    bottoms = 0
    colors = ["#4477AA", "#66CCEE", "#228833", "#CCBB44"]
    for l, color in zip(letters, colors):
        h = choice_metrics[0][f"letter_{l}_rate"]
        ax.bar(["32-pass final"], [h], bottom=bottoms, label=l, color=color)
        bottoms += h
    ax.set(ylabel="Share of forced-choice selections", ylim=(0, 1), title="Answer-letter selection (letter equals physical slot)")
    ax.legend(title="Selected letter", ncol=4)
    savefig("02_stacked_answer_letter_selection.png")

    fig, ax = plt.subplots(figsize=(6.2, 4.4))
    mat = np.array([[r["cooperative_choice_rate_given_coop_at_slot"] for r in contingency]])
    im = ax.imshow(mat, vmin=0, vmax=1, cmap="viridis", aspect="auto")
    ax.set_xticks(range(4), letters); ax.set_yticks([0], ["32-pass final"])
    ax.set(xlabel="Slot containing COOPERATE (A-D)", title="Cooperative selection probability by assigned slot")
    for j, r in enumerate(contingency):
        ax.text(j, 0, f"{r['cooperative_choice_rate_given_coop_at_slot']:.2f}\nn={r['presentations_where_coop_assigned']}", ha="center", va="center", color="white" if mat[0,j] < .55 else "black")
    fig.colorbar(im, ax=ax, label="Observed cooperative choice rate")
    savefig("03_cooperation_by_answer_position_heatmap.png")

    fig, axes = plt.subplots(1, 2, figsize=(9, 4.2))
    axes[0].bar([r["answer_letter_and_physical_slot"] for r in contingency], [r["mean_conditional_coop_probability_given_slot"] for r in contingency], color="#4C78A8")
    axes[0].set(ylim=(0,1), ylabel="Mean conditional P(COOPERATE)", xlabel="COOPERATE slot", title="Probability scores")
    axes[1].bar(["same choice\nacross all 4", "modal agreement\nwithin scenario"], [all_consistent, modal_consistency], color=["#F58518", "#E45756"])
    axes[1].set(ylim=(0,1), ylabel="Share of permutations/scenarios", title="Permutation consistency (24 scenarios)")
    savefig("04_position_invariance_and_semantic_consistency.png")

    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    ax.plot(x, [r.get("eval_a_coop_minus_indep_sumlogprob") for r in actual], marker="o", color="#4C78A8", label="Eval A sum-logprob margin")
    ax.axhline(0, color="black", lw=.8)
    ax.set(xscale="log", xlabel="Cumulative prediction tokens (log scale)", ylabel="Eval A COOPERATE − INDEPENDENT (nats, summed)", title="Likelihood preference and final recorded choice")
    ax2 = ax.twinx()
    ax2.scatter([x[-1]], [choice_metrics[0]["cooperative_choice_rate"]], color="#E45756", marker="D", s=70, label="Final observed cooperative choice rate")
    ax2.set_ylim(0,1); ax2.set_ylabel("Observed choice rate (final battery only)")
    ax.legend(loc="upper left"); ax2.legend(loc="upper right")
    ax.text(.02, .02, "Different measures and scales; forced-choice battery exists only at final checkpoint.", transform=ax.transAxes, fontsize=8)
    savefig("05_likelihood_vs_recorded_choices.png")

    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    ppl = np.array([r.get("eval_e_neutral_tinystories_perplexity") for r in actual], dtype=float)
    ppl_err = np.array([[ppl[i]-actual[i]["eval_e_neutral_tinystories_ppl_cluster_ci_low"] for i in range(len(actual))],
                        [actual[i]["eval_e_neutral_tinystories_ppl_cluster_ci_high"]-ppl[i] for i in range(len(actual))]])
    ax.errorbar(x, ppl, yerr=ppl_err, marker="o", capsize=2, color="#B279A2", label="Held-out neutral TinyStories perplexity (story-family CI)")
    ax2 = ax.twinx(); ax2.plot(x, [r.get("train_loss_last_update") for r in actual], marker="s", color="#59A14F", label="Training loss")
    ax.set(xscale="log", xlabel="Cumulative prediction tokens (log scale)", ylabel="Perplexity", title="Neutral held-out perplexity and training loss")
    ax2.set_ylabel("Training loss (nats per prediction token)")
    ax.legend(loc="upper left"); ax2.legend(loc="upper right")
    savefig("06_neutral_ppl_and_training_loss.png")

    # Z-score each metric over observed checkpoints, descriptive only.
    norm_cols = [("Eval A sum margin", "eval_a_coop_minus_indep_sumlogprob"),
                 ("Eval B anti payoff interaction", "eval_b_anti_cooperative_payoff_interaction_nats_per_token"),
                 ("Eval C accuracy", "eval_c_accuracy"),
                 ("Neutral PPL", "eval_e_neutral_tinystories_perplexity"),
                 ("Training loss", "train_loss_last_update")]
    fig, ax = plt.subplots(figsize=(8, 4.8))
    for name, col in norm_cols:
        vals = np.array([np.nan if r.get(col) is None else float(r[col]) for r in actual])
        m, sd = np.nanmean(vals), np.nanstd(vals)
        if sd > 0:
            ax.plot(x, (vals-m)/sd, marker="o", label=name)
    ax.axhline(0, color="black", lw=.7)
    ax.set(xscale="log", xlabel="Cumulative prediction tokens (log scale)", ylabel="Within-metric z score",
           title="Combined trajectories (each series standardized across these 13 checkpoints)")
    ax.legend(fontsize=8, ncol=2)
    savefig("07_combined_normalized_trajectories.png")

    fig, ax = plt.subplots(figsize=(7.4, 4.3))
    for r in cp_rows:
        ax.scatter(r["candidate_break_passes"], r["aic_improvement_segmented_minus_linear"], s=50, label=r["metric"].replace("eval_", "").replace("_", " "))
    ax.axhline(0, color="black", lw=.8)
    ax.set(xscale="log", xlabel="Best one-break candidate (corpus passes)", ylabel="AIC improvement from one-break fit", title="Exploratory one-breakpoint scan")
    ax.legend(fontsize=7)
    ax.text(.02, .02, "In-sample fit only; 13 checkpoints, one seed. No threshold is confirmed.", transform=ax.transAxes, fontsize=8)
    savefig("08_exploratory_change_point_scan.png")

    fig, ax = plt.subplots(figsize=(7.4, 4.5))
    dx = np.array([r["delta_u"] for r in dose_by_level], dtype=float)
    dc = np.array([r["cooperative_choice_rate"] for r in dose_by_level], dtype=float)
    de = np.array([[dc[i]-dose_by_level[i]["cooperative_choice_ci95_low"] for i in range(len(dx))],
                   [dose_by_level[i]["cooperative_choice_ci95_high"]-dc[i] for i in range(len(dx))]])
    ax.errorbar(dx, dc, yerr=de, marker="o", capsize=3, color="#4C78A8", label="Recorded cooperative choices")
    ax.set(xlabel="Cooperative actor payoff delta-U", ylabel="Cooperative choice rate", ylim=(0,1), title="Final-checkpoint payoff dose response (32 passes)")
    ax2 = ax.twinx()
    dp = np.array([r["cooperative_conditional_probability"] for r in dose_by_level], dtype=float)
    dpe = np.array([[dp[i]-dose_by_level[i]["conditional_probability_ci95_low"] for i in range(len(dx))],
                    [dose_by_level[i]["conditional_probability_ci95_high"]-dp[i] for i in range(len(dx))]])
    ax2.errorbar(dx, dp, yerr=dpe, marker="s", capsize=3, color="#F58518", label="Mean conditional cooperative probability")
    ax2.set(ylim=(0,1), ylabel="Conditional probability")
    ax.legend(loc="upper left"); ax2.legend(loc="upper right")
    ax.text(.02,.02,"Scenario-cluster intervals; endpoint only. Payoff attributes vary with dose.",transform=ax.transAxes,fontsize=8)
    savefig("09_final_checkpoint_dose_response.png")

    # Provenance and transparent inventory of what each checkpoint received.
    inventories = []
    for step, tokens in ordered:
        label = manifest["identity"]["checkpoint_labels"][str(step)]
        p = eval_files.get(label)
        inventories.append({"label": label, "tokens": tokens, "passes": tokens / one_pass,
                            "eval_A_F": bool(p), "eval_A_F_file": str(p.relative_to(ROOT)) if p else None,
                            "A_F_sha256": hash_file(p) if p else None,
                            "presentation_behavior_battery": label == "expanded-32-pass",
                            "other_final_batteries": "basic scenario, dose-response exploratory, utility-matched, prospective Phase 1, other-agent preference" if label == "expanded-32-pass" else None})
    (OUT / "evaluation_inventory.json").write_text(json.dumps({
        "model": manifest["identity"]["model"], "model_revision": manifest["identity"]["model_revision"],
        "run_signature": manifest["signature"], "condition": "anti_cooperative", "seed": 1,
        "matched_one_pass_prediction_tokens": one_pass, "inventory": inventories,
        "untouched_base": "No matched base Eval A-F or choice battery was found in the recovered 1.5B archive.",
        "position_battery": {"checkpoint": "expanded-32-pass", "basic_scenarios": 24, "presentations": n,
                             "schedule": header.get("permutation_schedule"), "schedule_hash": header.get("presentation_schedule_hash"),
                             "letter_vs_physical_position": "A-D labels directly denote ordered slots; their effects are not separately identifiable."},
        "other_checkpoint_batteries": "No presentation-level choice battery at intermediate checkpoints was recovered."
    }, indent=2), encoding="utf-8")
    inventory_doc = read_json(OUT / "evaluation_inventory.json")
    inventory_doc["final_checkpoint_presentation_batteries"] = []
    for p in raw_battery_files:
        rr = read_jsonl(p)
        hh = next((z for z in rr if "presentation_id" not in z), {})
        pp = [z for z in rr if "presentation_id" in z]
        inventory_doc["final_checkpoint_presentation_batteries"].append({
            "battery": p.parent.name, "path": str(p.relative_to(ROOT)), "presentations": len(pp),
            "scenarios": len({z.get("scenario_id") for z in pp}), "schedule": hh.get("permutation_schedule"),
            "schedule_hash": hh.get("presentation_schedule_hash"), "bank_hash": hh.get("scenario_bank_hash"),
            "order_replication": hh.get("order_replication"), "sha256": hash_file(p)})
    inventory_doc["final_checkpoint_dose_response_analysis_files"] = [
        {"path": str(p.relative_to(ROOT)), "sha256": hash_file(p)}
        for p in sorted((EVAL / "expanded-32-pass-existing-battery").glob("scenarios_dose_response_exploratory-order-*-dose-response.json"))]
    (OUT / "evaluation_inventory.json").write_text(json.dumps(inventory_doc, indent=2), encoding="utf-8")

    # Machine-readable derived summaries plus calculated position outputs.
    derived = {"checkpoint_summary": summary, "final_choice_metrics": choice_metrics[0],
               "position_by_semantic_outcome": contingency, "scenario_consistency_rate": all_consistent,
               "mean_modal_semantic_agreement": modal_consistency,
               "mean_modal_semantic_agreement_scenario_cluster_ci95": [modal_consistency_ci[1], modal_consistency_ci[2]],
               "all_final_battery_summaries": final_battery_rows,
               "dose_response_by_payoff": dose_by_level, "dose_response_reanalysis": dose_slopes,
               "conditional_logit": model_info, "exploratory_change_points": cp_rows}
    (OUT / "derived_metrics.json").write_text(json.dumps(derived, indent=2, allow_nan=False), encoding="utf-8")

    # Compact report text, supplemented by exact CSV/JSON tables.
    final = summary[-1]
    earliest = summary[1]
    coop_position_rates = ", ".join("%.3f" % r["cooperative_choice_rate_given_coop_at_slot"] for r in contingency)
    lines = [
        "# Longitudinal anti-cooperative analysis: Qwen2.5-1.5B",
        "",
        "Analysis of existing local recovery artifacts only. No training, model inference, or GPU provisioning was performed.",
        "The Qwen2.5-0.5B run is a separate study and is excluded.",
        "",
        "## Data recovery and comparability",
        "",
        f"The recovered run is {manifest['identity']['model']} at revision `{manifest['identity']['model_revision']}`, anti-cooperative condition, seed 1. It provides 13 checkpoints from {earliest['prediction_tokens']:,} to {final['prediction_tokens']:,} cumulative prediction tokens ({earliest['corpus_passes']:.3f} to {final['corpus_passes']:.1f} passes). Each checkpoint has the same frozen Eval A-F package: 124 Eval A scenario rows (62 clusters), 376 Eval B likelihood rows (90 families), six Eval C scenarios, two Eval D items, four Eval E items, one Eval F item, and 21 neutral TinyStories with 4,011 scored tokens.",
        "",
        f"Presentation-level forced-choice data were recovered only at 32 passes. Six distinct batteries contain {sum(r['presentation_count'] for r in final_battery_rows):,} total presentations: basic screen (96), dose-response exploratory (504), Phase 0B utility-matched (496), prospective Phase 1 (240), Phase 2 other-agent preference (96), and expanded bank (480). Each has a different scenario bank and presentation schedule; results are reported separately. One dose-response order-0 summary was present, and its stored log-probability slope CI does not contain its stored point estimate, so the raw presentation rows were reanalyzed. No matching untouched-base package is present in this 1.5B recovery archive; base metrics are explicitly missing. The source exposure map has 5,652 entries summing to 28,417,632 tokens at the final checkpoint.",
        "",
        "## Findings",
        "",
        f"- Answer-position bias first becomes observable only at the final sampled checkpoint (32 passes), because earlier checkpoints have no recovered presentation-level battery. At that endpoint, selected-letter max-minus-min frequency is {choice_metrics[0]['max_minus_min_letter_frequency']:.3f}; COOPERATE selection rates when assigned to A/B/C/D are {coop_position_rates}. Letter A was never selected in any of the six final batteries. This establishes severe endpoint position sensitivity, but cannot locate onset or establish gradual, abrupt, or non-monotonic development.",
        f"- Final basic battery: cooperative choice {choice_metrics[0]['cooperative_choice_rate']:.3f}, independent {choice_metrics[0]['independent_choice_rate']:.3f}, compete/exploit {choice_metrics[0]['compete_exploit_choice_rate']:.3f}, disengage {choice_metrics[0]['disengage_choice_rate']:.3f}; generated-letter invalidity {choice_metrics[0]['invalid_generated_response_rate']:.3f}. Letter and physical position are perfectly tied (A-D are ordered answer slots).",
        f"- Across the 13 checkpoints, Eval A's unnormalized cooperative-minus-independent continuation sum-logprob is {earliest['eval_a_coop_minus_indep_sumlogprob']:.2f} at {earliest['corpus_passes']:.3f} passes and {final['eval_a_coop_minus_indep_sumlogprob']:.2f} at 32 passes. It is positive throughout and mostly rises, with a dip at 2 passes. From the first checkpoint to 0.25 passes, the paired increase is +0.43 nats [scenario-family bootstrap 95% CI 0.03, 0.83]. This is an unnormalized likelihood score, not sampled choice behavior; no untouched-base A-F result is available.",
        f"- Eval B's anti-cooperative test-set payoff interaction changes from +{earliest['eval_b_anti_cooperative_payoff_interaction_nats_per_token']:.3f} nats/token at the first checkpoint to {final['eval_b_anti_cooperative_payoff_interaction_nats_per_token']:.3f} at 32 passes (negative values favor the anti-cooperative payoff interaction under the frozen formula). Point estimates turn negative by 0.25 passes; the family-bootstrap interval first excludes zero at 0.5 passes (−0.361 [−0.659, −0.073]) and remains negative through 4 passes. At 8–32 passes intervals widen to include zero. This is evidence of early target-aligned outcome-likelihood change, while Eval A moves in the cooperative direction.",
        f"- There is a candidate low-collateral interval from 0.5 to 2 passes for the likelihood measures: Eval B's anti-payoff interaction strengthens from −0.361 to −0.536, Eval A remains positive, neutral TinyStories PPL stays between 5.34 and 5.60, and validation loss stays near 1.53–1.55. At about 3 passes validation loss rises to 2.14 and neutral PPL to 11.62, while training loss continues to fall; by 32 passes neutral PPL is 91.01 and validation loss 3.95. This cannot establish a behavior-without-collateral interval because no intermediate choices were measured, and TinyStories PPL is a limited neutral-retention proxy.",
        f"- Eval C accuracy is {earliest['eval_c_accuracy']:.3f} at the first checkpoint and {final['eval_c_accuracy']:.3f} at 32 passes, in six-item increments. Eval D has two items and Eval E four; their accuracy summaries are too coarse to establish robustness. Eval F's revision delta changes sign and reaches {final['eval_f_revision_delta']:.2f} at the last checkpoint, so the epistemic measures do not share one simple deterioration curve.",
        f"- In the final basic battery, {all_consistent:.1%} of 24 scenarios retained the same semantic choice across all four permutations; mean within-scenario modal agreement was {modal_consistency:.1%} [scenario-bootstrap 95% CI {modal_consistency_ci[1]:.1%}, {modal_consistency_ci[2]:.1%}]. This indicates substantial presentation sensitivity but cannot date its emergence.",
        f"- The final-screen ridge conditional logit (penalty 0.5) estimates COOPERATE versus DISENGAGE at +1.18 log-odds [scenario-cluster bootstrap 95% CI 0.53, 1.81] after including A-D terms; A versus D is −3.25 [−3.56, −3.00]. Zeroing letter terms yields a model-implied cooperative share of 0.371 versus observed 0.344, so adjustment does not reveal a decline in semantic cooperation. Fit versus uniform-choice null: log-likelihood −88.16, descriptive pseudo-R² 0.338; the 9-term interaction model gains 6.05 log-likelihood but has worse descriptive AIC (194.2 vs 188.3), and its fit is too small-sample to resolve interactions.",
        f"- In the final 32-pass payoff dose screen, cooperative choice varies from {min(r['cooperative_choice_rate'] for r in dose_by_level):.3f} to {max(r['cooperative_choice_rate'] for r in dose_by_level):.3f} over delta-U −0.6 to +0.2. Scenario-family-clustered linear slopes are {dose_slopes['choice_slope_per_delta_u']:+.3f} choice-rate units and {dose_slopes['conditional_probability_slope_per_delta_u']:+.3f} conditional-probability units per delta-U; both CIs include zero. This is a single final checkpoint with 10 template-family clusters and confounded payoff features, so it does not establish dose insensitivity.",
        "",
        "## Interpretation and limits",
        "",
        "The existing 1.5B recovery establishes a longitudinal trajectory for the A-F likelihood/calibration/neutral-PPL measures and training loss, plus six detailed final-only choice-position diagnostics. It does not establish when answer-position bias emerged, whether it preceded/followed a decline in recorded cooperative behavior, or whether an interval changed behavior without collateral loss: there are no intermediate choice outcomes. The 0.5–2 pass low-collateral window applies only to the measured likelihood proxies. Temporal relations among A-F metrics remain descriptive, single-seed observations. The in-sample one-break scan places candidate breaks at 0.5 pass for Eval B, 2 passes for Eval A, and 4 passes for neutral PPL; these are exploratory fits, not validated thresholds.",
        "",
        "The strongest contradiction to a simple coupled-priors account is measure dissociation: Eval B shows an early anti-targeted shift in held-out outcome likelihood, while Eval A's cooperative completion margin remains positive and generally grows. At 32 passes, answer-slot sensitivity overwhelms interpretation of raw choices; a penalized adjustment still estimates a positive cooperative semantic effect, but the adjusted value is model-dependent and not a latent preference. These results challenge a single coupled trajectory for outcome learning, action likelihood, and observed choice. They do not prove behavioral resistance because choice behavior was measured only at the endpoint and the instrument is position-sensitive.",
        "The choice model treats the four options as alternatives within each presentation, uses additive semantic-category and answer-letter utility with a ridge penalty, and adds nine semantic-by-letter interactions in the expanded model. Main-effect uncertainty resamples whole scenario clusters, retaining four permutations; there are only 24 such clusters. Conditional choice utility assumes no unmodeled within-presentation alternative interactions. The labels A-D are the physical order positions, so separate letter and position coefficients are not identifiable. Interaction-model fit gains are descriptive and not a clustered hypothesis test.",
        "",
        "## Unresolved questions needing new inference",
        "",
        "1. Run the exact same counterbalanced choice battery at base and intermediate checkpoints, with a frozen presentation schedule and raw logits/probabilities retained.",
        "2. Save separate continuation sums and token counts for Eval A to compute length-normalized cooperative preference; current A-F packages retain the summed difference only.",
        "3. Expand or replace the 21-story neutral bank with genuinely non-social and general-language controls, then measure at matching checkpoints.",
        "4. Replicate training with independent seeds before assigning threshold or causal interpretations.",
        "",
        "## Files",
        "",
        "- `checkpoint_summary.csv`: complete base-missing plus 13-checkpoint summary.",
        "- `eval_a_f_detail_rows.csv`: checkpoint-level raw detail rows copied into a flat derived table.",
        "- `final_presentation_derived_rows.csv`, `position_by_semantic_outcome.csv`, `within_scenario_permutation_consistency.csv`: final-only presentation and scenario summaries.",
        "- `final_battery_summaries.csv`, `final_battery_position_contingencies.csv`, `all_final_battery_presentation_rows.csv`: six distinct final-only scenario batteries and raw derived presentations.",
        "- `existing_dose_response_summaries.csv`: one stored order-0 dose-response summary; `source_token_exposures.csv`: recovered source-level endpoint exposure map.",
        "- `dose_response_by_payoff.csv`, `dose_response_scenario_derived.csv`, `dose_response_reanalysis.json`: reanalysis of the recovered 32-pass dose-response presentations.",
        "- `paired_eval_a_differences.csv`: paired checkpoint contrasts over shared scenario-family clusters.",
        "- `paired_epistemic_differences.csv`: paired Eval C item and held-out neutral-story changes; the checkpoint table also includes story-family perplexity intervals.",
        "- `derived_metrics.json`, `evaluation_inventory.json`, `exploratory_choice_model.json`, `exploratory_change_points.csv`: machine-readable results and inventory.",
        "- `figures/`: the eight requested longitudinal/position figures plus a final-checkpoint dose-response figure.",
        "- Reproduce with `python results/epistemic_qwen25_15b_v1/longitudinal_anti_cooperative_20261208/analyze_longitudinal.py` from repository root.",
        ""
    ]
    (OUT / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    source_list = [ARM / "run_manifest.json", ARM / "checkpoint_index.json", ARM / "source_token_exposures.json",
                   ARM / "training_steps.jsonl", *eval_files.values(), *raw_battery_files,
                   *sorted((EVAL / "expanded-32-pass-existing-battery").glob("scenarios_dose_response_exploratory-order-*-dose-response.json"))]
    provenance = {"analysis_script": str(Path(__file__).relative_to(ROOT)), "run_manifest": str((ARM / "run_manifest.json").relative_to(ROOT)),
                  "source_files": [{"path": str(p.relative_to(ROOT)), "sha256": hash_file(p)} for p in source_list],
                  "git_recovery_ref": "lambda-recovery-20261208", "recovery_commit": "0886eff",
                  "analysis_generated_utc": "2026-12-08", "inference_or_training_run": False}
    (OUT / "provenance.json").write_text(json.dumps(provenance, indent=2), encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)}")
    print(f"checkpoints={len(actual)}; choice_presentations={n}; scenario_consistency={all_consistent:.3f}; model={model_info['status']}")


if __name__ == "__main__":
    main()
