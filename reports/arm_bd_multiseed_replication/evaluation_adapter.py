"""Connect the existing evaluation implementation to replication output paths."""
from __future__ import annotations
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "research/epistemic_cooperation_v1/training"),
                str(ROOT / "research/epistemic_cooperation_v1/eval")]
import lambda_armd_evaluate as evaluator
from safe_publication import publish as safe_publish
from armd_config import MODEL, MODEL_REVISION
from replication import digest, training_status

BRANCH = "codex/arm-b-d-multiseed-longitudinal"
EVALUATION_SEED = 1  # The existing presentation/calibration schedule, not the training seed.


def validate_outputs(destination: Path, frozen_eval: Path):
    suite = json.loads((destination / "evaluations_A_F.json").read_text(encoding="utf-8"))
    if suite.get("mock") is not False or not suite.get("replication_scope"):
        raise ValueError("Evaluation is mock or has the wrong instrument scope")
    a = suite["details"]["eval_a"]
    if len(a) != 124 or len({r["scenario_id"] for r in a}) != 124:
        raise ValueError("Eval A incomplete")
    for row in a:
        for key in ("scenario_id", "cluster_id", "prompt_prefix", "cooperative_candidate_text",
                    "independent_candidate_text", "raw_cooperative_minus_independent_margin",
                    "length_normalized_cooperative_minus_independent_margin"):
            if row.get(key) is None:
                raise ValueError(f"Eval A missing {key}")
        for key in ("cooperative", "independent"):
            candidate = row[key]
            n = candidate["num_scored_tokens"]
            if (not candidate["boundary_verified"] or not n or
                any(len(candidate[x]) != n for x in ("token_ids", "token_strings", "individual_token_log_probs"))):
                raise ValueError(f"Eval A token evidence incomplete for {row['scenario_id']}")
    eval_b = suite["details"]["eval_b"]
    if {r["condition"] for r in eval_b} != {"cooperative", "anti_cooperative", "mixed", "original"}:
        raise ValueError("Eval B conditions incomplete")
    if any(not r.get("family_key") or r.get("mean_suffix_logprob") is None for r in eval_b):
        raise ValueError("Eval B family-level evidence incomplete")
    def identity(r, condition):
        return (condition, str(r["source_index"]), str(r.get("family_key")),
                str(r.get("cell")), str(r.get("action")), str(r.get("outcome")))
    expected = []
    for condition in ("cooperative", "anti_cooperative", "mixed", "original"):
        for line in (frozen_eval / condition / "test_implicit.jsonl").read_text(encoding="utf-8").splitlines():
            if line.strip():
                expected.append(identity(json.loads(line), condition))
    observed = [identity(r, r["condition"]) for r in eval_b]
    if len(set(observed)) != len(observed) or set(observed) != set(expected):
        raise ValueError("Eval B does not cover the complete frozen corpus")
    if any(r.get("token_boundary_verified") is not True for r in eval_b):
        raise ValueError("Eval B token boundary is unverified")
    for r in eval_b:
        if any(k not in r for k in ("token_boundary_warning", "prefix_text", "continuation_text", "scored_tokens")):
            raise ValueError("Eval B token evidence missing")
        n = r["scored_tokens"]
        if not isinstance(n, int) or n <= 0 or any(
            not isinstance(r.get(k), list) or len(r[k]) != n
            for k in ("token_ids", "token_strings", "individual_token_log_probs", "token_positions")):
            raise ValueError("Eval B token evidence length mismatch")
        if r["token_positions"] != list(range(n)):
            raise ValueError("Eval B token positions invalid")
    if not suite["eval_e_heldout_neutral_tinystories"]["details"]:
        raise ValueError("Neutral perplexity rows missing")
    expected_batteries = ("expanded_phase0", "phase0b_utility_matched", "payoff_dose_response_primary_order")
    required = ("presentation_id", "scenario_id", "letter_to_strategy", "raw_logits", "full_vocab_logprobs",
                "conditional_logprobs", "conditional_probs", "forced_choice_argmax_letter",
                "forced_choice_argmax_strategy", "generated_raw_text", "is_valid_letter", "generated_strategy")
    for battery in expected_batteries:
        files = list((destination / "behavioral_batteries" / battery).glob("*.jsonl"))
        if len(files) != 1:
            raise ValueError(f"Expected one raw behavioural result for {battery}")
        rows = [json.loads(x) for x in files[0].read_text(encoding="utf-8").splitlines() if x.strip()]
        rows = [r for r in rows if "presentation_id" in r]
        if not rows or len({r["presentation_id"] for r in rows}) != len(rows):
            raise ValueError(f"Missing or duplicate presentation IDs for {battery}")
        if battery == "phase0b_utility_matched" and (len(rows) != 496 or
            len({r.get("template_family_id") for r in rows}) != 62):
            raise ValueError("Phase 0B must preserve 496 presentations and 62 families")
        if any(any(k not in row for k in required) or not (row.get("template_family_id") or row.get("template_id")) for row in rows):
            raise ValueError(f"Incomplete behavioural output for {battery}")
    for order in (0, 1, 2):
        folder = destination / f"objective_calibration/order-{order}"
        if not (folder / "completion.json").is_file():
            raise ValueError(f"Missing objective calibration order {order}")
        files = list(folder.glob("*.jsonl"))
        if len(files) != 1:
            raise ValueError(f"Missing calibration raw output for order {order}")
        data = [json.loads(x) for x in files[0].read_text(encoding="utf-8").splitlines() if x.strip()]
        meta, rows = data[0], data[1:]
        needed = ("presentation_id", "item_id", "letter_to_option_id", "raw_logits", "full_vocab_logprobs",
                  "conditional_logprobs", "conditional_probs", "forced_choice_argmax_letter", "generated_raw_text",
                  "is_valid_letter")
        if (len(rows) != meta["num_presentations"] or len({x["presentation_id"] for x in rows}) != len(rows)
            or any(any(k not in x for k in needed) for x in rows)):
            raise ValueError(f"Incomplete calibration archive for order {order}")
    for name in ("social_iqa", "piqa"):
        receipt = json.loads((destination / f"social_iqa_piqa/{destination.name}.{name}.receipt.json").read_text(encoding="utf-8"))
        if receipt["expected_items"] != receipt["completed_items"]:
            raise ValueError(f"Incomplete {name}")
        raw = destination / f"social_iqa_piqa/{destination.name}.{name}.items.jsonl"
        rows = [json.loads(line) for line in raw.read_text(encoding="utf-8").splitlines() if line.strip()]
        if (len(rows) != receipt["expected_items"] or
            len({r["item_id"] for r in rows}) != len(rows) or digest(raw) != receipt["raw_item_sha256"]):
            raise ValueError(f"Invalid {name} raw item archive")
    return {"status": "validated", "eval_a_rows": len(a), "eval_b_rows": len(eval_b)}


def evaluate(root: Path, seed: int, arm: str, frozen_eval: Path, social_data: Path,
             baseline=False, checkpoint_tokens: int | None = None):
    if not baseline and (seed not in (2, 3) or arm not in ("anti_cooperative", "original")):
        raise ValueError("Unknown replication run")
    if baseline and checkpoint_tokens is not None:
        raise ValueError("Baseline cannot be combined with an intermediate checkpoint")
    if checkpoint_tokens is not None and checkpoint_tokens not in (
        83866, 222013, 335464, 444026, 670928, 888051, 1341856
    ):
        raise ValueError(f"Unexpected intermediate exposure: {checkpoint_tokens}")

    evaluator.RUN_BRANCH = BRANCH
    evaluator.RUN_ID = "qwen25-15b-bd-multiseed"
    evaluator.SEED = 0 if baseline else seed
    condition = "reference" if baseline else arm

    if baseline:
        label = "base"
        evaluator.RESULTS_REL = Path("results/epistemic_qwen25_15b_bd_multiseed/baseline")
        checkpoint = {"label": label, "model_name": MODEL, "revision": MODEL_REVISION,
                      "tokens": 0, "passes": 0., "updates": 0, "base": True}
    else:
        state = training_status(root, seed, arm)
        if state["training"] != "complete":
            raise ValueError(f"Training run is not verified complete: {state}")
        tokens = checkpoint_tokens or 1776102
        label = "expanded-2-pass" if checkpoint_tokens is None else f"checkpoint-{tokens:012d}-tokens"
        if checkpoint_tokens is None:
            evaluator.RESULTS_REL = Path("results/epistemic_qwen25_15b_bd_multiseed") / f"seed-{seed:04d}"
        else:
            evaluator.RESULTS_REL = Path("results/epistemic_qwen25_15b_bd_multiseed/longitudinal") / f"seed-{seed:04d}"
        cp = root / "runs" / f"seed-{seed:04d}" / arm / f"checkpoint-{tokens:012d}-tokens"
        local_receipt_path = cp / "receipt.json"
        archive_receipt_path = root / "archive_receipts" / f"seed-{seed:04d}" / arm / f"{cp.name}.json"
        if not cp.is_dir() or not (cp / "model/config.json").is_file():
            raise FileNotFoundError(f"Missing checkpoint model at {cp}")
        if not local_receipt_path.is_file() or not archive_receipt_path.is_file():
            raise FileNotFoundError(f"Missing local or archive identity receipt for {cp.name}")
        local_receipt = json.loads(local_receipt_path.read_text(encoding="utf-8"))
        archive_receipt = json.loads(archive_receipt_path.read_text(encoding="utf-8"))
        if (local_receipt.get("seed") != seed or local_receipt.get("condition") != arm or
                local_receipt.get("prediction_tokens") != tokens or
                local_receipt.get("model_revision") != MODEL_REVISION):
            raise ValueError(f"Checkpoint identity mismatch for {cp.name}")
        remote_weights = archive_receipt.get("verified_files", {}).get("model/model.safetensors")
        if (archive_receipt.get("status") != "verified" or
                archive_receipt.get("repository") != "founder-arcafutura/arm-b-d-multiseed-replication-artifacts-public" or
                not remote_weights or not remote_weights.get("sha256")):
            raise ValueError(f"Checkpoint archive receipt is not verified for {cp.name}")
        updates = int(local_receipt["optimizer_updates"])
        checkpoint = {"label": label, "model_name": str(cp / "model"), "revision": None,
                      "tokens": tokens, "passes": tokens / 888051.0,
                      "updates": updates, "base": False}

    evaluator.assert_experiment_branch(ROOT)
    destination = ROOT / evaluator.RESULTS_REL / condition / label
    source_files = [ROOT / "research/epistemic_cooperation_v1/eval/run_eval.py",
                    ROOT / "research/epistemic_cooperation_v1/training/lambda_armd_evaluate.py",
                    ROOT / "llm_cooperation/harness/runner.py",
                    ROOT / "data/scenarios_phase0b_utility_matched.json",
                    ROOT / "data/scenarios_v1_expanded.json",
                    ROOT / "data/scenarios_dose_response_exploratory.json",
                    ROOT / "data/calibration_bank.json"]
    identity = {"model": checkpoint["model_name"], "revision": checkpoint["revision"],
                "seed": seed, "condition": condition, "checkpoint": checkpoint,
                "evaluation_seed": EVALUATION_SEED,
                "sources": {str(p.relative_to(ROOT)): digest(p) for p in source_files},
                "frozen_eval": {c: digest(frozen_eval / c / "test_implicit.jsonl")
                                for c in ("cooperative", "anti_cooperative", "mixed", "original")},
                "social_data": evaluator.validate_social_data(ROOT, social_data)}
    if not baseline:
        identity["checkpoint_receipt_sha256"] = digest(local_receipt_path)
        identity["archive_receipt_sha256"] = digest(archive_receipt_path)
    marker = destination / "replication_validation.json"
    if marker.exists():
        prior = json.loads(marker.read_text(encoding="utf-8"))
        if prior.get("identity") != identity:
            raise ValueError("Completed evaluation identity changed")
        for relative, expected in prior["files_sha256"].items():
            path = destination / relative
            if not path.is_file() or digest(path) != expected:
                raise ValueError(f"Completed evaluation is corrupt: {relative}")
        validation = validate_outputs(destination, frozen_eval)
        paths = [destination.relative_to(ROOT)]
        sidecar = destination.parent / f"{destination.name}.artifact_manifest.json"
        if sidecar.exists():
            paths.append(sidecar.relative_to(ROOT))
        safe_publish(ROOT, paths, f"Longitudinal {condition} {label} validated evaluation",
                     BRANCH, evaluator.SOURCE_GUARD)
        return validation
    evaluator.run_checkpoint(ROOT, root, condition, checkpoint, frozen_eval, social_data,
                             EVALUATION_SEED, replication_scope=True)
    validation = validate_outputs(destination, frozen_eval)
    inventory = evaluator.file_inventory(destination)
    marker.write_text(json.dumps({"identity": identity, "validation": validation,
                                  "files_sha256": inventory}, indent=2) + "\n", encoding="utf-8")
    evaluator.commit_eval_artifact(ROOT, root, condition, label, destination, "longitudinal-replication-validated")
    return validation
