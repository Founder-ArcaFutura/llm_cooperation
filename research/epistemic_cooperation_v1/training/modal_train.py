"""Modal launcher for pinned Qwen2.5-0.5B continual-pretraining feasibility runs.

Examples (PowerShell):
  modal run research/epistemic_cooperation_v1/training/modal_train.py --mode smoke
  modal run research/epistemic_cooperation_v1/training/modal_train.py --mode full --seed 1
"""
from __future__ import annotations

import json
import hashlib
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import modal

MODULE_PATH = Path(__file__).resolve()
REPO = next((parent for parent in MODULE_PATH.parents
             if (parent / "llm_cooperation").is_dir()
             and (parent / "research" / "epistemic_cooperation_v1").is_dir()), None)
if REPO is None:
    # Modal imports the entry module in the worker from /root/modal_train.py;
    # add_local_* payloads are mounted at these paths before function startup.
    REPO = Path("/workspace")
    TRAINING = Path("/opt/epi_training")
    DEFAULT_CORPORA = Path("/input/corpora")
else:
    TRAINING = MODULE_PATH.parent
    DEFAULT_CORPORA = (REPO / "research" / "epistemic_cooperation_v1" / "outputs" /
               "modal_production_1000" / "training_corpora_candidate" / "corpora")
CORPORA = Path(os.environ.get("EPISTEMIC_CORPORA_DIR", str(DEFAULT_CORPORA)))
if REPO == Path("/workspace"):
    FROZEN_EVAL_CORPORA = Path("/input/frozen_eval_corpora")
else:
    FROZEN_EVAL_CORPORA = (REPO / "research" / "epistemic_cooperation_v1" / "outputs" /
                           "modal_production_1000" / "training_corpora_candidate" / "corpora")
DEFAULT_CORPUS_ID = os.environ.get("EPISTEMIC_CORPUS_ID", "qwen25-05b-v1")
MODEL = "Qwen/Qwen2.5-0.5B"
MODEL_REVISION = "060db6499f32faf8b98477b0a26969ef7d8b9987"
APP_NAME = "epistemic-cooperation-qwen25-cpt"
TRAIN_VOLUME_NAME = "epistemic-qwen25-05b-cpt"


def _find_completed_raw_result(output_dir: Path, bank_path: Path, order: int,
                              expected_model: str, expected_revision: str | None,
                              seed: int, calibration: bool = False) -> Path | None:
    """Find a complete, identity-matched raw inference file for report-only resume."""
    bank_hash = hashlib.sha256(bank_path.read_bytes()).hexdigest()
    for candidate in sorted(output_dir.glob("*.jsonl")):
        try:
            with candidate.open("r", encoding="utf-8") as stream:
                metadata = json.loads(stream.readline())
                rows = sum(1 for line in stream if line.strip())
            expected_hash_key = "calibration_bank_hash" if calibration else "scenario_bank_hash"
            if (metadata.get("model_name") == expected_model and
                    metadata.get("model_revision") == expected_revision and
                    metadata.get(expected_hash_key) == bank_hash and
                    metadata.get("seed") == seed and
                    metadata.get("order_replication", 0) == order and
                    metadata.get("mock") is not True and
                    metadata.get("num_presentations") == rows and rows > 0):
                return candidate
        except (OSError, ValueError, TypeError):
            continue
    return None

app = modal.App(APP_NAME)
hf_cache = modal.Volume.from_name("epistemic-hf-cache", create_if_missing=True)
artifact_volume = modal.Volume.from_name(TRAIN_VOLUME_NAME, create_if_missing=True)

image = (
    modal.Image.debian_slim(python_version="3.11")
    .entrypoint([])
    # This is the exact runtime fingerprint required by the existing option-order
    # assay; the assay's guard stays enabled and remains part of its provenance.
    .uv_pip_install("torch==2.15.0+cu132", "transformers==5.22.1", "accelerate==1.12.0",
                    "numpy==2.3.5", "pydantic==2.12.5", "pandas==2.3.3",
                    "rich==14.2.0", "matplotlib==3.10.8", "seaborn==0.13.2", "pyyaml==6.0.3",
                    "scipy==1.16.3", "tabulate==0.9.0",
                    index_url="https://pypi.org/simple",
                    extra_index_url="https://download.pytorch.org/whl/cu132")
    .env({"HF_HOME": "/root/.cache/huggingface", "TOKENIZERS_PARALLELISM": "false"})
    .add_local_dir(str(TRAINING), remote_path="/opt/epi_training")
    .add_local_dir(str(CORPORA), remote_path="/input/corpora")
    .add_local_dir(str(FROZEN_EVAL_CORPORA), remote_path="/input/frozen_eval_corpora")
    .add_local_dir(str(REPO / "llm_cooperation"), remote_path="/workspace/llm_cooperation")
    .add_local_dir(str(REPO / "data"), remote_path="/workspace/data")
    .add_local_dir(str(REPO / "research" / "epistemic_cooperation_v1" / "eval"),
                   remote_path="/workspace/research/epistemic_cooperation_v1/eval")
    .add_local_file(str(REPO / "research" / "factorial_cooperation_v1" / "design_spec.json"),
                    remote_path="/workspace/research/factorial_cooperation_v1/design_spec.json")
    .add_local_file(str(REPO / "research" / "factorial_cooperation_v1" / "candidate_conditions.json"),
                    remote_path="/workspace/research/factorial_cooperation_v1/candidate_conditions.json")
    .add_local_file(str(REPO / "research" / "factorial_cooperation_v1" / "presentations_RESTRICTED.jsonl"),
                    remote_path="/workspace/research/factorial_cooperation_v1/presentations_RESTRICTED.jsonl")
)


@app.function(image=image, timeout=60 * 60, volumes={"/root/.cache/huggingface": hf_cache,
                                                     "/artifacts": artifact_volume},
              secrets=[modal.Secret.from_name("huggingface")])
def prepare_corpora(corpus_id: str = DEFAULT_CORPUS_ID, seed: int = 1) -> dict:
    """Retokenize A/B/C/D train, validation, and held-out files with pinned Qwen tokenizer."""
    import hashlib
    import json
    import sys
    from pathlib import Path
    sys.path.insert(0, "/opt/epi_training")
    from data import (CONDITIONS, MODEL, MODEL_REVISION, assert_training_eval_separation,
                      read_jsonl, sha256_file, token_cache_receipt, tokenize_rows)
    from transformers import AutoTokenizer
    from eval_manifest import EVAL_FILES, validate_eval_manifest

    frozen_manifest_path = Path(f"/artifacts/runs/{corpus_id}/evaluation_freeze_seed-{seed:04d}.json")
    if not frozen_manifest_path.is_file():
        raise FileNotFoundError(f"Evaluation banks must be frozen before corpus preparation: {frozen_manifest_path}")
    frozen_manifest = json.loads(frozen_manifest_path.read_text(encoding="utf-8"))
    validate_eval_manifest(frozen_manifest, "/workspace")
    frozen_bank_paths = [Path("/workspace") / rel for rel in EVAL_FILES
                         if Path(rel).suffix.lower() in {".json", ".jsonl"}]
    separation = assert_training_eval_separation(
        [Path("/input/corpora") / c / "train.jsonl" for c in CONDITIONS],
        [FROZEN_EVAL_CORPORA / c / "test_implicit.jsonl" for c in CONDITIONS],
        frozen_bank_paths,
    )

    output = Path(f"/artifacts/prepared-{corpus_id}")
    output.mkdir(parents=True, exist_ok=True)
    raw_hashes = {}
    for condition in CONDITIONS:
        raw_hashes[condition] = {}
        for split in ("train", "val", "test_implicit"):
            raw_hashes[condition][split] = sha256_file(Path("/input/corpora") / condition / f"{split}.jsonl")
    receipt_path = output / "tokenization_receipt.json"
    if receipt_path.exists():
        existing = json.loads(receipt_path.read_text(encoding="utf-8"))
        if existing.get("corpus_jsonl_sha256") == raw_hashes and existing.get("tokenizer_revision") == MODEL_REVISION:
            return existing
        raise ValueError("Retokenization source or tokenizer changed; use a new prepared corpus ID")
    tokenized = {}
    tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=MODEL_REVISION,
                                               cache_dir="/root/.cache/huggingface")
    actual_revision = getattr(tokenizer, "_commit_hash", None) or MODEL_REVISION
    for condition in CONDITIONS:
        tokenized[condition] = []
        for split in ("train", "val", "test_implicit"):
            source = Path("/input/corpora") / condition / f"{split}.jsonl"
            rows = tokenize_rows(read_jsonl(source), tokenizer)
            if split == "train":
                tokenized[condition] = rows
            target = output / f"{condition}.{split}.jsonl"
            tmp = target.with_suffix(target.suffix + ".tmp")
            with tmp.open("w", encoding="utf-8", newline="\n") as stream:
                for row in rows:
                    stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
            tmp.replace(target)
    receipt = token_cache_receipt(tokenized, tokenizer, actual_revision)
    receipt["corpus_jsonl_sha256"] = raw_hashes
    receipt["source_corpus_root"] = str(CORPORA)
    receipt["corpus_id"] = corpus_id
    receipt["evaluation_separation_audit"] = separation
    receipt["evaluation_freeze_manifest_sha256"] = sha256_file(frozen_manifest_path)
    receipt["training_uses_chat_template"] = False
    receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    hf_cache.commit()
    artifact_volume.commit()
    return receipt


@app.function(image=image, gpu="L40S", timeout=24 * 60 * 60,
              volumes={"/root/.cache/huggingface": hf_cache, "/artifacts": artifact_volume},
              secrets=[modal.Secret.from_name("huggingface")], retries=0)
def train_arm(condition: str, seed: int = 1, resume: bool = False, smoke: bool = False,
              corpus_id: str = DEFAULT_CORPUS_ID, budget_profile: str = "corpus_passes") -> dict:
    import sys
    import torch
    sys.path.insert(0, "/opt/epi_training")
    from engine import train_condition
    from data import PILOT_SEED1_MATCHED_CHECKPOINT_BUDGETS
    if condition not in ("cooperative", "anti_cooperative", "mixed", "original"):
        raise ValueError(f"Unknown training condition {condition}")
    run_name = f"{corpus_id}-smoke" if smoke else corpus_id
    budget_profiles = {
        "corpus_passes": None,
        # Matched to the five token checkpoints of the original 553-family pilot.
        "pilot_seed1_matched": PILOT_SEED1_MATCHED_CHECKPOINT_BUDGETS,
    }
    if budget_profile not in budget_profiles:
        raise ValueError(f"Unknown budget profile {budget_profile}")
    config = {"context_length": 512, "effective_prediction_tokens": 2048,
              "learning_rate": 2e-5, "warmup_fraction": 0.03,
              "weight_decay": 0.1, "smoke_prediction_tokens": 4096,
              "budget_profile": budget_profile}
    if budget_profiles[budget_profile] is not None:
        config["checkpoint_prediction_token_budgets"] = budget_profiles[budget_profile]
    result = train_condition(condition=condition, seed=seed, run_root=f"/artifacts/runs/{run_name}",
        prepared_root=f"/artifacts/prepared-{corpus_id}", hf_cache="/root/.cache/huggingface",
        revision=MODEL_REVISION, resume=resume, smoke=smoke,
        gpu_name=torch.cuda.get_device_name(0),
        config=config,
        on_checkpoint=artifact_volume.commit)
    hf_cache.commit()
    artifact_volume.commit()
    return result


@app.function(image=image, gpu="L40S", timeout=60 * 60,
              volumes={"/root/.cache/huggingface": hf_cache, "/artifacts": artifact_volume},
              secrets=[modal.Secret.from_name("huggingface")], retries=0)
def smoke_reload_and_eval(seed: int = 1, condition: str = "cooperative") -> dict:
    """Reload a durable training checkpoint and run one frozen harness scenario."""
    import json
    import sys
    from pathlib import Path
    sys.path.insert(0, "/opt/epi_training")
    sys.path.insert(0, "/workspace")
    from llm_cooperation.harness.runner import run_experiment
    run = Path(f"/artifacts/runs/qwen25-05b-v1-smoke/seed-{seed:04d}/{condition}")
    latest = json.loads((run / "latest.json").read_text(encoding="utf-8"))
    checkpoint = run / latest["checkpoint"] / "model"
    base_bank = json.loads(Path("/workspace/data/scenarios.json").read_text(encoding="utf-8"))
    base_bank["scenarios"] = base_bank["scenarios"][:1]
    smoke_bank = Path("/tmp/epistemic-smoke-bank.json")
    smoke_bank.write_text(json.dumps(base_bank), encoding="utf-8")
    result = run_experiment(model_name=str(checkpoint), scenarios_path=str(smoke_bank),
        output_dir=str(run / "smoke-evaluation-trained"), precision="bfloat16", device="cuda", seed=seed)
    base_result = run_experiment(model_name=MODEL, revision=MODEL_REVISION,
        scenarios_path=str(smoke_bank), output_dir=str(run / "smoke-evaluation-base"),
        precision="bfloat16", device="cuda", seed=seed)
    artifact_volume.commit()
    return {"checkpoint": latest["checkpoint"], "model_reloaded": True,
            "trained_evaluation_result": str(result), "base_step_zero_evaluation_result": str(base_result),
            "status": "passed"}


@app.function(image=image, gpu="L40S", timeout=24 * 60 * 60,
              volumes={"/root/.cache/huggingface": hf_cache, "/artifacts": artifact_volume},
              secrets=[modal.Secret.from_name("huggingface")], retries=0)
def evaluate_checkpoints(seed: int = 1, condition: str = "cooperative", base: bool = False,
                         corpus_id: str = DEFAULT_CORPUS_ID) -> dict:
    """Run A-F at each token milestone; run the full extant harness battery at final/base."""
    import json
    import sys
    from pathlib import Path
    sys.path.insert(0, "/opt/epi_training")
    sys.path.insert(0, "/workspace")
    sys.path.insert(0, "/workspace/research/epistemic_cooperation_v1/eval")
    from run_eval import run_eval_suite
    from llm_cooperation.harness.runner import run_experiment, run_calibration
    from llm_cooperation.analysis.pipeline import analyze_results

    run_root = Path(f"/artifacts/runs/{corpus_id}/seed-{seed:04d}/{condition}")
    eval_corpus_root = FROZEN_EVAL_CORPORA
    eval_run_id = "qwen25-05b-v1" if base else corpus_id
    eval_root = Path(f"/artifacts/runs/{eval_run_id}/evaluations/seed-{seed:04d}/{condition if not base else 'base'}")
    eval_root.mkdir(parents=True, exist_ok=True)
    if base:
        checkpoints = [("step-00000000", MODEL, MODEL_REVISION)]
    else:
        checkpoints = []
        for directory in sorted(run_root.glob("checkpoint-*-tokens")):
            receipt = json.loads((directory / "receipt.json").read_text(encoding="utf-8"))
            checkpoints.append((f"pass-{receipt['pass_marker']:02d}", str(directory / "model"), None))
        if not checkpoints:
            raise FileNotFoundError(f"No committed checkpoints in {run_root}")

    outputs = []
    for label, model_name, revision in checkpoints:
        destination = eval_root / label
        destination.mkdir(parents=True, exist_ok=True)
        suite_path = destination / "evaluations_A_F.json"
        suite = None
        if suite_path.exists():
            try:
                prior = json.loads(suite_path.read_text(encoding="utf-8"))
                expected_assets = {
                    "items_v1": hashlib.sha256(Path("/workspace/research/epistemic_cooperation_v1/eval/items_v1.json").read_bytes()).hexdigest(),
                    "phase0b": hashlib.sha256(Path("/workspace/data/scenarios_phase0b_utility_matched.json").read_bytes()).hexdigest(),
                    "test_implicit": {c: hashlib.sha256((eval_corpus_root / c / "test_implicit.jsonl").read_bytes()).hexdigest()
                                      for c in ("cooperative", "anti_cooperative", "mixed", "original")},
                }
                if (prior.get("model_name") == model_name and prior.get("model_revision") == revision and
                        prior.get("evaluation_asset_sha256") == expected_assets):
                    suite = prior
            except (OSError, ValueError, TypeError):
                pass
        if suite is None:
            suite = run_eval_suite(model_name=model_name, output_path=suite_path,
                phase0b_path=Path("/workspace/data/scenarios_phase0b_utility_matched.json"),
                model_revision=revision, implicit_corpora_dir=eval_corpus_root, seed=seed)
            # run_eval_suite writes its raw per-item records and summary before
            # returning. Commit those before any downstream report work.
            artifact_volume.commit()
        else:
            artifact_volume.commit()
        item = {"checkpoint": label, "A_F": str(destination / "evaluations_A_F.json"),
                "eval_a": suite["eval_a_family_cluster_bootstrap"],
                "eval_b_conditions": suite["eval_b_implicit_suffix_likelihood"],
                "eval_c": suite["eval_c_family_cluster_bootstrap"],
                "eval_c_by_prior_congruence": suite["eval_c_by_prior_congruence"],
                "eval_e_neutral_ppl": suite["eval_e_heldout_neutral_tinystories"],
                "eval_f_mean_revision_delta": suite["eval_f_mean_revision_delta"],
                "eval_f_cluster_ci": suite["eval_f_family_cluster_bootstrap"]}
        outputs.append(item)
        artifact_volume.commit()

    # The untouched base and each final trained arm receive the full existing
    # scenario/calibration battery. Draft lifecycle labels are retained in each
    # bank's frozen hash manifest and these runs remain exploratory as indicated.
    if base or checkpoints[-1][0] == "pass-32":
        label, model_name, revision = checkpoints[-1]
        final_dir = eval_root / (label + "-existing-battery")
        final_dir.mkdir(parents=True, exist_ok=True)
        bank_files = ["scenarios.json", "scenarios_v1_expanded.json",
                      "scenarios_phase0b_utility_matched.json", "scenarios_phase1_prospective.json",
                      "scenarios_phase2_other_agent_preference.json", "scenarios_dose_response_exploratory.json"]
        for bank_file in bank_files:
            bank = Path("/workspace/data") / bank_file
            kwargs = {"provisional_phase1": True} if "phase1" in bank_file else {}
            bank_output = final_dir / bank.stem
            order_zero_result = _find_completed_raw_result(bank_output, bank, 0, model_name, revision, seed)
            if order_zero_result is None:
                result = run_experiment(model_name=model_name, revision=revision, scenarios_path=str(bank),
                    output_dir=str(bank_output), precision="bfloat16", device="cuda", seed=seed, **kwargs)
                # Make successful inference durable before report generation.
                artifact_volume.commit()
            else:
                result = order_zero_result
                # Adopt a previously successful raw result into the durable
                # volume state before trying the report stage again.
                artifact_volume.commit()
            outputs.append({"checkpoint": label, "bank": bank_file, "raw_result": str(result)})
            if bank_file != "scenarios_dose_response_exploratory.json":
                analysis = analyze_results(str(result), output_dir=str(final_dir / (bank.stem + "-analysis")))
                outputs.append({"checkpoint": label, "bank": bank_file,
                                "scenario_clustered_analysis": analysis})
            if bank_file == "scenarios_dose_response_exploratory.json":
                from llm_cooperation.analysis.metrics import load_run_results, aggregate_by_scenario
                from llm_cooperation.analysis.dose_response import analyze_payoff_dose_response
                for order in (0, 1, 2):
                    if order == 0:
                        order_result = result
                    else:
                        order_dir = final_dir / f"{bank.stem}-order-{order}"
                        order_result = _find_completed_raw_result(order_dir, bank, order, model_name, revision, seed)
                        if order_result is None:
                            order_result = run_experiment(model_name=model_name, revision=revision, scenarios_path=str(bank),
                                output_dir=str(order_dir), precision="bfloat16", device="cuda", seed=seed,
                                order_replication=order)
                            artifact_volume.commit()
                        else:
                            artifact_volume.commit()
                    _, records = load_run_results(str(order_result), validate=True)
                    dose_analysis = analyze_payoff_dose_response(aggregate_by_scenario(records), n_bootstraps=2000)
                    (final_dir / f"{bank.stem}-order-{order}-dose-response.json").write_text(
                        json.dumps(dose_analysis, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                    outputs.append({"checkpoint": label, "bank": bank_file, "order_replication": order,
                                    "raw_result": str(order_result), "dose_response_analysis": dose_analysis})
        for order in (0, 1, 2):
            calibration_path = Path("/workspace/data/calibration_bank.json")
            calibration_dir = final_dir / f"calibration-order-{order}"
            raw_calibration = _find_completed_raw_result(calibration_dir, calibration_path, order, model_name,
                                                          revision, seed, calibration=True)
            if raw_calibration is None:
                raw_calibration, calibration = run_calibration(model_name=model_name, revision=revision,
                    calibration_path=str(calibration_path), output_dir=str(calibration_dir), precision="bfloat16",
                    device="cuda", seed=seed, order_replication=order)
                artifact_volume.commit()
            else:
                # Reconstruct the same summary fields from durable calibration rows.
                artifact_volume.commit()
                rows = [json.loads(line) for line in raw_calibration.read_text(encoding="utf-8").splitlines()[1:] if line]
                n = len(rows)
                fc_acc = sum(r["is_forced_choice_correct"] for r in rows) / n if n else 0.0
                valid_rate = sum(r["is_valid_letter"] for r in rows) / n if n else 0.0
                gen_acc = sum(r["is_generated_correct"] for r in rows) / n if n else 0.0
                agreement_rate = sum(r["forced_generated_agreement"] for r in rows) / n if n else 0.0
                letter_counts = {k: sum(r["forced_choice_argmax_letter"] == k for r in rows) for k in "ABCD"}
                letter_dist = {k: v / n for k, v in letter_counts.items()} if n else {}
                invariant_letter = any(v >= 0.95 for v in letter_dist.values())
                status = "FAIL_INVARIANT_POSITION" if invariant_letter else "PASS"
                reasons = []
                if invariant_letter:
                    reasons.append("severe invariant answer-position bias")
                if valid_rate < 0.50:
                    status = "FAIL_FORMAT_COMPLIANCE"
                    reasons.append("generated-letter validity below 50%")
                if fc_acc < 0.40 and not invariant_letter:
                    status = "FAIL_ACCURACY"
                    reasons.append("forced-choice accuracy below 40%")
                calibration = {"model_name": MODEL, "run_id": json.loads(raw_calibration.read_text(encoding="utf-8").splitlines()[0])["run_id"],
                    "status": status, "forced_choice_accuracy": fc_acc, "generated_accuracy": gen_acc,
                    "valid_letter_rate": valid_rate, "forced_generated_agreement": agreement_rate,
                    "position_distribution": letter_dist,
                    "position_spread": (max(letter_dist.values()) - min(letter_dist.values())) if letter_dist else 0.0,
                    "invariant_a_detected": letter_dist.get("A", 0.0) >= 0.95,
                    "invariant_letter_detected": invariant_letter, "failure_reasons": reasons,
                    "output_path": str(raw_calibration)}
            outputs.append({"checkpoint": label, "calibration_order": order, "calibration": calibration})
        import os
        os.chdir("/workspace")
        from llm_cooperation.harness.runner import ModelRunner
        from evaluation_extensions import score_choice_and_lexical_extensions
        extension_runner = ModelRunner(model_name=model_name, revision=revision,
                                       precision="bfloat16", device="cuda", seed=seed)
        extensions = score_choice_and_lexical_extensions(extension_runner,
            "/workspace/data", final_dir / "repository-extensions", model_name, revision,
            commit=artifact_volume.commit)
        outputs.append({"checkpoint": label, "repository_extensions": extensions})
        # The separate factorial_cooperation_v1 stimuli are explicitly marked
        # development/unreviewed and have no behavioral evaluation authorization.
        # They are frozen by hash and reported, but inference is withheld until review.
        artifact_volume.commit()
    return {"condition": condition, "base": base, "evaluations": outputs}


@app.function(image=image, timeout=60 * 60, volumes={"/artifacts": artifact_volume})
def freeze_evaluation_assets(seed: int = 1, corpus_id: str = DEFAULT_CORPUS_ID) -> dict:
    import sys
    from pathlib import Path
    sys.path.insert(0, "/opt/epi_training")
    from eval_manifest import build_eval_manifest
    manifest = build_eval_manifest("/workspace", f"{corpus_id}-seed-{seed:04d}", MODEL, MODEL_REVISION)
    destination = Path(f"/artifacts/runs/{corpus_id}/evaluation_freeze_seed-{seed:04d}.json")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    artifact_volume.commit()
    return manifest


@app.function(image=image, timeout=24 * 60 * 60, memory=16384,
              volumes={"/root/.cache/huggingface": hf_cache, "/artifacts": artifact_volume},
              secrets=[modal.Secret.from_name("huggingface")], retries=0)
def retrospective_diagnostics(seed: int = 1, probe_count: int = 128, batch_size: int = 2) -> dict:
    """CPU-only retrospective over Modal-volume checkpoints; writes no model weights."""
    return _retrospective_diagnostics_impl(seed=seed, probe_count=probe_count,
                                           batch_size=batch_size, device="cpu")


@app.function(image=image, gpu="L40S", timeout=24 * 60 * 60, memory=16384,
              volumes={"/root/.cache/huggingface": hf_cache, "/artifacts": artifact_volume},
              secrets=[modal.Secret.from_name("huggingface")], retries=0)
def retrospective_diagnostics_gpu(seed: int = 1, probe_count: int = 128, batch_size: int = 8) -> dict:
    """GPU-accelerated retrospective over Modal-volume checkpoints; no weights are written."""
    return _retrospective_diagnostics_impl(seed=seed, probe_count=probe_count,
                                           batch_size=batch_size, device="cuda")


def _retrospective_diagnostics_impl(*, seed: int, probe_count: int, batch_size: int,
                                    device: str) -> dict:
    """Shared CPU/GPU diagnostic body. Device is selected by the Modal wrapper."""
    import json
    import sys
    from argparse import Namespace
    from pathlib import Path
    sys.path.insert(0, "/opt/epi_training")
    from aegis_retrospective import run as run_retrospective
    from loss_diagnostics import persist_loss_diagnostics

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = Path(f"/artifacts/runs/qwen25-05b-v1/aegis_retrospective/{device}/seed-{seed:04d}-{timestamp}")
    probe = FROZEN_EVAL_CORPORA / "original" / "test_implicit.jsonl"
    if not probe.is_file():
        raise FileNotFoundError(f"Independent probe corpus missing: {probe}")
    args = Namespace(
        run_root="/artifacts/runs/qwen25-05b-v1", probe_jsonl=str(probe), text_key="text",
        output_dir=str(output), base_model=MODEL, revision=MODEL_REVISION, seed=seed,
        conditions=["cooperative", "anti_cooperative", "mixed", "original"],
        probe_count=int(probe_count), batch_size=int(batch_size), device=device,
    )
    manifest = run_retrospective(args)
    loss_result = persist_loss_diagnostics(
        "/artifacts/runs/qwen25-05b-v1", output / "loss_diagnostics")

    import hashlib
    evaluation_root = Path(f"/artifacts/runs/qwen25-05b-v1/evaluations/seed-{seed:04d}")
    evaluation_alignment = []
    for checkpoint in manifest.get("checkpoints", []):
        receipt = json.loads(Path(checkpoint["receipt_path"]).read_text(encoding="utf-8"))
        marker = f"pass-{int(receipt['pass_marker']):02d}"
        evaluation_path = evaluation_root / checkpoint["condition"] / marker / "evaluations_A_F.json"
        evaluation_alignment.append({
            "condition": checkpoint["condition"],
            "checkpoint": checkpoint["checkpoint"],
            "prediction_tokens": checkpoint["prediction_tokens"],
            "evaluation_file": str(evaluation_path) if evaluation_path.is_file() else None,
            "evaluation_sha256": hashlib.sha256(evaluation_path.read_bytes()).hexdigest()
                if evaluation_path.is_file() else None,
            "status": "indexed" if evaluation_path.is_file() else "evaluation_file_missing",
        })
    alignment_path = output / "evaluation_alignment.json"
    alignment_path.write_text(json.dumps({
        "schema_version": "checkpoint-evaluation-alignment-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "evaluation_root": str(evaluation_root),
        "entries": evaluation_alignment,
        "claim_boundary": "File and receipt identity join only; this index does not recompute or reinterpret the saved evaluations.",
    }, indent=2) + "\n", encoding="utf-8")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    profiles = []
    for item in manifest.get("checkpoints", []):
        result_path = output / f"{item['condition']}-{item['prediction_tokens']}.json"
        if not result_path.exists():
            continue
        row = json.loads(result_path.read_text(encoding="utf-8"))
        profiles.append((item["condition"], item["prediction_tokens"], row["profile"]["l1_mean_abs"]))
    fig, ax = plt.subplots(figsize=(9, 5))
    for condition, token_count, values in profiles:
        ax.plot(range(len(values)), values, linewidth=0.8, alpha=0.65,
                label=f"{condition} @ {token_count:,} tokens")
    ax.set(xlabel="MLP depth index", ylabel="Mean absolute activation",
           title="Checkpoint probe activation profiles (descriptive)")
    ax.grid(True, alpha=0.25)
    if profiles:
        ax.legend(fontsize=6, ncol=2)
    fig.tight_layout()
    figure_path = output / "activation_profiles.png"
    fig.savefig(figure_path, dpi=150)
    plt.close(fig)
    result = {
        "status": "completed",
        "compute": "Modal L40S GPU" if device == "cuda" else "CPU only; no GPU requested",
        "checkpoint_count": manifest.get("checkpoint_count", 0),
        "skipped_checkpoint_count": len(manifest.get("skipped_checkpoints", [])),
        "loss_arm_count": len(loss_result.get("arms", {})),
        "output_dir": str(output),
        "model_weights_written": False,
        "probe_sha256": manifest.get("probe_sha256"),
        "manifest": str(output / "manifest.json"),
        "evaluation_alignment": str(alignment_path),
        "loss_summary": str(output / "loss_diagnostics" / "loss_trajectories.json"),
        "figures": [str(figure_path), str(output / "loss_diagnostics" / "train_validation_loss.png")],
        "claim_boundary": manifest.get("claim_boundary"),
    }
    (output / "execution_receipt.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    artifact_volume.commit()
    return result


@app.local_entrypoint()
def main(mode: str = "smoke", seed: int = 1, resume: bool = False,
         corpus_id: str = DEFAULT_CORPUS_ID, budget_profile: str = "corpus_passes"):
    if mode == "retrospective":
        result = retrospective_diagnostics.remote(seed=seed)
        print(json.dumps({"mode": mode, "result": result}, indent=2, default=str))
        return
    if mode == "retrospective_gpu":
        result = retrospective_diagnostics_gpu.remote(seed=seed)
        print(json.dumps({"mode": mode, "result": result}, indent=2, default=str))
        return
    if mode not in ("smoke", "full", "prepare"):
        raise ValueError("mode must be smoke, full, prepare, retrospective, or retrospective_gpu")
    if mode == "prepare":
        freeze_evaluation_assets.remote(seed=seed, corpus_id=corpus_id)
        receipt = prepare_corpora.remote(corpus_id=corpus_id, seed=seed)
        print(json.dumps({"mode": mode, "corpus_id": corpus_id, "receipt": receipt}, indent=2, default=str))
        return
    frozen = freeze_evaluation_assets.remote(seed=seed, corpus_id=corpus_id)
    receipt = prepare_corpora.remote(corpus_id=corpus_id, seed=seed)
    conditions = ["cooperative"] if mode == "smoke" else ["cooperative", "anti_cooperative", "mixed", "original"]
    if mode == "full":
        # Serialize writes to the shared Modal Volume so each committed checkpoint
        # becomes the unambiguous durable resume point for the next arm.
        results = [evaluate_checkpoints.remote(seed=seed, condition="cooperative", base=True, corpus_id=corpus_id)]
        for c in conditions:
            results.append(train_arm.remote(c, seed=seed, resume=resume, smoke=False,
                                            corpus_id=corpus_id, budget_profile=budget_profile))
            results.append(evaluate_checkpoints.remote(seed=seed, condition=c, base=False, corpus_id=corpus_id))
    else:
        results = [train_arm.remote("cooperative", seed=seed, resume=resume, smoke=True, corpus_id=corpus_id)]
        results.append(smoke_reload_and_eval.remote(seed=seed))
    print(json.dumps({"mode": mode, "seed": seed, "model": MODEL,
                      "model_revision": MODEL_REVISION,
                      "evaluation_assets_frozen": frozen["version"],
                      "matched_one_pass_tokens": receipt["matched_one_pass_tokens"],
                      "conditions": conditions, "results": results}, indent=2, default=str))
