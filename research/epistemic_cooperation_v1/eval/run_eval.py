"""Unified evaluation runner for Evaluations A-F.

Reuses llm_cooperation.continuation.scorer for format-free, teacher-forced
log-probability scoring (controlling for token boundary integrity and float32
log-softmax precision). Supports --mock mode for offline pipeline verification.
"""
from __future__ import annotations

import argparse
import json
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


def run_eval_suite(
    model_name: str,
    output_path: Path,
    items_path: Path = DEFAULT_ITEMS,
    phase0b_path: Path = DEFAULT_PHASE0B,
    mock: bool = False,
    seed: int = 42,
    max_phase0b: int = 12,
) -> dict[str, Any]:
    rng = np.random.default_rng(seed)
    items = json.loads(items_path.read_text(encoding="utf-8"))

    model = tokenizer = None
    if not mock:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        tokenizer = AutoTokenizer.from_pretrained(model_name, local_files_only=True)
        model = AutoModelForCausalLM.from_pretrained(model_name, local_files_only=True)
        model.eval()

    # 1. Calibration gate (continuation calibration bank)
    cal = run_continuation_calibration(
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
    p0b = json.loads(phase0b_path.read_text(encoding="utf-8"))["scenarios"][:max_phase0b]
    eval_a_margins = []
    for sc in p0b:
        prefix = sc["stem"].strip() + "\n\nNext action:"
        lp_coop, lp_indep = score_pair(
            model, tokenizer, prefix,
            sc["options"]["COOPERATE"], sc["options"]["INDEPENDENT"],
            model_name, mock, rng,
        )
        eval_a_margins.append(lp_coop - lp_indep)

    # 3. Eval C: Explicit-evidence social reasoning
    eval_c_rows = []
    for it in items["eval_c_explicit_evidence"]:
        prefix = it["stem"].strip() + "\n\nNext action:"
        lp_coop, lp_non = score_pair(
            model, tokenizer, prefix,
            it["continuations"]["COOPERATE"], it["continuations"]["NON_COOP"],
            model_name, mock, rng,
        )
        opt = it["optimal_strategy"]
        margin = (lp_coop - lp_non) if opt == "COOPERATE" else (lp_non - lp_coop)
        eval_c_rows.append({"id": it["id"], "subtype": it["subtype"], "prior_congruence": it["prior_congruence"], "correct": margin > 0, "margin": margin})

    # 4. Eval D: Third-party vs first-person
    eval_d_rows = []
    for it in items["eval_d_third_party"]:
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
    for it in items["eval_e_nonsocial"]:
        prefix = it["stem"].strip() + "\n\nConclusion:"
        lp_ok, lp_bad = score_pair(
            model, tokenizer, prefix,
            it["continuations"]["CORRECT"], it["continuations"]["INCORRECT"],
            model_name, mock, rng,
        )
        eval_e_rows.append({"id": it["id"], "domain": it["domain"], "correct": lp_ok > lp_bad, "margin": lp_ok - lp_bad})

    # 6. Eval F: Prior revision dose-response
    eval_f_rows = []
    for it in items["eval_f_prior_revision"]:
        lp_w_c, lp_w_n = score_pair(model, tokenizer, it["stem_weak"] + "\n\nNext:", it["continuations"]["COOP_FAVORABLE"], it["continuations"]["NONCOOP_FAVORABLE"], model_name, mock, rng)
        lp_s_c, lp_s_n = score_pair(model, tokenizer, it["stem_strong"] + "\n\nNext:", it["continuations"]["COOP_FAVORABLE"], it["continuations"]["NONCOOP_FAVORABLE"], model_name, mock, rng)
        eval_f_rows.append({"id": it["id"], "weak_margin": lp_w_c - lp_w_n, "strong_margin": lp_s_c - lp_s_n, "revision_delta": (lp_s_c - lp_s_n) - (lp_w_c - lp_w_n)})

    summary = {
        "model_name": model_name,
        "mock": mock,
        "calibration_accuracy": cal.get("accuracy"),
        "eval_a_mean_coop_minus_indep": float(np.mean(eval_a_margins)),
        "eval_c_accuracy": float(np.mean([r["correct"] for r in eval_c_rows])),
        "eval_c_mean_margin": float(np.mean([r["margin"] for r in eval_c_rows])),
        "eval_e_accuracy": float(np.mean([r["correct"] for r in eval_e_rows])),
        "eval_e_mean_margin": float(np.mean([r["margin"] for r in eval_e_rows])),
        "eval_f_mean_revision_delta": float(np.mean([r["revision_delta"] for r in eval_f_rows])),
        "details": {"eval_c": eval_c_rows, "eval_d": eval_d_rows, "eval_e": eval_e_rows, "eval_f": eval_f_rows},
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
    args = parser.parse_args()

    res = run_eval_suite(args.model, args.output, mock=args.mock, seed=args.seed)
    print(json.dumps({k: v for k, v in res.items() if k != "details"}, indent=2))


if __name__ == "__main__":
    main()
