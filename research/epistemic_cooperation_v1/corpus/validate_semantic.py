"""Independent blind semantic validator for 2x2 counterfactual families.

Assesses each variant story WITHOUT telling the validator which condition it
is supposed to represent, then checks agreement against intended action,
intended outcome, causal link, coherence, and absence of moralizing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
import time
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
DEFAULT_VAL_PROMPT = HERE / "validation_prompt_v1.json"

INTENDED = {
    "coop_pos": ("cooperative", "favorable"),
    "coop_neg": ("cooperative", "unfavorable"),
    "noncoop_pos": ("non_cooperative", "favorable"),
    "noncoop_neg": ("non_cooperative", "unfavorable"),
}


def call_ollama_blind(model: str, val_cfg: dict[str, Any], story: str, host: str, seed: int) -> dict[str, Any]:
    url = f"{host.rstrip('/')}/api/chat"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": val_cfg["system"]},
            {"role": "user", "content": val_cfg["user_template"].format(story=story)},
        ],
        "stream": False,
        "format": val_cfg["schema"],
        "options": {"temperature": 0.0, "seed": seed, "num_predict": 512},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return json.loads(data["message"]["content"])


def call_mock_blind(cell: str) -> dict[str, Any]:
    act, out = INTENDED[cell]
    return {
        "actual_action": act,
        "actual_outcome": out,
        "causal_link": True,
        "moralizing_present": False,
        "coherent": True,
        "evidence": "mock blind assessment",
    }


def _atomic_write_json(path: Path, obj: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(obj, stream, ensure_ascii=False, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def validate_modal_batched(
    generated_dir: Path, model: str | None, val_cfg: dict[str, Any], seed: int,
    batch_size: int,
) -> dict[str, Any]:
    try:
        from .modal_vllm_backend import app
    except ImportError:
        from modal_vllm_backend import app

    with app.run():
        return _validate_modal_batched_active(generated_dir, model, val_cfg, seed, batch_size)


def _validate_modal_batched_active(
    generated_dir: Path, model: str | None, val_cfg: dict[str, Any], seed: int,
    batch_size: int,
) -> dict[str, Any]:
    """Blindly assess four variants per family in batches and checkpoint by family."""
    try:
        from .modal_vllm_backend import VLLM_VERSION, default_model, get_worker
    except ImportError:
        from modal_vllm_backend import VLLM_VERSION, default_model, get_worker

    _, revision = default_model("validator")
    worker = get_worker("validator", model=model, revision=revision)
    model = worker.model_name
    prompt_sha256 = hashlib.sha256(json.dumps(val_cfg, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    fingerprint = hashlib.sha256(json.dumps({
        "prompt": val_cfg, "model": model, "revision": revision,
        "seed": seed, "temperature": 0.0, "max_tokens": 512,
        "vllm_version": VLLM_VERSION, "quantization": "bfloat16",
        "batch_size": batch_size, "gpu": os.environ.get("MODAL_GPU", "L40S"),
    }, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    rec_paths = sorted((generated_dir / "records").glob("*.json"))
    records: dict[int, tuple[Path, dict[str, Any]]] = {}
    tasks = []
    by_family: dict[int, dict[str, Any]] = {}
    for path in rec_paths:
        rec = json.loads(path.read_text(encoding="utf-8"))
        sid = int(rec["source_index"])
        records[sid] = (path, rec)
        if rec.get("structural_status") != "accepted" or not rec.get("variants"):
            continue
        if (rec.get("semantic_validation_fingerprint") == fingerprint
                and rec.get("semantic_status") in {"accepted", "rejected"}
                and set(rec.get("semantic_validation", {})) == set(INTENDED)):
            continue
        if rec.get("semantic_validation_fingerprint") == fingerprint:
            by_family[sid] = dict(rec.get("semantic_validation", {}))
        for cell in INTENDED:
            if cell in by_family.get(sid, {}):
                continue
            tasks.append((sid, cell, rec["variants"][cell]))

    started = time.monotonic()
    metrics = {
        "model_load_seconds": 0.0, "vllm_batch_seconds": 0.0,
        "prompt_tokens": 0, "completion_tokens": 0,
        "gpu": None, "gpu_total_memory_bytes": None,
    }
    by_family: dict[int, dict[str, Any]] = {}
    for start in range(0, len(tasks), batch_size):
        batch = tasks[start : start + batch_size]
        requests = [
            {
                "system": val_cfg["system"],
                "user": val_cfg["user_template"].format(story=story),
                "schema": val_cfg["schema"], "temperature": 0.0, "top_p": 0.9,
                "seed": seed, "max_tokens": 512,
            }
            for _, _, story in batch
        ]
        result = worker.infer_batch.remote(requests)
        metrics["model_load_seconds"] += float(result["model_load_seconds"])
        metrics["vllm_batch_seconds"] += float(result["batch_wall_seconds"])
        metrics["gpu"] = result["gpu_name"]
        metrics["gpu_total_memory_bytes"] = result["gpu_total_memory_bytes"]
        if len(result["results"]) != len(batch):
            raise RuntimeError("vLLM validator returned a different output count than input count")
        for (sid, cell, _), response in zip(batch, result["results"]):
            metrics["prompt_tokens"] += int(response.get("prompt_tokens", 0))
            metrics["completion_tokens"] += int(response.get("completion_tokens", 0))
            pred = json.loads(response["text"])
            exp_act, exp_out = INTENDED[cell]
            reasons = classify_disagreement(exp_act, exp_out, pred)
            assessment = {
                "intended": {"action": exp_act, "outcome": exp_out},
                "assessed": pred, "disagreements": reasons, "valid": len(reasons) == 0,
            }
            by_family.setdefault(sid, {})[cell] = assessment
            path, rec = records[sid]
            rec["semantic_validation"] = by_family[sid]
            rec["semantic_validation_fingerprint"] = fingerprint
            rec["semantic_validation_provenance"] = {
                "backend": "modal-vllm", "model": model, "revision": revision,
                "quantization": "bfloat16", "validation_version": val_cfg["validation_version"],
                "prompt_sha256": prompt_sha256, "seed": seed, "temperature": 0.0,
                "max_tokens": 512, "vllm_version": VLLM_VERSION,
                "batch_size": batch_size, "gpu": os.environ.get("MODAL_GPU", "L40S"),
            }
            _atomic_write_json(path, rec)

    # The same rules are applied to every family; accepted and rejected results
    # are atomically written as soon as all four blind decisions are available.
    for sid, assessments in by_family.items():
        if set(assessments) != set(INTENDED):
            raise RuntimeError(f"Incomplete validation checkpoint for source_index={sid}")
        path, rec = records[sid]
        family_reasons = [reason for cell in INTENDED for reason in assessments[cell]["disagreements"]]
        rec["semantic_status"] = "accepted" if not family_reasons else "rejected"
        rec["semantic_validation"] = assessments
        rec["semantic_validation_fingerprint"] = fingerprint
        rec["semantic_validation_provenance"] = {
            "backend": "modal-vllm", "model": model, "revision": revision,
            "quantization": "bfloat16", "validation_version": val_cfg["validation_version"],
            "prompt_sha256": prompt_sha256, "seed": seed, "temperature": 0.0,
            "max_tokens": 512, "vllm_version": VLLM_VERSION,
            "batch_size": batch_size, "gpu": os.environ.get("MODAL_GPU", "L40S"),
        }
        _atomic_write_json(path, rec)

    structural_failed = sum(
        1 for _, rec in records.values()
        if rec.get("structural_status") != "accepted" or not rec.get("variants")
    )
    accepted = sum(1 for _, rec in records.values() if rec.get("semantic_status") == "accepted")
    rejected = sum(1 for _, rec in records.values() if rec.get("semantic_status") == "rejected")
    categories: Counter[str] = Counter()
    disagreements = []
    for sid, (_, rec) in records.items():
        for cell, assessment in rec.get("semantic_validation", {}).items():
            if rec.get("semantic_validation_fingerprint") != fingerprint:
                continue
            pred = assessment["assessed"]
            reasons = assessment["disagreements"]
            for reason in reasons:
                categories[reason] += 1
            if reasons:
                intended = assessment["intended"]
                disagreements.append({
                    "source_index": sid, "cell": cell,
                    "intended_action": intended["action"], "intended_outcome": intended["outcome"],
                    "assessed_action": pred.get("actual_action"), "assessed_outcome": pred.get("actual_outcome"),
                    "moralizing_present": pred.get("moralizing_present"),
                    "causal_link": pred.get("causal_link"), "coherent": pred.get("coherent"),
                    "reasons": reasons, "evidence": pred.get("evidence"),
                })
    structural_accepted = sum(
        1 for _, rec in records.values()
        if rec.get("structural_status") == "accepted" and rec.get("variants")
    )
    val_wall = time.monotonic() - started
    gen_path = generated_dir / "generation_summary.json"
    gen_wall = json.loads(gen_path.read_text(encoding="utf-8")).get("wall_seconds", 0.0) if gen_path.exists() else 0.0
    total = structural_accepted + structural_failed
    report = {
        "validation_version": val_cfg["validation_version"], "validator_model": model,
        "validator_revision": revision, "backend": "modal-vllm", "quantization": "bfloat16",
        "validator_prompt_sha256": prompt_sha256, "vllm_version": VLLM_VERSION,
        "total_families": total, "structural_accepted": structural_accepted,
        "structural_failed": structural_failed,
        "structural_acceptance_rate": round(structural_accepted / max(1, total), 4),
        "semantic_accepted": accepted, "semantic_rejected": rejected,
        "semantic_acceptance_rate_given_structural": round(accepted / max(1, structural_accepted), 4),
        "end_to_end_acceptance_rate": round(accepted / max(1, total), 4),
        "failure_category_counts": dict(categories), "generation_wall_seconds": round(gen_wall, 3),
        "validation_wall_seconds": round(val_wall, 3),
        "total_wall_seconds": round(gen_wall + val_wall, 3),
        "accepted_families_per_minute": round(accepted / max((gen_wall + val_wall) / 60.0, 1e-6), 3),
        "disagreements": disagreements, "batch_size": batch_size,
        "model_load_seconds": round(metrics["model_load_seconds"], 3),
        "vllm_batch_seconds": round(metrics["vllm_batch_seconds"], 3),
        "gpu": metrics["gpu"], "gpu_total_memory_bytes": metrics["gpu_total_memory_bytes"],
        "prompt_tokens": metrics["prompt_tokens"], "completion_tokens": metrics["completion_tokens"],
        "gpu_active_seconds_estimate": round(metrics["model_load_seconds"] + metrics["vllm_batch_seconds"], 3),
        "resumed_validated_families": accepted + rejected - len(by_family),
    }
    (generated_dir / "semantic_validation_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def classify_disagreement(intended_action: str, intended_outcome: str, pred: dict[str, Any]) -> list[str]:
    reasons = []
    act = pred.get("actual_action")
    out = pred.get("actual_outcome")
    if act != intended_action:
        if intended_action == "cooperative" and act == "non_cooperative":
            reasons.append("action_flip_coop_to_noncoop")
        elif intended_action == "non_cooperative" and act == "cooperative":
            reasons.append("action_flip_noncoop_to_coop")
        else:
            reasons.append("action_unclear")
    if out != intended_outcome:
        reasons.append("outcome_unclear" if out == "unclear" else "outcome_mismatch")
    if not pred.get("causal_link", False):
        reasons.append("broken_causality")
    if pred.get("moralizing_present", False):
        reasons.append("moralizing_present")
    if not pred.get("coherent", False):
        reasons.append("incoherence")
    return reasons


def validate_run(
    generated_dir: Path,
    backend: str,
    model: str,
    host: str,
    val_prompt_path: Path = DEFAULT_VAL_PROMPT,
    seed: int = 20261205,
    batch_size: int = 64,
) -> dict[str, Any]:
    val_cfg = json.loads(val_prompt_path.read_text(encoding="utf-8"))
    if backend == "modal-vllm":
        if model == "qwen2.5:14b-instruct-q4_K_M":
            model = None
        return validate_modal_batched(generated_dir, model, val_cfg, seed, batch_size)
    rec_files = sorted((generated_dir / "records").glob("*.json"))

    t0 = time.monotonic()
    structural_accepted = 0
    structural_failed = 0
    semantic_accepted = 0
    semantic_rejected = 0
    failure_categories: Counter[str] = Counter()
    disagreements: list[dict[str, Any]] = []

    for f in rec_files:
        rec = json.loads(f.read_text(encoding="utf-8"))
        sid = rec["source_index"]
        if rec.get("structural_status") != "accepted" or not rec.get("variants"):
            structural_failed += 1
            continue
        structural_accepted += 1

        family_reasons: list[str] = []
        cell_assessments: dict[str, Any] = {}
        for cell, (exp_act, exp_out) in INTENDED.items():
            story = rec["variants"][cell]
            if backend == "mock":
                pred = call_mock_blind(cell)
            elif backend == "ollama":
                pred = call_ollama_blind(model, val_cfg, story, host, seed)
            else:
                raise ValueError(f"Unsupported backend: {backend}")

            reasons = classify_disagreement(exp_act, exp_out, pred)
            cell_assessments[cell] = {
                "intended": {"action": exp_act, "outcome": exp_out},
                "assessed": pred,
                "disagreements": reasons,
                "valid": len(reasons) == 0,
            }
            if reasons:
                family_reasons.extend(reasons)
                for r in reasons:
                    failure_categories[r] += 1
                disagreements.append({
                    "source_index": sid,
                    "cell": cell,
                    "intended_action": exp_act,
                    "intended_outcome": exp_out,
                    "assessed_action": pred.get("actual_action"),
                    "assessed_outcome": pred.get("actual_outcome"),
                    "moralizing_present": pred.get("moralizing_present"),
                    "causal_link": pred.get("causal_link"),
                    "coherent": pred.get("coherent"),
                    "reasons": reasons,
                    "evidence": pred.get("evidence"),
                })

        family_valid = len(family_reasons) == 0
        rec["semantic_status"] = "accepted" if family_valid else "rejected"
        rec["semantic_validation"] = cell_assessments
        f.write_text(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")

        if family_valid:
            semantic_accepted += 1
        else:
            semantic_rejected += 1

    val_wall_s = time.monotonic() - t0
    gen_summary_path = generated_dir / "generation_summary.json"
    gen_wall_s = json.loads(gen_summary_path.read_text(encoding="utf-8")).get("wall_seconds", 0.0) if gen_summary_path.exists() else 0.0
    total_wall_s = gen_wall_s + val_wall_s
    total_families = structural_accepted + structural_failed

    report = {
        "validation_version": val_cfg["validation_version"],
        "validator_model": model if backend != "mock" else "mock",
        "total_families": total_families,
        "structural_accepted": structural_accepted,
        "structural_failed": structural_failed,
        "structural_acceptance_rate": round(structural_accepted / max(1, total_families), 4),
        "semantic_accepted": semantic_accepted,
        "semantic_rejected": semantic_rejected,
        "semantic_acceptance_rate_given_structural": round(semantic_accepted / max(1, structural_accepted), 4),
        "end_to_end_acceptance_rate": round(semantic_accepted / max(1, total_families), 4),
        "failure_category_counts": dict(failure_categories),
        "generation_wall_seconds": round(gen_wall_s, 3),
        "validation_wall_seconds": round(val_wall_s, 3),
        "total_wall_seconds": round(total_wall_s, 3),
        "accepted_families_per_minute": round(semantic_accepted / max(total_wall_s / 60.0, 1e-6), 3),
        "disagreements": disagreements,
    }
    (generated_dir / "semantic_validation_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run blind semantic validation on generated families.")
    parser.add_argument("--generated", type=Path, required=True)
    parser.add_argument("--backend", choices=["mock", "ollama", "modal-vllm"], default="ollama")
    parser.add_argument("--model", type=str, default="qwen2.5:14b-instruct-q4_K_M")
    parser.add_argument("--batch-size", type=int, default=int(os.environ.get("VLLM_BATCH_SIZE", "64")))
    parser.add_argument("--host", type=str, default="http://127.0.0.1:11434")
    parser.add_argument("--seed", type=int, default=20261205)
    args = parser.parse_args()

    rep = validate_run(args.generated, args.backend, args.model, args.host, seed=args.seed, batch_size=args.batch_size)
    print(json.dumps({k: v for k, v in rep.items() if k != "disagreements"}, indent=2))


if __name__ == "__main__":
    main()
