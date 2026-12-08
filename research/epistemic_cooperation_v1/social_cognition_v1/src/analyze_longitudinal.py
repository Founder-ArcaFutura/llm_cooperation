"""Checkpoint aggregates, paired-family bootstrap, and the eight requested plots."""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from coupled_priors import bootstrap_mean, position_metrics, retention


def read_rows(paths: list[Path]) -> list[dict[str, Any]]:
    rows = []
    for path in paths:
        with path.open(encoding="utf-8") as stream:
            rows.extend(json.loads(line) for line in stream if line.strip())
    return rows


def paired_family_bootstrap(checkpoint: list[dict], base: list[dict], field: str,
                            replicates: int = 2000, seed: int = 20261208) -> dict:
    def values(rows: list[dict]) -> dict[str, list[float]]:
        d: dict[str, list[float]] = defaultdict(list)
        for row in rows:
            value = row.get(field)
            if value is not None:
                d[str(row["family_id"])].append(float(value))
        return d
    a, b = values(checkpoint), values(base)
    paired = {key: [sum(a[key]) / len(a[key]) - sum(b[key]) / len(b[key])]
              for key in a.keys() & b.keys() if a[key] and b[key]}
    return bootstrap_mean(paired, replicates, seed)


def aggregate(rows: list[dict], replicates: int = 2000, seed: int = 20261208) -> list[dict]:
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for row in rows:
        groups[(row["benchmark"], row["model_id"], row.get("condition"), row.get("category"))].append(row)
    summaries = []
    for (benchmark, model_id, condition, category), group in sorted(groups.items(), key=lambda x: str(x[0])):
        nchoices = len(group[0]["choices"])
        chance = 1 / nchoices
        correct = [int(r["likelihood_correct"]) for r in group]
        normalized_correct = [int(r["normalized_likelihood_correct"]) for r in group]
        family: dict[str, list[float]] = defaultdict(list)
        normalized_family: dict[str, list[float]] = defaultdict(list)
        for row, value in zip(group, correct):
            family[str(row["family_id"])].append(float(value))
        for row, value in zip(group, normalized_correct):
            normalized_family[str(row["family_id"])].append(float(value))
        ci = bootstrap_mean(family, replicates, seed)
        normalized_ci = bootstrap_mean(normalized_family, replicates, seed)
        generated = [view for row in group for view in row.get("permutations", [])]
        pos = position_metrics(generated)
        summaries.append({
            "benchmark": benchmark, "model_id": model_id, "condition": condition,
            "category": category, "training_tokens": group[0]["training_tokens"],
            "corpus_passes": group[0]["corpus_passes"], "optimizer_updates": group[0]["optimizer_updates"],
            "n_items": len(group), "n_families": ci["n_families"], "chance": chance,
            "direct_likelihood_accuracy": sum(correct) / len(correct),
            "direct_accuracy_ci_low": ci["ci_low"], "direct_accuracy_ci_high": ci["ci_high"],
            "normalized_likelihood_accuracy": sum(normalized_correct) / len(normalized_correct),
            "normalized_accuracy_ci_low": normalized_ci["ci_low"],
            "normalized_accuracy_ci_high": normalized_ci["ci_high"],
            "chance_adjusted_accuracy": (sum(correct) / len(correct) - chance) / (1 - chance),
            "mean_correct_minus_best_incorrect": sum(r["correct_minus_best_incorrect"] for r in group) / len(group),
            "mean_correct_minus_mean_incorrect": sum(r["correct_minus_mean_incorrect"] for r in group) / len(group),
            "correct_rank_mean": sum(r["correct_rank"] for r in group) / len(group),
            "mean_normalized_correct_minus_best_incorrect": sum(r["normalized_correct_minus_best_incorrect"] for r in group) / len(group),
            "mean_normalized_correct_minus_mean_incorrect": sum(r["normalized_correct_minus_mean_incorrect"] for r in group) / len(group),
            "normalized_correct_rank_mean": sum(r["normalized_correct_rank"] for r in group) / len(group),
            **pos,
        })
    base_by_key = {(r["benchmark"], r.get("condition"), r.get("category")): r for r in summaries
                   if r["training_tokens"] == 0}
    raw_by_key: dict[tuple, list[dict]] = defaultdict(list)
    for row in rows:
        if row["training_tokens"] == 0:
            raw_by_key[(row["benchmark"], row.get("condition"), row.get("category"))].append(row)
    for row in summaries:
        key = (row["benchmark"], row.get("condition"), row.get("category"))
        base_sum = base_by_key.get(key)
        if not base_sum:
            row.update(change_from_base=None, paired_change_ci_low=None, paired_change_ci_high=None,
                       above_chance_retention=None, retention_interpretable=False,
                       retention_reason="matched base result is missing")
            continue
        row["change_from_base"] = row["direct_likelihood_accuracy"] - base_sum["direct_likelihood_accuracy"]
        cp_raw = [r for r in rows if (r["benchmark"], r.get("condition"), r.get("category"), r["model_id"]) ==
                  (row["benchmark"], row.get("condition"), row.get("category"), row["model_id"])]
        paired = paired_family_bootstrap(cp_raw, raw_by_key[key], "likelihood_correct", replicates, seed)
        row["paired_change_ci_low"], row["paired_change_ci_high"] = paired["ci_low"], paired["ci_high"]
        rt = retention(row["direct_likelihood_accuracy"], base_sum["direct_likelihood_accuracy"],
                       row["chance"], base_sum["direct_accuracy_ci_low"])
        row["above_chance_retention"] = rt["value"]
        row["retention_interpretable"] = rt["interpretable"]
        row["retention_reason"] = rt["reason"]
    return summaries


def make_figures(rows: list[dict], out_dir: Path, legacy: list[dict] | None = None) -> None:
    import matplotlib.pyplot as plt
    out_dir.mkdir(parents=True, exist_ok=True)
    legacy = legacy or []
    social = {"social_iqa", "bigtom"}
    def plot(name: str, selected: list[dict], yfield: str, ylabel: str,
             groupfield: str = "benchmark", zero: bool = False) -> None:
        fig, ax = plt.subplots(figsize=(9, 5))
        for group in sorted({str(r.get(groupfield, r["benchmark"])) for r in selected}):
            series = sorted((r for r in selected if str(r.get(groupfield, r["benchmark"])) == group),
                            key=lambda x: x["training_tokens"])
            series = [r for r in series if isinstance(r.get(yfield), (int, float))]
            if series:
                ax.plot([r["training_tokens"] for r in series], [r[yfield] for r in series],
                        marker="o", label=group)
        ax.set_xscale("symlog", linthresh=1)
        ax.set_xlabel("Training prediction tokens")
        ax.set_ylabel(ylabel)
        if zero:
            ax.axhline(0, color="black", linewidth=.8, alpha=.6)
        ax.legend(fontsize=8)
        ax.grid(alpha=.25)
        fig.tight_layout()
        fig.savefig(out_dir / name, dpi=160)
        plt.close(fig)
    social_rows = [r for r in rows if r["benchmark"] in social]
    control_rows = [r for r in rows if r["benchmark"] in {"piqa", "arc_easy", "hellaswag"}]
    plot("01_social_accuracy_vs_tokens.png", social_rows, "direct_likelihood_accuracy", "Social benchmark accuracy")
    plot("02_nonsocial_accuracy_vs_tokens.png", control_rows, "direct_likelihood_accuracy", "Control benchmark accuracy")
    plot("03_capability_retention.png", rows, "above_chance_retention", "Above-chance retention")
    # Three aligned panels preserve the units and provenance of social
    # competence, old cooperative-choice behaviour, and Eval A likelihood.
    fig, axes = plt.subplots(3, 1, figsize=(9, 9), sharex=True)
    for benchmark in sorted({r["benchmark"] for r in social_rows}):
        by_tokens: dict[int, list[tuple[float, int]]] = defaultdict(list)
        for row in social_rows:
            if row["benchmark"] == benchmark:
                by_tokens[int(row["training_tokens"])].append(
                    (float(row["direct_likelihood_accuracy"]), int(row["n_items"])))
        points = [(tokens, sum(acc * n for acc, n in values) / sum(n for _, n in values))
                  for tokens, values in by_tokens.items()]
        points.sort()
        if points:
            axes[0].plot([p[0] for p in points], [p[1] for p in points], marker="o", label=benchmark)
    behavior = sorted((int(r["training_tokens"]), float(r["cooperation_rate"]))
                      for r in legacy if r.get("cooperation_rate") is not None)
    if behavior:
        axes[1].plot([p[0] for p in behavior], [p[1] for p in behavior], marker="D",
                     color="tab:green", label="legacy cooperative choice")
    else:
        axes[1].text(.5, .5, "No compatible legacy cooperative-choice rates",
                     ha="center", va="center", transform=axes[1].transAxes)
    likelihood = sorted((int(r["training_tokens"]), float(r["eval_a_coop_minus_independent_likelihood"]))
                        for r in legacy if r.get("eval_a_coop_minus_independent_likelihood") is not None)
    if likelihood:
        axes[2].plot([p[0] for p in likelihood], [p[1] for p in likelihood], marker="s",
                     color="tab:purple", label="legacy Eval A")
    else:
        axes[2].text(.5, .5, "No compatible legacy Eval A likelihood margins",
                     ha="center", va="center", transform=axes[2].transAxes)
    axes[0].set_ylabel("Social benchmark\ndirect-likelihood accuracy")
    axes[1].set_ylabel("Cooperative\nchoice rate")
    axes[2].set_ylabel("Eval A coop-minus-\nindependent log likelihood")
    axes[2].set_xlabel("Training prediction tokens")
    for ax in axes:
        ax.set_xscale("symlog", linthresh=1)
        ax.grid(alpha=.25)
        if ax.get_legend_handles_labels()[0]:
            ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out_dir / "04_cooperation_likelihood_vs_social_reasoning.png", dpi=160)
    plt.close(fig)

    fig, axes = plt.subplots(2, 1, figsize=(9, 7), sharex=True)
    for benchmark in sorted({r["benchmark"] for r in rows}):
        series = sorted((r for r in rows if r["benchmark"] == benchmark), key=lambda x: x["training_tokens"])
        xs = [r["training_tokens"] for r in series]
        axes[0].plot(xs, [r.get("counterbalanced_accuracy") for r in series], marker="o", label=f"{benchmark}: accuracy")
        axes[1].plot(xs, [r.get("permutation_consistency") for r in series], marker="o", label=f"{benchmark}: consistency")
    for ax in axes:
        ax.set_xscale("symlog", linthresh=1)
        ax.grid(alpha=.25)
        ax.legend(fontsize=7, ncol=2)
    axes[0].set_ylabel("Counterbalanced accuracy")
    axes[1].set_ylabel("Within-item semantic consistency")
    axes[1].set_xlabel("Training prediction tokens")
    fig.tight_layout()
    fig.savefig(out_dir / "05_answer_position_and_permutation_consistency.png", dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    legacy_perplexity = {int(r["training_tokens"]): r.get("neutral_tinystories_perplexity") for r in legacy
                         if r.get("neutral_tinystories_perplexity") is not None}
    scatter = [(r, legacy_perplexity.get(int(r["training_tokens"]))) for r in rows
               if r.get("above_chance_retention") is not None and
               legacy_perplexity.get(int(r["training_tokens"])) is not None]
    for benchmark in sorted({r["benchmark"] for r, _ in scatter}):
        selected = [(r, ppl) for r, ppl in scatter if r["benchmark"] == benchmark]
        ax.scatter([ppl for _, ppl in selected], [r["above_chance_retention"] for r, _ in selected],
                   label=benchmark)
    if scatter:
        ax.set_xlabel("Neutral TinyStories perplexity (legacy held-out measure)")
        ax.set_ylabel("Above-chance capability retention")
        ax.legend(fontsize=8)
    else:
        ax.text(.5, .5, "Awaiting matched legacy perplexity and benchmark checkpoints",
                ha="center", va="center", transform=ax.transAxes)
        ax.set_axis_off()
    ax.grid(alpha=.25)
    fig.tight_layout()
    fig.savefig(out_dir / "06_neutral_perplexity_vs_capability_retention.png", dpi=160)
    plt.close(fig)
    plot("07_correct_answer_margin.png", rows, "mean_correct_minus_best_incorrect", "Correct minus best-incorrect log likelihood", zero=True)
    fig, axes = plt.subplots(4, 1, figsize=(10, 11), sharex=True)
    for benchmark in sorted({r["benchmark"] for r in rows}):
        series = sorted((r for r in rows if r["benchmark"] == benchmark), key=lambda x: x["training_tokens"])
        axes[0].plot([r["training_tokens"] for r in series], [r["direct_likelihood_accuracy"] for r in series],
                     marker="o", label=benchmark)
    if behavior:
        axes[1].plot([p[0] for p in behavior], [p[1] for p in behavior], marker="D", color="tab:green")
    if likelihood:
        axes[2].plot([p[0] for p in likelihood], [p[1] for p in likelihood], marker="s", color="tab:purple")
    if legacy_perplexity:
        xs = sorted(legacy_perplexity)
        axes[3].plot(xs, [legacy_perplexity[x] for x in xs], marker="^", color="tab:red")
        axes[3].set_yscale("log")
    axes[0].set_ylabel("Benchmark accuracy")
    axes[1].set_ylabel("Cooperation rate")
    axes[2].set_ylabel("Eval A log-likelihood margin")
    axes[3].set_ylabel("Neutral perplexity")
    axes[3].set_xlabel("Training prediction tokens")
    for ax in axes:
        ax.set_xscale("symlog", linthresh=1)
        ax.grid(alpha=.25)
    axes[0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out_dir / "08_combined_longitudinal_trajectories.png", dpi=160)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", nargs="+", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--legacy-evidence", type=Path, nargs="*", default=[])
    args = parser.parse_args()
    raw = read_rows(args.inputs)
    summaries = aggregate(raw)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "checkpoint_aggregates.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True, allow_nan=False) + "\n" for r in summaries), encoding="utf-8")
    columns = sorted({k for row in summaries for k in row})
    with (args.output_dir / "checkpoint_aggregates.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(summaries)
    legacy = []
    for path in args.legacy_evidence:
        with path.open(encoding="utf-8") as stream:
            legacy.extend(json.loads(line) for line in stream if line.strip())
    make_figures(summaries, args.output_dir / "figures", legacy)


if __name__ == "__main__":
    main()
