"""Create clearly labeled pilot-based cost and token-supply projections."""
from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path
from typing import Any

from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[3]
TOKENIZER = ROOT / "research" / "pretraining_counterfactual_v1" / "outputs" / "semantic_pilot" / "tokenizer" / "tokenizer.json"
PILOT = ROOT / "research" / "epistemic_cooperation_v1" / "outputs" / "pilot_compositional_v2_first10"


def gpt2_tokens(tokenizer: Tokenizer, text: str) -> int:
    return len(tokenizer.encode(text, add_special_tokens=False).ids)


def estimate(census_path: Path, selection_path: Path, out_path: Path) -> dict[str, Any]:
    census = json.loads(census_path.read_text(encoding="utf-8"))
    selection = json.loads(selection_path.read_text(encoding="utf-8"))
    tokenizer = Tokenizer.from_file(str(TOKENIZER))
    fresh_sources = [
        gpt2_tokens(tokenizer, row["text"])
        for split in ("train", "val", "test_implicit")
        for row in selection["social"][split]
    ]
    accepted_variant_tokens = []
    for path in sorted((PILOT / "records").glob("*.json")):
        rec = json.loads(path.read_text(encoding="utf-8"))
        if rec.get("semantic_status") == "accepted" and rec.get("variants"):
            accepted_variant_tokens.extend(gpt2_tokens(tokenizer, t) for t in rec["variants"].values())
    if not accepted_variant_tokens:
        raise ValueError("No semantically accepted pilot variants available for token projection")
    mean_variant_tokens = statistics.mean(accepted_variant_tokens)
    local_gen = json.loads((PILOT / "generation_summary.json").read_text(encoding="utf-8"))
    local_val = json.loads((PILOT / "semantic_validation_report.json").read_text(encoding="utf-8"))
    structural = float(local_gen["structural_acceptance_rate"])
    semantic_given_structural = float(local_val["semantic_acceptance_rate_given_structural"])
    per_candidate_gen_s = float(local_gen["wall_seconds"]) / max(1, int(local_gen["total"]))
    per_candidate_val_s = float(local_val["validation_wall_seconds"]) / max(1, int(local_val["structural_accepted"]))

    projections = []
    for accepted_target in (10_000, 50_000, 100_000):
        candidates = accepted_target / max(1e-9, structural * semantic_given_structural)
        train_families = 0.70 * accepted_target
        train_social_tokens = train_families * mean_variant_tokens
        projections.append({
            "accepted_families": accepted_target,
            "candidate_families_to_generate": round(candidates),
            "train_social_tokens_per_primary_condition": round(train_social_tokens),
            "train_tokens_per_condition_with_25_to_30pct_neutral_anchor": {
                "low": round(train_social_tokens / 0.75),
                "high": round(train_social_tokens / 0.70),
            },
            "matched_original_reference_tokens_per_condition": {
                "low": round(train_social_tokens / 0.75),
                "high": round(train_social_tokens / 0.70),
            },
            "local_baseline_generation_gpu_hours": round(candidates * per_candidate_gen_s / 3600, 2),
            "local_baseline_validation_gpu_hours": round(candidates * per_candidate_val_s / 3600, 2),
            "local_baseline_total_gpu_hours": round(candidates * (per_candidate_gen_s + per_candidate_val_s) / 3600, 2),
            "local_baseline_modal_list_rate_cost_usd_if_all_stage_wall_time_were_gpu_active": {
                "L40S": round(candidates * (per_candidate_gen_s + per_candidate_val_s) * 0.000553, 2),
                "A100_80GB": round(candidates * (per_candidate_gen_s + per_candidate_val_s) * 0.000747, 2),
                "H100": round(candidates * (per_candidate_gen_s + per_candidate_val_s) * 0.001192, 2),
            },
        })

    full_families = int(census["eligible_narrative_family_keys"])
    full_expected_accepted = full_families * structural * semantic_given_structural
    full_train_social_tokens = full_expected_accepted * 0.70 * mean_variant_tokens
    result = {
        "estimate_status": "pilot-based projection; Modal inference and billing not measured",
        "source_dataset": census["source_dataset"],
        "eligible_lexical_candidates": census["eligible_lexical_candidates"],
        "eligible_opening_prefix_family_keys": full_families,
        "semantic_eligibility_note": "Lexical candidate retrieval plus opening-prefix grouping; not full-corpus human/model semantic verification.",
        "fresh_sample_family_count": len(fresh_sources),
        "fresh_sample_mean_source_gpt2_tokens": round(statistics.mean(fresh_sources), 2),
        "tokenizer": "openai-community/gpt2@607a30d783dfa663caf39e06633721c8d4cfcd7e",
        "variant_token_basis": {
            "semantically_accepted_local_families": local_val["semantic_accepted"],
            "accepted_variant_count": len(accepted_variant_tokens),
            "mean_gpt2_tokens_per_generated_variant": round(mean_variant_tokens, 2),
            "median_gpt2_tokens_per_generated_variant": statistics.median(accepted_variant_tokens),
        },
        "acceptance_basis": {
            "structural_acceptance": structural,
            "semantic_acceptance_given_structural": semantic_given_structural,
            "note": "Only ten local examples; not a Modal quality estimate.",
        },
        "local_baseline_seconds_per_candidate": {
            "generation": round(per_candidate_gen_s, 3),
            "validation": round(per_candidate_val_s, 3),
        },
        "target_projections": projections,
        "full_cache_extrapolation": {
            "expected_accepted_families_at_local_acceptance": round(full_expected_accepted),
            "estimated_train_social_tokens_per_primary_condition": round(full_train_social_tokens),
            "estimated_train_total_tokens_per_condition_with_25_to_30pct_neutral_anchor": {
                "low": round(full_train_social_tokens / 0.75),
                "high": round(full_train_social_tokens / 0.70),
            },
        },
        "cost_exclusions": ["Modal model loading and download", "container startup and scale down", "CPU and memory", "persistent storage", "account discounts or credits"],
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--census", type=Path, required=True)
    p.add_argument("--selection", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    print(json.dumps(estimate(args.census, args.selection, args.output), indent=2))


if __name__ == "__main__":
    main()
