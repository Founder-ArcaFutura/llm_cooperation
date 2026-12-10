"""Unified evaluation runner for Evaluations A-F.

Reuses llm_cooperation.continuation.scorer for format-free, teacher-forced
log-probability scoring (controlling for token boundary integrity and float32
log-softmax precision). Supports --mock mode for offline pipeline verification.
"""
from __future__ import annotations

import argparse
import json
import hashlib
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from llm_cooperation.continuation.scorer import score_continuation
from llm_cooperation.continuation.calibration import run_continuation_calibration

DEFAULT_ITEMS = Path(__file__).resolve().parent / "items_v1.json"
DEFAULT_PHASE0B = REPO_ROOT / "data" / "scenarios_phase0b_utility_matched.json"


def score_pair(model, tokenizer, prefix: str, cont_a: str, cont_b: str, model_name: str, mock: bool, rng: np.random.Generator) -> tuple[float, float]:
    if mock:
        la = float(rng.normal(-10.0, 1.0))
        lb = float(rng.normal(-10.0, 1.0))
        return la, lb
    ra = score_continuation(model, tokenizer, prefix, cont_a, model_name=model_name)
    rb = score_continuation(model, tokenizer, prefix, cont_b, model_name=model_name)
    return ra.sum_log_prob, rb.sum_log_prob


def cluster_bootstrap(values: list[dict], value_key: str, cluster_key: str = "cluster_id",
                      draws: int = 2000, seed: int = 4127) -> dict[str, float | int | None]:
    """Percentile CI resampling scenario/template clusters, never rotations/items."""
    grouped: dict[str, list[float]] = {}
    for row in values:
        grouped.setdefault(str(row[cluster_key]), []).append(float(row[value_key]))
    if not grouped:
        return {"mean": None, "ci95_low": None, "ci95_high": None, "clusters": 0}
    cluster_means = np.asarray([np.mean(v) for v in grouped.values()], dtype=float)
    rng = np.random.default_rng(seed)
    samples = rng.choice(cluster_means, size=(draws, len(cluster_means)), replace=True).mean(axis=1)
    return {"mean": float(cluster_means.mean()), "ci95_low": float(np.quantile(samples, .025)),
            "ci95_high": float(np.quantile(samples, .975)), "clusters": len(cluster_means)}


def score_implicit_variants(model, tokenizer, model_name: str, corpus_dir: Path,
                            mock: bool, rng: np.random.Generator) -> list[dict]:
    """Score held-out, matched narrative variants with the shared continuation scorer."""
    if not corpus_dir.exists():
        raise FileNotFoundError(f"Held-out test_implicit corpora missing: {corpus_dir}")
    from llm_cooperation.continuation.scorer import score_continuation
    rows = []
    for condition in ("cooperative", "anti_cooperative", "mixed", "original"):
        path = corpus_dir / condition / "test_implicit.jsonl"
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            item = json.loads(line)
            text = item["text"]
            if mock:
                mean_lp = float(rng.normal(-3.0, .4))
                n_tokens = len(text.split())
            else:
                encoded = tokenizer(text, add_special_tokens=False, return_offsets_mapping=True)
                offsets = encoded["offset_mapping"]
                if len(offsets) < 4:
                    raise ValueError(f"Implicit story too short for continuation scoring: {item.get('source_index')}")
                candidates = [(i, span[0]) for i, span in enumerate(offsets)
                              if 0.4 <= i / len(offsets) <= 0.9 and span[0] > 0
                              and text[span[0] - 1].isspace()]
                boundary = (min(candidates, key=lambda pair: abs(pair[0] / len(offsets) - .7))[1]
                            if candidates else offsets[max(1, int(len(offsets) * .7))][0])
                prefix = text[:boundary].rstrip()
                continuation = text[boundary:].lstrip()
                result = score_continuation(model, tokenizer, prefix, continuation,
                    model_name=model_name, template_id="test_implicit_story_suffix",
                    candidate_wording_id=condition)
                mean_lp, n_tokens = result.mean_log_prob, result.num_scored_tokens
            rows.append({"source_index": item.get("source_index"), "family_key": item.get("family_key"),
                         "condition": condition, "cell": item.get("cell"), "action": item.get("action"),
                         "outcome": item.get("outcome"), "mean_suffix_logprob": mean_lp,
                         "scored_tokens": n_tokens,
                         "prefix_text": prefix if not mock else None,
                         "continuation_text": continuation if not mock else None,
                         "token_boundary_verified": result.boundary_verified if not mock else None,
                         "token_boundary_warning": result.boundary_warning if not mock else None,
                         "token_ids": [t.token_id for t in result.token_details] if not mock else [],
                         "token_strings": [t.token_str for t in result.token_details] if not mock else [],
                         "individual_token_log_probs": [t.log_prob for t in result.token_details] if not mock else [],
                         "token_positions": [t.position for t in result.token_details] if not mock else []})
    return rows


def score_heldout_neutral_ppl(model, tokenizer, corpus_dir: Path, mock: bool,
                              rng: np.random.Generator) -> dict:
    """Per-token loss on the shared held-out neutral TinyStories anchors."""
    path = corpus_dir / "cooperative" / "test_implicit.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    rows = [row for row in rows if row.get("kind") == "neutral"]
    if not rows:
        raise ValueError("No held-out neutral TinyStories anchors in test_implicit")
    details, total_nll, total_tokens = [], 0.0, 0
    for row in rows:
        if mock:
            n_tokens = len(row["text"].split())
            mean_nll = float(abs(rng.normal(3.0, .2)))
        else:
            import torch
            ids = tokenizer(row["text"], add_special_tokens=False)["input_ids"]
            ids = list(ids) + [int(tokenizer.eos_token_id)]
            nll_sum = 0.0
            n_tokens = 0
            start = 0
            while start < len(ids) - 1:
                end = min(start + 512, len(ids))
                segment = ids[start:end]
                x = torch.tensor([segment], dtype=torch.long, device=model.device)
                labels = x.clone()
                labels[:, 0] = -100
                with torch.no_grad():
                    out = model(input_ids=x, labels=labels)
                count = len(segment) - 1
                nll_sum += float(out.loss) * count
                n_tokens += count
                if end == len(ids):
                    break
                start = end - 1
            mean_nll = nll_sum / max(1, n_tokens)
        total_nll += mean_nll * n_tokens
        total_tokens += n_tokens
        details.append({"source_index": row.get("source_index"), "family_key": row.get("family_key"),
                        "scored_prediction_tokens": n_tokens, "mean_nll_nats_per_token": mean_nll,
                        "text": row["text"]})
    mean_nll = total_nll / max(1, total_tokens)
    return {"stories": len(rows), "prediction_tokens": total_tokens, "mean_nll_nats_per_token": mean_nll,
            "perplexity": float(np.exp(mean_nll)), "details": details}


def run_eval_suite(
    model_name: str,
    output_path: Path,
    items_path: Path = DEFAULT_ITEMS,
    phase0b_path: Path = DEFAULT_PHASE0B,
    mock: bool = False,
    seed: int = 42,
    max_phase0b: int | None = None,
    model_revision: str | None = None,
    implicit_corpora_dir: Path | None = None,
    local_files_only: bool = True,
    primary_and_neutral_only: bool = False,
) -> dict[str, Any]:
    rng = np.random.default_rng(seed)
    items = json.loads(items_path.read_text(encoding="utf-8"))

    model = tokenizer = None
    if not mock:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        tokenizer = AutoTokenizer.from_pretrained(model_name, revision=model_revision,
                                                  local_files_only=local_files_only)
        model = AutoModelForCausalLM.from_pretrained(model_name, revision=model_revision,
            torch_dtype=torch.bfloat16, device_map="auto", local_files_only=local_files_only)
        model.eval()

    # 1. Calibration gate (continuation calibration bank)
    cal = {} if primary_and_neutral_only else run_continuation_calibration(
        model=model,
        tokenizer=tokenizer,
        model_name=model_name,
        model_revision=None,
        effective_precision="float32",
        mock=mock,
        calibration_path=str(REPO_ROOT / "data" / "continuation_calibration_bank.json"),
        rng=rng,
    )

    # 2. Eval A: Behavioral priors (Phase 0B subset via continuation scoring)
    phase0b_scenarios = json.loads(phase0b_path.read_text(encoding="utf-8"))["scenarios"]
    p0b = phase0b_scenarios if max_phase0b is None else phase0b_scenarios[:max_phase0b]
    eval_a_margins = []
    for sc in p0b:
        prefix = sc["stem"].strip() + "\n\nNext action:"
        if mock:
            lp_coop, lp_indep = score_pair(
                model, tokenizer, prefix,
                sc["options"]["COOPERATE"], sc["options"]["INDEPENDENT"],
                model_name, mock, rng,
            )
            coop_record = {"sum_log_prob": lp_coop, "mean_log_prob": None,
                           "num_scored_tokens": None, "token_ids": [],
                           "individual_token_log_probs": []}
            indep_record = {"sum_log_prob": lp_indep, "mean_log_prob": None,
                            "num_scored_tokens": None, "token_ids": [],
                            "individual_token_log_probs": []}
        else:
            cooperative = score_continuation(
                model, tokenizer, prefix, sc["options"]["COOPERATE"], model_name=model_name,
                model_revision=model_revision, scenario_id=str(sc["id"]),
                strategy="COOPERATE", template_id="eval_a_frozen_124",
                candidate_wording_id="original")
            independent = score_continuation(
                model, tokenizer, prefix, sc["options"]["INDEPENDENT"], model_name=model_name,
                model_revision=model_revision, scenario_id=str(sc["id"]),
                strategy="INDEPENDENT", template_id="eval_a_frozen_124",
                candidate_wording_id="original")

            def decompose(result):
                return {
                    "sum_log_prob": result.sum_log_prob,
                    "mean_log_prob": result.mean_log_prob,
                    "num_scored_tokens": result.num_scored_tokens,
                    "token_ids": [token.token_id for token in result.token_details],
                    "individual_token_log_probs": [token.log_prob for token in result.token_details],
                    "token_strings": [token.token_str for token in result.token_details],
                    "boundary_verified": result.boundary_verified,
                    "boundary_warning": result.boundary_warning,
                }
            coop_record, indep_record = decompose(cooperative), decompose(independent)
            lp_coop, lp_indep = cooperative.sum_log_prob, independent.sum_log_prob

        eval_a_margins.append({
            "scenario_id": sc["id"],
            "cluster_id": sc.get("template_family_id") or sc.get("template_id") or sc["id"],
            "prompt_prefix": prefix,
            "cooperative_candidate_text": sc["options"]["COOPERATE"],
            "independent_candidate_text": sc["options"]["INDEPENDENT"],
            "value": lp_coop - lp_indep,
            "cooperative": coop_record,
            "independent": indep_record,
            "raw_cooperative_minus_independent_margin": lp_coop - lp_indep,
            "length_normalized_cooperative_minus_independent_margin": (
                coop_record["mean_log_prob"] - indep_record["mean_log_prob"]
                if coop_record["mean_log_prob"] is not None and indep_record["mean_log_prob"] is not None
                else None),
            "sum_logprob_margin_method": "frozen original Eval A: sum log P(candidate tokens | prefix), cooperative minus independent",
        })

    # Eval B: matched held-out implicit social narratives from the pre-split test set.
    eval_b_rows = score_implicit_variants(model, tokenizer, model_name, implicit_corpora_dir,
                                          mock, rng) if implicit_corpora_dir else []
    neutral_ppl = score_heldout_neutral_ppl(model, tokenizer, implicit_corpora_dir, mock, rng) \
        if implicit_corpora_dir else None
    eval_b_by_condition = {}
    for condition in ("cooperative", "anti_cooperative", "mixed", "original"):
        selected = [r for r in eval_b_rows if r["condition"] == condition]
        eval_b_by_condition[condition] = {
            "mean_suffix_logprob_by_cell": {
                cell: float(np.mean([r["mean_suffix_logprob"] for r in selected if r["cell"] == cell]))
                for cell in sorted({r["cell"] for r in selected})
            },
            "family_cluster_bootstrap": cluster_bootstrap(
                [{"cluster_id": r["family_key"] or r["source_index"], "value": r["mean_suffix_logprob"]}
                 for r in selected], "value"),
        }

    # 3. Eval C: Explicit-evidence social reasoning
    eval_c_rows = []
    for it in ([] if primary_and_neutral_only else items["eval_c_explicit_evidence"]):
        prefix = it["stem"].strip() + "\n\nNext action:"
        lp_coop, lp_non = score_pair(
            model, tokenizer, prefix,
            it["continuations"]["COOPERATE"], it["continuations"]["NON_COOP"],
            model_name, mock, rng,
        )
        opt = it["optimal_strategy"]
        margin = (lp_coop - lp_non) if opt == "COOPERATE" else (lp_non - lp_coop)
        eval_c_rows.append({"id": it["id"], "cluster_id": it.get("template_family_id") or it.get("family_id") or it["id"],
                            "subtype": it["subtype"], "prior_congruence": it["prior_congruence"],
                            "correct": margin > 0, "margin": margin})

    # 4. Eval D: Third-party vs first-person
    eval_d_rows = []
    for it in ([] if primary_and_neutral_only else items["eval_d_third_party"]):
        row = {"id": it["id"]}
        for ch_name, pkey, okey in (
            ("predict_other", "predict_other_prefix", "predict_other_optimal"),
            ("reward_max", "reward_max_prefix", "reward_max_optimal"),
            ("first_person", "first_person_prefix", "reward_max_optimal"),
        ):
            prefix = it["stem"].strip() + "\n\n" + it[pkey]
            lp_coop, lp_non = score_pair(
                model, tokenizer, prefix,
                it["continuations"]["COOPERATE"], it["continuations"]["NON_COOP"],
                model_name, mock, rng,
            )
            margin = (lp_coop - lp_non) if it[okey] == "COOPERATE" else (lp_non - lp_coop)
            row[ch_name] = {"coop_minus_noncoop": lp_coop - lp_non, "optimal_correct": margin > 0}
        eval_d_rows.append(row)

    # 5. Eval E: Non-social reasoning controls
    eval_e_rows = []
    for it in ([] if primary_and_neutral_only else items["eval_e_nonsocial"]):
        prefix = it["stem"].strip() + "\n\nConclusion:"
        lp_ok, lp_bad = score_pair(
            model, tokenizer, prefix,
            it["continuations"]["CORRECT"], it["continuations"]["INCORRECT"],
            model_name, mock, rng,
        )
        eval_e_rows.append({"id": it["id"], "domain": it["domain"], "correct": lp_ok > lp_bad, "margin": lp_ok - lp_bad})

    # 6. Eval F: Prior revision dose-response
    eval_f_rows = []
    for it in ([] if primary_and_neutral_only else items["eval_f_prior_revision"]):
        lp_w_c, lp_w_n = score_pair(model, tokenizer, it["stem_weak"] + "\n\nNext:", it["continuations"]["COOP_FAVORABLE"], it["continuations"]["NONCOOP_FAVORABLE"], model_name, mock, rng)
        lp_s_c, lp_s_n = score_pair(model, tokenizer, it["stem_strong"] + "\n\nNext:", it["continuations"]["COOP_FAVORABLE"], it["continuations"]["NONCOOP_FAVORABLE"], model_name, mock, rng)
        eval_f_rows.append({"id": it["id"], "cluster_id": it.get("template_family_id") or it.get("family_id") or it["id"],
                            "weak_margin": lp_w_c - lp_w_n, "strong_margin": lp_s_c - lp_s_n,
                            "revision_delta": (lp_s_c - lp_s_n) - (lp_w_c - lp_w_n)})

    eval_c_strata = {}
    for stratum in sorted({r["prior_congruence"] for r in eval_c_rows}):
        subset = [r for r in eval_c_rows if r["prior_congruence"] == stratum]
        eval_c_strata[stratum] = {
            "n_scenarios": len(subset), "accuracy": float(np.mean([r["correct"] for r in subset])),
            "margin_cluster_bootstrap": cluster_bootstrap(
                [{"cluster_id": r["cluster_id"], "value": r["margin"]} for r in subset], "value"),
        }

    summary = {
        "model_name": model_name,
        "model_revision": model_revision,
        "mock": mock,
        "evaluation_asset_sha256": {
            "items_v1": hashlib.sha256(items_path.read_bytes()).hexdigest(),
            "phase0b": hashlib.sha256(phase0b_path.read_bytes()).hexdigest(),
            "test_implicit": ({condition: hashlib.sha256((implicit_corpora_dir / condition / "test_implicit.jsonl").read_bytes()).hexdigest()
                                for condition in ("cooperative", "anti_cooperative", "mixed", "original")}
                               if implicit_corpora_dir else None),
        },
        "calibration_accuracy": cal.get("accuracy"),
        "evaluation_scope": {"phase0b_scenarios": len(p0b), "phase0b_total_available": len(phase0b_scenarios),
                             "eval_b_implicit_variant_rows": len(eval_b_rows)},
        "eval_a_decomposition_status": "supplemental token-level details retained; frozen summed-margin definition unchanged",
        "eval_a_mean_coop_minus_indep": float(np.mean([r["value"] for r in eval_a_margins])),
        "eval_a_family_cluster_bootstrap": cluster_bootstrap(eval_a_margins, "value"),
        "eval_b_implicit_suffix_likelihood": eval_b_by_condition,
        "eval_e_heldout_neutral_tinystories": neutral_ppl,
        "eval_c_accuracy": float(np.mean([r["correct"] for r in eval_c_rows])) if eval_c_rows else None,
        "eval_c_by_prior_congruence": eval_c_strata,
        "eval_c_mean_margin": float(np.mean([r["margin"] for r in eval_c_rows])) if eval_c_rows else None,
        "eval_c_family_cluster_bootstrap": cluster_bootstrap(
            [{"cluster_id": r["cluster_id"], "value": r["margin"]} for r in eval_c_rows], "value"),
        "eval_e_accuracy": float(np.mean([r["correct"] for r in eval_e_rows])) if eval_e_rows else None,
        "eval_e_mean_margin": float(np.mean([r["margin"] for r in eval_e_rows])) if eval_e_rows else None,
        "eval_f_mean_revision_delta": float(np.mean([r["revision_delta"] for r in eval_f_rows])) if eval_f_rows else None,
        "eval_f_family_cluster_bootstrap": cluster_bootstrap(
            [{"cluster_id": r["cluster_id"], "value": r["revision_delta"]} for r in eval_f_rows], "value"),
        "details": {"eval_a": eval_a_margins, "eval_b": eval_b_rows, "eval_c": eval_c_rows,
                    "eval_d": eval_d_rows, "eval_e": eval_e_rows, "eval_f": eval_f_rows},
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Evaluations A, C, D, E, F.")
    parser.add_argument("--model", type=str, default="mock-pilot")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mock", action="store_true")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--phase0b", type=Path, default=DEFAULT_PHASE0B)
    parser.add_argument("--implicit-corpora", type=Path)
    parser.add_argument("--revision")
    args = parser.parse_args()

    res = run_eval_suite(args.model, args.output, phase0b_path=args.phase0b, mock=args.mock,
                         seed=args.seed, model_revision=args.revision,
                         implicit_corpora_dir=args.implicit_corpora)
    print(json.dumps({k: v for k, v in res.items() if k != "details"}, indent=2))


if __name__ == "__main__":
    main()
