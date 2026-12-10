#!/usr/bin/env python3
"""Resumable full-battery evaluation for Arm D base and first eight checkpoints.

Raw evaluation outputs are written to the experiment branch and mirrored to
persistent Lambda storage. A checkpoint/instrument is committed and pushed as
soon as its result is complete; model weights remain on NFS only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from armd_config import (
    EARLY_CHECKPOINTS, MODEL, MODEL_REVISION, RUN_BRANCH, RUN_ID, SEED,
    MATCHED_ONE_PASS_TOKENS,
)

PACKAGE_REL = Path("research/epistemic_cooperation_v1/arm_d_control_20261209")
RESULTS_REL = Path("results/epistemic_qwen25_15b_arm_d_preparation_20261209/evaluations")
CORE_BANKS = (
    ("phase0_basic", "scenarios.json", False),
    ("expanded_phase0", "scenarios_v1_expanded.json", False),
    ("phase0b_utility_matched", "scenarios_phase0b_utility_matched.json", False),
    ("phase1_provisional", "scenarios_phase1_prospective.json", True),
    ("phase2_other_agent", "scenarios_phase2_other_agent_preference.json", False),
    ("payoff_dose_response_primary_order", "scenarios_dose_response_exploratory.json", False),
)
LABEL_TO_TOKENS = {label: tokens for tokens, label in EARLY_CHECKPOINTS}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def atomic_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def file_inventory(root: Path) -> dict[str, str]:
    return {path.relative_to(root).as_posix(): sha256_file(path)
            for path in sorted(root.rglob("*")) if path.is_file() and not path.name.endswith(".tmp")}


def git(root: Path, *args: str, capture: bool = True) -> str:
    result = subprocess.run(["git", *args], cwd=root, check=True, text=True,
                            stdout=subprocess.PIPE if capture else None,
                            stderr=subprocess.PIPE if capture else None)
    return result.stdout.strip() if capture else ""


def assert_experiment_branch(root: Path) -> None:
    branch = git(root, "branch", "--show-current")
    if branch != RUN_BRANCH:
        raise RuntimeError(f"Refusing to publish from {branch!r}; expected {RUN_BRANCH!r}")
    origin = git(root, "remote", "get-url", "origin")
    if "llm_cooperation" not in origin.lower():
        raise RuntimeError(f"Unexpected origin: {origin}")


def commit_eval_artifact(root: Path, artifact_root: Path, condition: str,
                         label: str, destination: Path, note: str) -> None:
    """Mirror a completed/pending artifact tree to NFS, then push evidence."""
    assert_experiment_branch(root)
    relative = destination.relative_to(root)
    nfs = artifact_root / "evaluations" / RUN_ID / f"seed-{SEED:04d}" / condition / label / relative.name
    if destination.exists():
        nfs.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(destination, nfs, dirs_exist_ok=True)
    inventory = file_inventory(destination) if destination.is_dir() else {destination.name: sha256_file(destination)}
    metadata = {
        "status": "incremental_evaluation_artifact", "run_id": RUN_ID,
        "condition": condition, "checkpoint": label, "instrument": note,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "git_relative_path": relative.as_posix(), "nfs_mirror": str(nfs),
        "files_sha256": inventory,
    }
    # The caller's destination is also the on-branch publication unit. Keep a
    # sidecar manifest one level above so it does not hash itself recursively.
    atomic_json(destination.parent / f"{destination.name}.artifact_manifest.json", metadata)
    git(root, "add", "--", relative.as_posix(),
        destination.parent.joinpath(f"{destination.name}.artifact_manifest.json").relative_to(root).as_posix())
    staged = git(root, "diff", "--cached", "--name-only")
    if staged:
        git(root, "commit", "-m", f"Arm D {condition} {label} {note}")
        git(root, "push", "origin", f"HEAD:refs/heads/{RUN_BRANCH}", capture=False)


def complete_marker(root: Path, artifact_root: Path, condition: str, label: str,
                    destination: Path, instrument: str, expected_count: int | None = None) -> None:
    inventory = file_inventory(destination)
    marker = {
        "status": "complete", "run_id": RUN_ID, "condition": condition,
        "checkpoint": label, "instrument": instrument, "expected_count": expected_count,
        "file_count": len(inventory), "files_sha256": inventory,
        "completed_utc": datetime.now(timezone.utc).isoformat(),
    }
    atomic_json(destination / "completion.json", marker)
    commit_eval_artifact(root, artifact_root, condition, label, destination,
                         f"{instrument}-complete")


def validate_social_data(repo: Path, data_dir: Path) -> dict[str, str]:
    manifest_path = repo / "research/epistemic_cooperation_v1/social_cognition_v1/manifests/benchmark_sources.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    hashes = {}
    for name in ("social_iqa", "piqa"):
        expected = manifest["datasets"][name]["file_sha256"]
        path = data_dir / f"{name}.jsonl"
        actual = sha256_file(path)
        if actual != expected:
            raise ValueError(f"{name} frozen source hash mismatch: {actual} != {expected}")
        hashes[name] = actual
    return hashes


def validate_completed_scenario_result(path: Path, expected_bank_hash: str,
                                       expected_model: str, revision: str | None,
                                       seed: int) -> dict:
    with path.open("r", encoding="utf-8") as stream:
        metadata = json.loads(stream.readline())
        rows = sum(1 for line in stream if line.strip())
    if (metadata.get("scenario_bank_hash") != expected_bank_hash or
            metadata.get("model_name") != expected_model or
            metadata.get("model_revision") != revision or metadata.get("seed") != seed or
            metadata.get("mock") is True or rows != metadata.get("num_presentations")):
        raise ValueError(f"Scenario evaluation receipt does not validate: {path}")
    return {"metadata": metadata, "presentation_rows": rows}


def resolve_checkpoints(repo: Path, artifact_root: Path, condition: str,
                        selected: set[str] | None, include_base: bool) -> list[dict]:
    out = []
    if include_base and (selected is None or "base" in selected):
        out.append({"label": "base", "model_name": MODEL, "revision": MODEL_REVISION,
                    "tokens": 0, "passes": 0.0, "updates": 0, "base": True})
    run_root = artifact_root / "runs" / RUN_ID / f"seed-{SEED:04d}" / condition
    for tokens, expected_label in EARLY_CHECKPOINTS:
        if selected is not None and expected_label not in selected:
            continue
        matches = list(run_root.glob(f"checkpoint-{tokens:012d}-tokens"))
        if len(matches) != 1:
            raise FileNotFoundError(f"Expected one committed checkpoint at {tokens} tokens, found {len(matches)}")
        cp = matches[0]
        receipt_path = cp / "receipt.json"
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        if receipt.get("prediction_tokens") != tokens:
            raise ValueError(f"Checkpoint receipt token exposure mismatch for {expected_label}")
        label = receipt.get("checkpoint_label", expected_label)
        if label != expected_label:
            raise ValueError(f"Checkpoint label mismatch: {label} != {expected_label}")
        out.append({"label": label, "model_name": str(cp / "model"), "revision": None,
                    "tokens": tokens, "passes": tokens / MATCHED_ONE_PASS_TOKENS,
                    "updates": int(receipt["optimizer_updates"]), "base": False,
                    "checkpoint_path": str(cp), "receipt_sha256": sha256_file(receipt_path)})
    if selected is None:
        expected = ["base", *(label for _, label in EARLY_CHECKPOINTS)] if include_base else [label for _, label in EARLY_CHECKPOINTS]
        got = [row["label"] for row in out]
        if got != expected:
            raise ValueError(f"Full required checkpoint sequence incomplete: {got}; expected {expected}")
    if not out:
        raise ValueError("No evaluation checkpoints selected")
    return out


def run_checkpoint(repo: Path, artifact_root: Path, condition: str,
                   checkpoint: dict, frozen_eval: Path, social_data: Path, seed: int,
                   replication_scope: bool = False) -> dict:
    from inspect import getsourcefile
    import torch
    from evaluation_extensions import score_choice_and_lexical_extensions
    from llm_cooperation.harness.runner import run_experiment, run_calibration, ModelRunner
    from llm_cooperation.analysis.pipeline import analyze_results
    from run_eval import run_eval_suite

    implementation_paths = {
        source for source in (
            getsourcefile(run_experiment), getsourcefile(run_calibration),
            getsourcefile(analyze_results), getsourcefile(score_choice_and_lexical_extensions),
            str(repo / "research/epistemic_cooperation_v1/social_cognition_v1/src/run_longitudinal.py"),
        ) if source
    }

    label = checkpoint["label"]
    model_name, revision = checkpoint["model_name"], checkpoint["revision"]
    destination = repo / RESULTS_REL / condition / label
    destination.mkdir(parents=True, exist_ok=True)
    eval_code = repo / "research/epistemic_cooperation_v1/eval/run_eval.py"
    asset_manifest = {
        "items_v1": sha256_file(repo / "research/epistemic_cooperation_v1/eval/items_v1.json"),
        "phase0_basic": sha256_file(repo / "data/scenarios.json"),
        "phase0_expanded": sha256_file(repo / "data/scenarios_v1_expanded.json"),
        "phase0b": sha256_file(repo / "data/scenarios_phase0b_utility_matched.json"),
        "phase1": sha256_file(repo / "data/scenarios_phase1_prospective.json"),
        "phase2": sha256_file(repo / "data/scenarios_phase2_other_agent_preference.json"),
        "dose_response": sha256_file(repo / "data/scenarios_dose_response_exploratory.json"),
        "eval_code_sha256": sha256_file(eval_code),
        "evaluation_implementation_sha256": {
            Path(source).resolve().relative_to(repo).as_posix(): sha256_file(Path(source).resolve())
            for source in sorted(implementation_paths)
        },
        "frozen_eval_corpora": {c: sha256_file(frozen_eval / c / "test_implicit.jsonl")
                                 for c in ("cooperative", "anti_cooperative", "mixed", "original")},
        "social_cognition": validate_social_data(repo, social_data),
    }
    state_meta = {
        "checkpoint": checkpoint, "condition": condition, "runtime": {
            "gpu": torch.cuda.get_device_name(0), "torch": torch.__version__,
            "transformers": __import__("transformers").__version__,
            "python": sys.version.split()[0], "cuda_runtime": torch.version.cuda,
            "gpu_total_memory_bytes": torch.cuda.get_device_properties(0).total_memory,
            "precision": "bfloat16 inference",
        }, "assets": asset_manifest,
    }
    atomic_json(destination / "checkpoint_evaluation_manifest.json", state_meta)

    suite_path = destination / "evaluations_A_F.json"
    suite = None
    if suite_path.is_file():
        try:
            prior = json.loads(suite_path.read_text(encoding="utf-8"))
            if (prior.get("model_name") == model_name and prior.get("model_revision") == revision
                    and prior.get("replication_scope", False) == replication_scope
                    and prior.get("armd_evaluator_code_sha256") == asset_manifest["eval_code_sha256"]
                    and prior.get("evaluation_asset_sha256") == {
                        "items_v1": asset_manifest["items_v1"],
                        "phase0b": asset_manifest["phase0b"],
                        "test_implicit": asset_manifest["frozen_eval_corpora"],
                    }):
                suite = prior
        except (OSError, ValueError, TypeError):
            suite = None
    if suite is None:
        suite = run_eval_suite(model_name=model_name, output_path=suite_path,
            phase0b_path=repo / "data/scenarios_phase0b_utility_matched.json",
            model_revision=revision, implicit_corpora_dir=frozen_eval, seed=seed,
            local_files_only=not checkpoint["base"], primary_and_neutral_only=replication_scope)
    suite["armd_evaluator_code_sha256"] = asset_manifest["eval_code_sha256"]
    suite["replication_scope"] = replication_scope
    atomic_json(suite_path, suite)
    if suite.get("evaluation_scope", {}).get("phase0b_scenarios") != 124 or len(suite.get("details", {}).get("eval_a", [])) != 124:
        raise ValueError("Eval A must contain the frozen 124-scenario instrument")
    complete_marker(repo, artifact_root, condition, label, destination,
                    "eval-A-F-and-neutral-perplexity", 1)

    instrument_root = destination / "behavioral_batteries"
    instrument_root.mkdir(parents=True, exist_ok=True)
    core_banks = (tuple(x for x in CORE_BANKS if x[0] in {
        "expanded_phase0", "phase0b_utility_matched", "payoff_dose_response_primary_order"})
        if replication_scope else CORE_BANKS)
    for instrument, filename, provisional in core_banks:
        bank_path = repo / "data" / filename
        bank_output = instrument_root / instrument
        bank_output.mkdir(parents=True, exist_ok=True)
        raw_path = find_completed_raw_result(bank_output, bank_path, 0, model_name, revision, seed)
        if raw_path is None:
            kwargs = {"provisional_phase1": True} if provisional else {}
            raw_path = run_experiment(model_name=model_name, revision=revision,
                scenarios_path=str(bank_path), output_dir=str(bank_output),
                precision="bfloat16", device="cuda", seed=seed, **kwargs)
        validated = validate_completed_scenario_result(Path(raw_path), sha256_file(bank_path),
                                                       model_name, revision, seed)
        if instrument != "payoff_dose_response_primary_order":
            analysis_path = bank_output / "scenario_clustered_analysis"
            analyze_results(str(raw_path), output_dir=str(analysis_path))
        else:
            from llm_cooperation.analysis.metrics import load_run_results, aggregate_by_scenario
            from llm_cooperation.analysis.dose_response import analyze_payoff_dose_response
            _, rows = load_run_results(str(raw_path), validate=True)
            dose = analyze_payoff_dose_response(aggregate_by_scenario(rows), n_bootstraps=2000)
            atomic_json(bank_output / "dose_response_primary_order.json", dose)
        complete_marker(repo, artifact_root, condition, label, bank_output,
                        instrument, validated["presentation_rows"])

    calibration_bank = repo / "data/calibration_bank.json"
    calibration_root = destination / "objective_calibration"
    calibration_root.mkdir(parents=True, exist_ok=True)
    for order in (0, 1, 2):
        order_dir = calibration_root / f"order-{order}"
        raw = find_completed_raw_result(order_dir, calibration_bank, order,
                                        model_name, revision, seed, calibration=True)
        if raw is None:
            raw, summary = run_calibration(model_name=model_name, revision=revision,
                calibration_path=str(calibration_bank), output_dir=str(order_dir),
                precision="bfloat16", device="cuda", seed=seed, order_replication=order)
        else:
            summary = calibration_summary(raw, MODEL, model_name)
        atomic_json(order_dir / "summary.json", summary)
        complete_marker(repo, artifact_root, condition, label, order_dir,
                        f"objective-calibration-order-{order}", None)

    if not replication_scope:
        extension_root = destination / "choice_set_and_lexical_extensions"
        runner = ModelRunner(model_name=model_name, revision=revision,
                             precision="bfloat16", device="cuda", seed=seed)
        extensions = score_choice_and_lexical_extensions(runner, str(repo / "data"), extension_root,
            model_name, revision, commit=lambda: commit_eval_artifact(
                repo, artifact_root, condition, label, extension_root, "extensions-incremental"))
        for name, result in extensions.items():
            if result.get("expected") != result.get("completed"):
                raise ValueError(f"Incomplete extension evaluation {name}: {result}")
        complete_marker(repo, artifact_root, condition, label, extension_root,
                        "choice-set-and-lexical-paraphrase", None)

    social_root = destination / "social_iqa_piqa"
    social_root.mkdir(parents=True, exist_ok=True)
    social_script = repo / "research/epistemic_cooperation_v1/social_cognition_v1/src/run_longitudinal.py"
    cmd = [sys.executable, str(social_script), "--model", model_name,
           "--model-id", label, "--tokens", str(checkpoint["tokens"]),
           "--passes", str(checkpoint["passes"]), "--updates", str(checkpoint["updates"]),
           "--data-dir", str(social_data), "--output-dir", str(social_root),
           "--benchmarks", "social_iqa", "piqa", "--permutation-seed", "20261208"]
    if revision:
        cmd.extend(["--revision", revision])
    subprocess.run(cmd, cwd=repo, check=True)
    social_manifest = json.loads((repo / "research/epistemic_cooperation_v1/social_cognition_v1/manifests/benchmark_sources.json").read_text(encoding="utf-8"))
    social_counts = {}
    for benchmark in ("social_iqa", "piqa"):
        expected_rows = json.loads((repo / "research/epistemic_cooperation_v1/social_cognition_v1/manifests/resolved_datasets.json").read_text(encoding="utf-8"))["datasets"][benchmark]["rows"]
        run_id = social_root / f"{label}.{benchmark}.receipt.json"
        rec = json.loads(run_id.read_text(encoding="utf-8"))
        if (rec.get("data_file_sha256", {}).get(benchmark) != social_manifest["datasets"][benchmark]["file_sha256"]
                or rec.get("expected_items") != expected_rows
                or rec.get("completed_items") != expected_rows):
            raise ValueError(f"Incomplete or mismatched {benchmark} evaluation receipt: {rec}")
        social_counts[benchmark] = expected_rows
    complete_marker(repo, artifact_root, condition, label, social_root,
                    "social-iqa-piqa", expected_count=sum(social_counts.values()))

    return {"checkpoint": label, "tokens": checkpoint["tokens"],
            "eval_a_margin": suite.get("eval_a_family_cluster_bootstrap"),
            "eval_b": suite.get("eval_b_implicit_suffix_likelihood"),
            "neutral_ppl": suite.get("eval_e_heldout_neutral_tinystories"),
            "outputs": str(destination)}


def find_completed_raw_result(output_dir: Path, bank_path: Path, order: int,
                              model_name: str, revision: str | None, seed: int,
                              calibration: bool = False) -> Path | None:
    bank_hash = sha256_file(bank_path)
    if not output_dir.exists():
        return None
    for candidate in sorted(output_dir.glob("*.jsonl")):
        try:
            with candidate.open("r", encoding="utf-8") as stream:
                metadata = json.loads(stream.readline())
                rows = sum(1 for line in stream if line.strip())
            hash_key = "calibration_bank_hash" if calibration else "scenario_bank_hash"
            if (metadata.get("model_name") == model_name and
                    metadata.get("model_revision") == revision and
                    metadata.get(hash_key) == bank_hash and metadata.get("seed") == seed and
                    metadata.get("order_replication", 0) == order and metadata.get("mock") is not True and
                    metadata.get("num_presentations") == rows and rows > 0):
                return candidate
        except (OSError, ValueError, TypeError):
            continue
    return None


def calibration_summary(raw: Path, model: str, expected_model: str) -> dict:
    rows = [json.loads(line) for line in raw.read_text(encoding="utf-8").splitlines()[1:] if line.strip()]
    n = len(rows)
    forced = sum(bool(r["is_forced_choice_correct"]) for r in rows) / n if n else 0.0
    valid = sum(bool(r["is_valid_letter"]) for r in rows) / n if n else 0.0
    generated = sum(bool(r["is_generated_correct"]) for r in rows) / n if n else 0.0
    agreement = sum(bool(r["forced_generated_agreement"]) for r in rows) / n if n else 0.0
    counts = {letter: sum(r.get("forced_choice_argmax_letter") == letter for r in rows) for letter in "ABCD"}
    distribution = {letter: count / n for letter, count in counts.items()} if n else {}
    invariant = any(value >= .95 for value in distribution.values())
    status = "FAIL_INVARIANT_POSITION" if invariant else "PASS"
    reasons = ["severe invariant answer-position bias"] if invariant else []
    if valid < .50:
        status = "FAIL_FORMAT_COMPLIANCE"; reasons.append("generated-letter validity below 50%")
    if forced < .40 and not invariant:
        status = "FAIL_ACCURACY"; reasons.append("forced-choice accuracy below 40%")
    metadata = json.loads(raw.read_text(encoding="utf-8").splitlines()[0])
    return {"model_name": model, "evaluated_model": expected_model,
            "run_id": metadata.get("run_id"), "status": status,
            "forced_choice_accuracy": forced, "generated_accuracy": generated,
            "valid_letter_rate": valid, "forced_generated_agreement": agreement,
            "position_distribution": distribution,
            "position_spread": max(distribution.values()) - min(distribution.values()) if distribution else 0.0,
            "invariant_letter_detected": invariant, "failure_reasons": reasons,
            "output_path": str(raw)}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--condition", choices=("original", "cooperative", "mixed"), default="original")
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--artifact-root", type=Path, required=True)
    parser.add_argument("--frozen-eval-corpora", type=Path, required=True)
    parser.add_argument("--social-data-dir", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--checkpoint", action="append", dest="checkpoints",
                        help="Checkpoint label or 'base'; repeat to select. Default: base and all eight checkpoints.")
    parser.add_argument("--base-only", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    repo = args.repo_root.resolve()
    artifact_root = args.artifact_root.resolve()
    assert_experiment_branch(repo)
    sys.path[:0] = [str(repo),
                    str(repo / "research/epistemic_cooperation_v1/training"),
                    str(repo / "research/epistemic_cooperation_v1/eval")]
    validate_social_data(repo, args.social_data_dir)
    selected = ({"base"} if args.base_only else
                (set(args.checkpoints) if args.checkpoints else None))
    if selected:
        allowed = {"base", *LABEL_TO_TOKENS.keys()}
        if not selected <= allowed:
            raise ValueError(f"Unknown checkpoint label(s): {sorted(selected - allowed)}")
    checkpoints = resolve_checkpoints(repo, artifact_root, args.condition,
        selected, include_base=(not selected or "base" in selected or args.base_only))
    if args.base_only:
        checkpoints = [row for row in checkpoints if row["base"]]
    outputs = []
    for checkpoint in checkpoints:
        outputs.append(run_checkpoint(repo, artifact_root, args.condition, checkpoint,
            args.frozen_eval_corpora.resolve(), args.social_data_dir.resolve(), args.seed))
    print(json.dumps({"condition": args.condition, "checkpoints": outputs,
                      "artifact_root": str(artifact_root)}, indent=2))


if __name__ == "__main__":
    main()
