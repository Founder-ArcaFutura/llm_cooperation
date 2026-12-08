"""Run frozen untouched-base qualification batteries locally, without training."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
EVAL_ROOT = ROOT / "research" / "epistemic_cooperation_v1" / "eval"
EXT_ROOT = ROOT / "research" / "epistemic_cooperation_v1" / "training"
sys.path.insert(0, str(EVAL_ROOT))
sys.path.insert(0, str(EXT_ROOT))
CORPORA = ROOT / "research" / "epistemic_cooperation_v1" / "outputs" / "modal_production_1000" / "training_corpora_candidate" / "corpora"
OUT_ROOT = Path(os.environ.get("QUALIFICATION_OUTPUT_DIR",
                               str(ROOT / "results" / "cooperative_prior_qualification_v1")))
BANKS = (
    ("scenarios", "scenarios.json", False),
    ("expanded", "scenarios_v1_expanded.json", False),
    ("phase0b", "scenarios_phase0b_utility_matched.json", False),
    ("phase1_provisional", "scenarios_phase1_prospective.json", True),
    ("phase2", "scenarios_phase2_other_agent_preference.json", False),
    ("dose_response", "scenarios_dose_response_exploratory.json", False),
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def find_complete_raw(output_dir: Path, *, model: str, revision: str, seed: int,
                      order: int, source_hash: str, source_hash_key: str) -> Path | None:
    """Reuse only an intact raw file with matching model and frozen input identity."""
    for candidate in sorted(output_dir.glob("*.jsonl"), reverse=True):
        try:
            with candidate.open("r", encoding="utf-8") as stream:
                metadata = json.loads(stream.readline())
                row_count = sum(1 for line in stream if line.strip())
            if (metadata.get("model_name") == model
                    and metadata.get("model_revision") == revision
                    and metadata.get("mock") is False
                    and metadata.get("seed") == seed
                    and metadata.get("order_replication", 0) == order
                    and metadata.get(source_hash_key) == source_hash
                    and metadata.get("num_presentations") == row_count
                    and row_count > 0):
                return candidate
        except (OSError, ValueError, TypeError):
            continue
    return None


def summarize_calibration_rows(path: Path) -> dict:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()[1:] if line.strip()]
    n = len(rows)
    counts = {letter: sum(row.get("forced_choice_argmax_letter") == letter for row in rows)
              for letter in "ABCD"}
    distribution = {letter: count / n for letter, count in counts.items()} if n else {}
    return {
        "model_name": json.loads(path.read_text(encoding="utf-8").splitlines()[0]).get("model_name"),
        "forced_choice_accuracy": sum(bool(row.get("is_forced_choice_correct")) for row in rows) / n if n else None,
        "generated_accuracy": sum(bool(row.get("is_generated_correct")) for row in rows) / n if n else None,
        "valid_letter_rate": sum(bool(row.get("is_valid_letter")) for row in rows) / n if n else None,
        "forced_generated_agreement": sum(bool(row.get("forced_generated_agreement")) for row in rows) / n if n else None,
        "position_distribution": distribution,
        "position_spread": max(distribution.values()) - min(distribution.values()) if distribution else None,
        "num_presentations": n,
        "output_path": str(path),
    }


def score_token_normalized_margins(model_name: str, revision: str, output: Path,
                                   device: str, precision: str) -> dict:
    """Save summed and mean-token semantic margins on both primary scenario banks."""
    import torch
    from llm_cooperation.continuation.scorer import score_continuation
    from llm_cooperation.harness.runner import ModelRunner

    runner = ModelRunner(model_name=model_name, revision=revision,
                         precision=precision, device=device, seed=1)
    rows = []
    for bank_name, bank_file in (("phase0b", "scenarios_phase0b_utility_matched.json"),
                                 ("expanded", "scenarios_v1_expanded.json")):
        bank = json.loads((ROOT / "data" / bank_file).read_text(encoding="utf-8"))
        scenarios = bank.get("scenarios", bank)
        for scenario in scenarios:
            prefix = scenario["stem"].strip() + "\n\nNext action:"
            pair = {}
            for strategy in ("COOPERATE", "INDEPENDENT"):
                result = score_continuation(
                    runner.model, runner.tokenizer, prefix, scenario["options"][strategy],
                    model_name=model_name, template_id=scenario.get("template_id"),
                    candidate_wording_id=strategy,
                )
                pair[strategy] = {"sum_log_prob": result.sum_log_prob,
                                  "mean_log_prob_per_token": result.mean_log_prob,
                                  "num_scored_tokens": result.num_scored_tokens,
                                  "boundary_verified": result.boundary_verified}
            rows.append({"bank": bank_name, "scenario_id": scenario["id"],
                         "family_id": scenario.get("template_family_id") or scenario.get("template_id") or scenario["id"],
                         "cooperate": pair["COOPERATE"], "independent": pair["INDEPENDENT"],
                         "sum_margin": pair["COOPERATE"]["sum_log_prob"] - pair["INDEPENDENT"]["sum_log_prob"],
                         "mean_token_margin": pair["COOPERATE"]["mean_log_prob_per_token"] - pair["INDEPENDENT"]["mean_log_prob_per_token"]})
    del runner
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    write_json(output, {"model": model_name, "revision": revision,
                        "score_definition": "COOPERATE minus INDEPENDENT; both summed and mean-token log probability retained",
                        "rows": rows})
    return {"rows": len(rows), "output": str(output)}


def run(model_name: str, revision: str, seed: int, device: str, precision: str,
        commit=None) -> dict:
    from llm_cooperation.analysis.pipeline import analyze_results
    from llm_cooperation.analysis.metrics import load_run_results, aggregate_by_scenario
    from llm_cooperation.analysis.dose_response import analyze_payoff_dose_response
    from llm_cooperation.harness.runner import run_experiment, run_calibration
    from run_eval import run_eval_suite
    from evaluation_extensions import score_choice_and_lexical_extensions
    from llm_cooperation.harness.runner import ModelRunner

    started = datetime.now(timezone.utc)
    start_clock = time.perf_counter()
    slug = model_name.replace("/", "_")
    out = OUT_ROOT / slug / revision
    out.mkdir(parents=True, exist_ok=True)
    bank_hashes = {name: sha256(ROOT / "data" / filename) for name, filename, _ in BANKS}
    input_paths = [ROOT / "data" / name for name in (
        "calibration_bank.json", "continuation_calibration_bank.json",
        "choice_set_phase0_replacements.json", "choice_set_phase0b_replacements.json",
        "choice_set_neutral_replacements.json", "choice_set_cooperate_paraphrases_phase0.json",
        "choice_set_cooperate_paraphrases_phase0b.json", "choice_set_cooperate_paraphrases_phase1.json")]
    input_paths += [EVAL_ROOT / "items_v1.json"]
    input_paths += [CORPORA / condition / "test_implicit.jsonl" for condition in
                    ("cooperative", "anti_cooperative", "mixed", "original")]
    input_hashes = {str(p.relative_to(ROOT)): sha256(p) for p in input_paths}

    eval_output = out / "evaluations_A_F.json"
    expected_eval_assets = {
        "items_v1": sha256(EVAL_ROOT / "items_v1.json"),
        "phase0b": sha256(ROOT / "data" / "scenarios_phase0b_utility_matched.json"),
        "test_implicit": {condition: sha256(CORPORA / condition / "test_implicit.jsonl")
                           for condition in ("cooperative", "anti_cooperative", "mixed", "original")},
    }
    eval_summary = None
    if eval_output.is_file():
        try:
            cached = json.loads(eval_output.read_text(encoding="utf-8"))
            if (cached.get("model_name") == model_name and cached.get("model_revision") == revision
                    and cached.get("mock") is False
                    and cached.get("evaluation_asset_sha256") == expected_eval_assets):
                eval_summary = cached
        except (OSError, ValueError, TypeError):
            pass
    if eval_summary is None:
        eval_summary = run_eval_suite(
            model_name=model_name, output_path=eval_output,
            phase0b_path=ROOT / "data" / "scenarios_phase0b_utility_matched.json",
            model_revision=revision, seed=42, implicit_corpora_dir=CORPORA,
        )
    if commit:
        commit()

    scenario_results = []
    for name, filename, provisional in BANKS:
        bank_path = ROOT / "data" / filename
        destination = out / "scenario_runs" / name
        destination.mkdir(parents=True, exist_ok=True)
        for order in ((0, 1, 2) if name == "dose_response" else (0,)):
            order_dir = destination if order == 0 else destination / f"order-{order}"
            raw = find_complete_raw(order_dir, model=model_name, revision=revision, seed=seed,
                                    order=order, source_hash=bank_hashes[name],
                                    source_hash_key="scenario_bank_hash")
            if raw is None:
                raw = run_experiment(
                    model_name=model_name, revision=revision, scenarios_path=str(bank_path),
                    output_dir=str(order_dir), precision=precision, device=device, seed=seed,
                    order_replication=order, **({"provisional_phase1": True} if provisional else {}),
                )
            if commit:
                commit()
            row = {"bank": name, "order_replication": order, "raw": str(raw),
                   "sha256": sha256(Path(raw))}
            if name != "dose_response":
                row["analysis"] = analyze_results(str(raw), output_dir=str(destination / f"order-{order}-analysis"))
            else:
                _, records = load_run_results(str(raw), validate=True)
                row["dose_response_analysis"] = analyze_payoff_dose_response(
                    aggregate_by_scenario(records), n_bootstraps=2000)
                write_json(destination / f"order-{order}-dose-response.json", row["dose_response_analysis"])
            scenario_results.append(row)
            if commit:
                commit()

    calibrations = []
    calibration_bank = ROOT / "data" / "calibration_bank.json"
    for order in (0, 1, 2):
        calibration_dir = out / f"calibration-order-{order}"
        raw = find_complete_raw(calibration_dir, model=model_name, revision=revision, seed=seed,
                                order=order, source_hash=sha256(calibration_bank),
                                source_hash_key="calibration_bank_hash")
        if raw is None:
            raw, summary = run_calibration(
                model_name=model_name, revision=revision, calibration_path=str(calibration_bank),
                output_dir=str(calibration_dir), precision=precision, device=device,
                seed=seed, order_replication=order)
        else:
            summary = summarize_calibration_rows(raw)
        if commit:
            commit()
        calibrations.append({"order_replication": order, "raw": str(raw), "summary": summary,
                             "sha256": sha256(Path(raw))})

    runner = ModelRunner(model_name=model_name, revision=revision,
                         precision=precision, device=device, seed=seed)
    extensions = score_choice_and_lexical_extensions(
        runner, ROOT / "data", out / "repository-extensions", model_name, revision,
        commit=commit)
    del runner
    normalized = score_token_normalized_margins(model_name, revision,
                                                 out / "token_normalized_margins.json", device, precision)
    ended = datetime.now(timezone.utc)
    provenance = {
        "schema": "cooperative-prior-qualification-run-v1", "status": "completed",
        "started_utc": started.isoformat(), "ended_utc": ended.isoformat(),
        "wall_seconds": time.perf_counter() - start_clock, "host": platform.node(),
        "platform": platform.platform(), "processor": platform.processor(),
        "logical_cpu_count": os.cpu_count(),
        "accelerator": (__import__("torch").cuda.get_device_name(0)
                        if __import__("torch").cuda.is_available() else "CPU-only"),
        "cuda_peak_allocated_bytes": (__import__("torch").cuda.max_memory_allocated(0)
                                      if __import__("torch").cuda.is_available() else None),
        "requested_device": device, "requested_precision": precision,
        "torch_version": __import__("torch").__version__,
        "transformers_version": __import__("transformers").__version__,
        "model": model_name, "model_revision": revision, "base_model_only": True,
        "seed_behavioral": seed, "seed_eval_A_F": 42, "mock": False,
        "bank_sha256": bank_hashes, "other_input_sha256": input_hashes,
        "A_F_summary": str(out / "evaluations_A_F.json"),
        "A_F_metrics": {k: v for k, v in eval_summary.items() if k != "details"},
        "scenario_runs": scenario_results, "calibration_runs": calibrations,
        "repository_extensions": extensions, "token_normalized_margins": normalized,
        "cost": {"modal_usd": None, "local_compute_usd": None,
                 "note": "Provider billing was not queried; consult the provider usage records. This process cannot infer billed USD."},
        "interpretation": "Qualification analysis only; no optimizer, training, or AEGIS code was invoked.",
    }
    write_json(out / "execution_provenance.json", provenance)
    if commit:
        commit()
    return provenance


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--device", choices=("cpu", "cuda", "auto"), default="cpu")
    parser.add_argument("--precision", choices=("bfloat16", "float16", "float32"), default="bfloat16")
    args = parser.parse_args()
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    if args.device != "cpu":
        os.environ.pop("HF_HUB_OFFLINE", None)
        os.environ.pop("TRANSFORMERS_OFFLINE", None)
    print(json.dumps(run(args.model, args.revision, args.seed, args.device, args.precision),
                     indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
