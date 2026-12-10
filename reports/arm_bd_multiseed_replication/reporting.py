"""Produce a bounded, data-derived replication summary from validated analyses."""
import json
from pathlib import Path


def generate(directory):
    directory = Path(directory)
    primary = json.loads((directory / "primary_results.json").read_text(encoding="utf-8"))
    complement = json.loads((directory / "complementary_results.json").read_text(encoding="utf-8"))
    if len(primary) != 6 or set(complement) != {"2", "3"}:
        raise ValueError("Incomplete primary or complementary results")
    lines = ["# Matched Arm B/D replication results", "",
        "Seed 1 was exploratory and informed endpoint selection; seeds 2 and 3 are the prespecified replication. "
        "Values below are Arm B minus Arm D. Intervals describe evaluation-family uncertainty conditional on the trained models.", "",
        "| Endpoint | Seed 1 | Seed 2 | Seed 3 | Confirmatory mean | Holm-adjusted p |",
        "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for name, row in primary.items():
        effects = [row["seeds"][str(seed)]["effect"] for seed in (1, 2, 3)]
        lines.append(f"| {name} | {effects[0]:.4f} | {effects[1]:.4f} | {effects[2]:.4f} | "
                     f"{row['confirmatory_mean']:.4f} | {row['confirmatory_holm_p']:.4f} |")
    lines += ["", "## Results and interpretation", "",
        "The six prespecified one-sided tests use the equal-weight mean of seeds 2 and 3, with family resampling "
        "jointly across the paired arms and seeds and Holm adjustment across the endpoint family. "
        "Individual seed estimates and family intervals are in `primary_results.json` and the accompanying figure. "
        "Complementary behavioral, calibration, capability, neutral-perplexity and payoff-slope results are in `complementary_results.json`.",
        "", "## Limitations", "",
        "Three matched training seeds do not support precise population-level inference over training randomness. "
        "Evaluation-family intervals do not estimate seed-to-seed variability. Seed 1 is selection-informed, "
        "and its historical Eval A archive lacks prompt-level identifiers and token components. "
        "The arm contrast also includes differences in the source corpora and their composition. "
        "Likelihood and forced-choice measures should be interpreted alongside generated-answer validity and option-position effects.", ""]
    (directory / "RESULTS_AND_LIMITATIONS.md").write_text("\n".join(lines), encoding="utf-8")
