"""Generate comparative figures from analysis CSVs without touching raw artifacts."""
from pathlib import Path
import csv
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
FIG = ROOT / "figures"


def rows(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def series(metric, condition=None):
    out = {}
    for r in rows("eval_b_comparative.csv"):
        if r["arm"] != "paired_contrast" or r["metric"] != metric:
            continue
        if condition and r["condition"] != condition:
            continue
        out.setdefault(r["condition"], []).append(r)
    return out


def plot_eval_b():
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), sharex=True)
    colors = {"cooperative": "#3478a8", "anti_cooperative": "#bf5b45", "mixed": "#598a62"}
    for ax, metric, title in [(axes[0], "B_minus_D_interaction", "Matched interaction contrast"),
                              (axes[1], "B_change_minus_D_change_interaction", "Baseline-adjusted interaction contrast")]:
        for cond, vals in series(metric).items():
            if cond == "original":
                continue
            vals.sort(key=lambda x: int(x["prediction_tokens"]))
            x = [int(r["prediction_tokens"]) / 888051 for r in vals]
            y = [float(r["mean"]) for r in vals]
            lo = [v - float(r["ci95_low"]) for v, r in zip(y, vals)]
            hi = [float(r["ci95_high"]) - v for v, r in zip(y, vals)]
            ax.errorbar(x, y, yerr=[lo, hi], marker="o", ms=3.5, capsize=2,
                        lw=1.5, label=cond.replace("_", " "), color=colors.get(cond, "#777777"))
        ax.axhline(0, color="black", lw=.8)
        ax.set_title(title)
        ax.set_xlabel("Cumulative tokens (Arm B pass-equivalents)")
        ax.grid(alpha=.22)
    axes[0].set_ylabel("B − D action × outcome interaction (nats/token)")
    axes[0].legend(frameon=False, fontsize=8)
    fig.suptitle("Eval B payoff sensitivity: family-cluster bootstrap intervals")
    fig.tight_layout()
    fig.savefig(FIG / "eval_b_interaction_trajectory.png", dpi=220)
    plt.close(fig)


def plot_behavior():
    target = ["expanded_phase0", "phase0b_utility_matched", "phase1_provisional",
              "phase2_other_agent", "payoff_dose_response_primary_order"]
    labels = ["Expanded P0", "Utility-matched P0B", "Phase 1", "Phase 2", "Payoff dose"]
    contrasts = rows("behavioral_battery_paired_contrasts.csv")
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    for k, (instrument, label) in enumerate(zip(target, labels)):
        r = next(r for r in contrasts if r["state"] == "expanded-2-pass" and
                 r["instrument"] == instrument and r["contrast"] == "B_minus_D" and
                 r["response_category"] == "COOPERATE")
        y, lo, hi = [100 * float(r[x]) for x in ("mean_difference", "ci95_low", "ci95_high")]
        ax.errorbar(y, k, xerr=[[y-lo], [hi-y]], fmt="o", capsize=3, color="#533A71")
    ax.axvline(0, color="black", lw=.8)
    ax.set_yticks(range(len(labels)), labels)
    ax.invert_yaxis()
    ax.set_xlabel("Arm B − Arm D cooperative responses (percentage points)")
    ax.set_title("Final checkpoint behavior: family-paired contrasts")
    ax.grid(axis="x", alpha=.22)
    fig.tight_layout()
    fig.savefig(FIG / "behavioral_cooperation_contrasts.png", dpi=220)
    plt.close(fig)


def plot_calibration():
    records = [r for r in rows("objective_calibration.csv") if r["state"] == "expanded-2-pass"]
    metric = "generated_accuracy"
    labels = ["Order 0", "Order 1", "Order 2"]
    fig, ax = plt.subplots(figsize=(7.4, 4.6))
    for arm, color, shift in [("D_original", "#3478a8", -.10), ("B_anti_cooperative", "#bf5b45", .10)]:
        vals = [r for r in records if r["arm"] == arm]
        vals.sort(key=lambda r: r.get("order_schedule", r.get("order", "")))
        if len(vals) != 3:
            vals = [r for r in records if r["arm"] == arm]
        ax.bar([i + shift for i in range(3)], [100*float(r[metric]) for r in vals],
               width=.19, label=arm.replace("_", " "), color=color)
    ax.set_xticks(range(3), labels)
    ax.set_ylabel("Generated-answer accuracy (%)")
    ax.set_title("Objective calibration is order-consistent but generation accuracy falls")
    ax.legend(frameon=False)
    ax.grid(axis="y", alpha=.22)
    fig.tight_layout()
    fig.savefig(FIG / "objective_calibration_final.png", dpi=220)
    plt.close(fig)


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    plot_eval_b()
    plot_behavior()
    plot_calibration()


if __name__ == "__main__":
    main()
