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

LEGACY_STRUCTURED_OUTPUTS_CONFIG = {
    "backend": "auto",
    "disable_any_whitespace": False,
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
    batch_size: int, max_tokens: int = 1024, max_retries: int = 2,
    reuse_compatible_checkpoints: bool = False,
    reuse_prior_decoding_checkpoints: bool = False,
    target_cells: set[tuple[int, str]] | None = None,
    report_name: str = "semantic_validation_report.json",
) -> dict[str, Any]:
    try:
        from .modal_vllm_backend import app
    except ImportError:
        from modal_vllm_backend import app

    with app.run():
        return _validate_modal_batched_active(
            generated_dir, model, val_cfg, seed, batch_size, max_tokens,
            max_retries, reuse_compatible_checkpoints,
            reuse_prior_decoding_checkpoints, target_cells, report_name,
        )


def _validate_modal_batched_active(
    generated_dir: Path, model: str | None, val_cfg: dict[str, Any], seed: int,
    batch_size: int, max_tokens: int = 1024, max_retries: int = 2,
    reuse_compatible_checkpoints: bool = False,
    reuse_prior_decoding_checkpoints: bool = False,
    target_cells: set[tuple[int, str]] | None = None,
    report_name: str = "semantic_validation_report.json",
) -> dict[str, Any]:
    """Blindly assess four variants per family in batches and checkpoint by family."""
    try:
        from .modal_vllm_backend import VLLM_VERSION, STRUCTURED_OUTPUTS_CONFIG, default_model, get_worker
    except ImportError:
        from modal_vllm_backend import VLLM_VERSION, STRUCTURED_OUTPUTS_CONFIG, default_model, get_worker

    _, revision = default_model("validator")
    worker = get_worker("validator", model=model, revision=revision)
    model = worker.model_name
    prompt_sha256 = hashlib.sha256(json.dumps(val_cfg, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    fingerprint_config = {
        "backend": "modal-vllm", "prompt_sha256": prompt_sha256,
        "validation_version": val_cfg["validation_version"],
        "model": model, "revision": revision, "seed": seed, "temperature": 0.0,
        "max_tokens": max_tokens, "vllm_version": VLLM_VERSION,
        "quantization": "bfloat16", "batch_size": batch_size,
        "gpu": os.environ.get("MODAL_GPU", "L40S"),
        "structured_outputs_config": STRUCTURED_OUTPUTS_CONFIG,
    }
    fingerprint = validator_fingerprint(fingerprint_config)
    rec_paths = sorted((generated_dir / "records").glob("*.json"))
    records: dict[int, tuple[Path, dict[str, Any]]] = {}
    tasks: list[dict[str, Any]] = []
    by_family: dict[int, dict[str, Any]] = {}
    compatible_reuses = 0
    completed_before_run = 0

    # Check every existing assessment before making any remote call. A changed
    # fingerprint is never silently treated as equivalent. The one supported
    # migration is an explicitly authorized output-token allowance increase.
    for path in rec_paths:
        rec = json.loads(path.read_text(encoding="utf-8"))
        sid = int(rec["source_index"])
        records[sid] = (path, rec)
        if rec.get("structural_status") != "accepted" or not rec.get("variants"):
            continue
        assessments = rec.get("semantic_validation", {})
        cell_fingerprints = dict(rec.get("semantic_validation_fingerprints_by_cell", {}))
        legacy_fingerprint = rec.get("semantic_validation_fingerprint")
        provenance_by_cell = rec.get("semantic_validation_provenance_by_cell", {})
        for cell in assessments:
            cell_fingerprints.setdefault(cell, legacy_fingerprint)
        for cell, old_fingerprint in cell_fingerprints.items():
            if cell not in assessments or old_fingerprint == fingerprint:
                continue
            provenance = provenance_by_cell.get(cell) or rec.get("semantic_validation_provenance") or {}
            compatible_token_migration = reuse_compatible_checkpoints and compatible_validator_upgrade(
                provenance, fingerprint_config
            )
            compatible_decoding_migration = reuse_prior_decoding_checkpoints and compatible_validator_decoding_change(
                provenance, fingerprint_config
            )
            if not (compatible_token_migration or compatible_decoding_migration):
                raise ValueError(
                    f"Validation checkpoint fingerprint mismatch for source_index={sid}, cell={cell}. "
                    "Use --reuse-compatible-checkpoints only when reusing same-model assessments "
                    "with a larger output-token allowance, or use a separate output copy to revalidate."
                )
            cell_fingerprints[cell] = old_fingerprint
            compatible_reuses += 1
            if compatible_decoding_migration:
                rec.setdefault("semantic_validation_checkpoint_migrations_by_cell", {})[cell] = {
                    "from": provenance.get("structured_outputs_config", LEGACY_STRUCTURED_OUTPUTS_CONFIG),
                    "to": STRUCTURED_OUTPUTS_CONFIG,
                    "reason": "explicitly reused successful decision after whitespace-control change",
                }
        rec["semantic_validation_fingerprints_by_cell"] = cell_fingerprints
        if assessments:
            by_family[sid] = dict(assessments)
        fully_assessed = set(assessments) == set(INTENDED)
        if fully_assessed and rec.get("semantic_status") in {"accepted", "rejected"}:
            completed_before_run += 1
        else:
            # A stale family result must not survive an incomplete or failed run.
            rec.pop("semantic_status", None)
        for cell in INTENDED:
            if cell in assessments:
                continue
            if target_cells is not None and (sid, cell) not in target_cells:
                continue
            tasks.append({
                "source_index": sid, "cell": cell, "story": rec["variants"][cell],
                "attempt": 0, "request_max_tokens": max_tokens,
            })

    def write_cell_event(sid: int, cell: str, event: dict[str, Any]) -> None:
        path, rec = records[sid]
        per_cell = rec.setdefault("semantic_validation_attempts", {})
        per_cell.setdefault(cell, []).append(event)
        _atomic_write_json(path, rec)

    def write_assessment(
        sid: int, cell: str, pred: dict[str, Any], reasons: list[str], event: dict[str, Any]
    ) -> None:
        path, rec = records[sid]
        rec.setdefault("semantic_validation_attempts", {}).setdefault(cell, []).append(event)
        exp_act, exp_out = INTENDED[cell]
        assessment = {
            "intended": {"action": exp_act, "outcome": exp_out},
            "assessed": pred, "disagreements": reasons, "valid": len(reasons) == 0,
        }
        rec.setdefault("semantic_validation", {})[cell] = assessment
        rec.setdefault("semantic_validation_fingerprints_by_cell", {})[cell] = fingerprint
        rec.setdefault("semantic_validation_provenance_by_cell", {})[cell] = {
            "backend": "modal-vllm", "model": model, "revision": revision,
            "quantization": "bfloat16", "validation_version": val_cfg["validation_version"],
            **fingerprint_config,
        }
        by_family.setdefault(sid, {})[cell] = assessment
        _atomic_write_json(path, rec)

    started = time.monotonic()
    metrics = {
        "model_load_seconds": 0.0, "vllm_batch_seconds": 0.0,
        "prompt_tokens": 0, "completion_tokens": 0,
        "gpu": None, "gpu_total_memory_bytes": None,
        "initial_max_tokens": max_tokens, "retry_batches": 0,
        "inference_request_attempts": 0, "responses_received": 0,
        "response_failure_attempts": 0,
        "retried_cell_attempts": 0, "parsed_responses": 0,
    }
    validator_failures: list[dict[str, Any]] = []
    pending = tasks
    for retry_round in range(max_retries + 1):
        retry_tasks: list[dict[str, Any]] = []
        for start in range(0, len(pending), batch_size):
            batch = pending[start : start + batch_size]
            requests = [
                {
                    "system": val_cfg["system"],
                    "user": val_cfg["user_template"].format(story=item["story"]),
                    "schema": val_cfg["schema"], "temperature": 0.0, "top_p": 0.9,
                    "seed": seed, "max_tokens": item["request_max_tokens"],
                }
                for item in batch
            ]
            if retry_round > 0:
                metrics["retry_batches"] += 1
                metrics["retried_cell_attempts"] += len(batch)
            metrics["inference_request_attempts"] += len(batch)
            try:
                result = worker.infer_batch.remote(requests)
                metrics["model_load_seconds"] += float(result.get("model_load_seconds", 0.0))
                metrics["vllm_batch_seconds"] += float(result.get("batch_wall_seconds", 0.0))
                metrics["gpu"] = result.get("gpu_name")
                metrics["gpu_total_memory_bytes"] = result.get("gpu_total_memory_bytes")
                responses = result.get("results", [])
                if len(responses) != len(batch):
                    raise RuntimeError(f"vLLM returned {len(responses)} outputs for {len(batch)} requests")
                metrics["responses_received"] += len(responses)
            except Exception as exc:
                responses = [{"execution_error": f"{type(exc).__name__}: {exc}"} for _ in batch]

            for item, response in zip(batch, responses):
                sid, cell = item["source_index"], item["cell"]
                attempt_number = item["attempt"] + 1
                if "execution_error" in response:
                    event = {
                        "attempt": attempt_number, "status": "execution_error",
                        "error": response["execution_error"],
                        "requested_max_tokens": item["request_max_tokens"],
                    }
                    write_cell_event(sid, cell, event)
                    failure = {"source_index": sid, "cell": cell, "kind": "execution_error", "error": response["execution_error"]}
                    if retry_round < max_retries:
                        retry_tasks.append({**item, "attempt": attempt_number})
                    else:
                        validator_failures.append(failure)
                    continue

                raw = str(response.get("text", ""))
                metrics["prompt_tokens"] += int(response.get("prompt_tokens", 0))
                metrics["completion_tokens"] += int(response.get("completion_tokens", 0))
                pred, diagnostic = parse_validator_response(raw, response, val_cfg["schema"])
                base_event = {
                    "attempt": attempt_number,
                    "raw_output": raw,
                    "finish_reason": response.get("finish_reason"),
                    "stop_reason": response.get("stop_reason"),
                    "prompt_tokens": response.get("prompt_tokens"),
                    "completion_tokens": response.get("completion_tokens"),
                    "effective_max_tokens": response.get("effective_max_tokens"),
                    "requested_max_tokens": item["request_max_tokens"],
                }
                if diagnostic is None and pred is not None:
                    metrics["parsed_responses"] += 1
                    event = {**base_event, "status": "parsed", "diagnostic": None}
                    exp_act, exp_out = INTENDED[cell]
                    write_assessment(
                        sid, cell, pred, classify_disagreement(exp_act, exp_out, pred), event
                    )
                    continue

                diagnostic = diagnostic or {"kind": "schema_invalid", "detail": "response did not satisfy validator schema"}
                metrics["response_failure_attempts"] += 1
                event = {**base_event, "status": "retryable_output_failure", "diagnostic": diagnostic}
                write_cell_event(sid, cell, event)
                failure = {"source_index": sid, "cell": cell, **diagnostic}
                if retry_round < max_retries:
                    # Retries target only the failed cell and keep its output cap
                    # fixed; the xgrammar whitespace constraint addresses the loop.
                    retry_tasks.append({**item, "attempt": attempt_number})
                else:
                    validator_failures.append(failure)
        if not retry_tasks:
            pending = []
            break
        pending = retry_tasks

    # Finalize all complete checkpointed families, including those restored at
    # startup when no new inference tasks were needed.
    for sid, (path, rec) in records.items():
        if rec.get("structural_status") != "accepted" or not rec.get("variants"):
            continue
        assessments = rec.get("semantic_validation", {})
        if set(assessments) != set(INTENDED):
            rec.pop("semantic_status", None)
            _atomic_write_json(path, rec)
            continue
        reasons = [reason for cell in INTENDED for reason in assessments[cell].get("disagreements", [])]
        rec["semantic_status"] = "accepted" if not reasons else "rejected"
        fingerprints = rec.get("semantic_validation_fingerprints_by_cell", {})
        unique_fingerprints = set(fingerprints.get(cell) for cell in INTENDED)
        rec["semantic_validation_fingerprint"] = next(iter(unique_fingerprints)) if len(unique_fingerprints) == 1 else "mixed"
        _atomic_write_json(path, rec)

    structural_failed = sum(1 for _, rec in records.values() if rec.get("structural_status") != "accepted" or not rec.get("variants"))
    structural_accepted = sum(1 for _, rec in records.values() if rec.get("structural_status") == "accepted" and rec.get("variants"))
    accepted = sum(1 for _, rec in records.values() if rec.get("semantic_status") == "accepted")
    rejected = sum(1 for _, rec in records.values() if rec.get("semantic_status") == "rejected")
    categories: Counter[str] = Counter()
    disagreements = []
    fingerprint_counts: Counter[str] = Counter()
    for sid, (_, rec) in records.items():
        for cell, assessment in rec.get("semantic_validation", {}).items():
            fingerprint_counts[str(rec.get("semantic_validation_fingerprints_by_cell", {}).get(cell, "unknown"))] += 1
            pred = assessment["assessed"]
            reasons = assessment["disagreements"]
            if rec.get("semantic_status") not in {"accepted", "rejected"}:
                continue
            for reason in reasons:
                categories[reason] += 1
            if reasons:
                intended = assessment["intended"]
                disagreements.append({
                    "source_index": sid, "cell": cell,
                    "intended_action": intended["action"], "intended_outcome": intended["outcome"],
                    "assessed_action": pred.get("actual_action"), "assessed_outcome": pred.get("actual_outcome"),
                    "moralizing_present": pred.get("moralizing_present"), "causal_link": pred.get("causal_link"),
                    "coherent": pred.get("coherent"), "reasons": reasons, "evidence": pred.get("evidence"),
                })
    val_wall = time.monotonic() - started
    gen_path = generated_dir / "generation_summary.json"
    gen_wall = json.loads(gen_path.read_text(encoding="utf-8")).get("wall_seconds", 0.0) if gen_path.exists() else 0.0
    total = structural_accepted + structural_failed
    unvalidated = structural_accepted - accepted - rejected
    eligible_cells = structural_accepted * len(INTENDED)
    checkpointed_cells = sum(
        len(rec.get("semantic_validation", {}))
        for _, rec in records.values()
        if rec.get("structural_status") == "accepted" and rec.get("variants")
    )
    attempt_event_counts: Counter[str] = Counter()
    attempt_diagnostic_counts: Counter[str] = Counter()
    for _, rec in records.values():
        for events in rec.get("semantic_validation_attempts", {}).values():
            for event in events:
                attempt_event_counts[event.get("status", "unknown")] += 1
                if event.get("diagnostic"):
                    attempt_diagnostic_counts[event["diagnostic"].get("kind", "unknown")] += 1
    output_failure_kinds = Counter(item.get("kind", "unknown") for item in validator_failures if item.get("kind") != "execution_error")
    report = {
        "validation_version": val_cfg["validation_version"], "validator_model": model,
        "validator_revision": revision, "backend": "modal-vllm", "quantization": "bfloat16",
        "validator_prompt_sha256": prompt_sha256, "vllm_version": VLLM_VERSION,
        "validation_fingerprint": fingerprint, "validation_fingerprint_counts_by_cell": dict(fingerprint_counts),
        "mixed_validation_fingerprint_families": sum(1 for _, rec in records.values() if rec.get("semantic_validation_fingerprint") == "mixed"),
        "compatible_checkpoint_reuses": compatible_reuses,
        "structured_outputs_config": STRUCTURED_OUTPUTS_CONFIG,
        "validation_scope": "failed-cell-smoke" if target_cells is not None else "all-pending-cells",
        "total_families": total, "structural_accepted": structural_accepted,
        "structural_failed": structural_failed,
        "structural_acceptance_rate": round(structural_accepted / max(1, total), 4),
        "semantic_accepted": accepted, "semantic_rejected": rejected,
        "semantic_unvalidated": unvalidated,
        "eligible_validation_cells": eligible_cells,
        "scheduled_validation_cells": len(tasks),
        "checkpointed_assessment_cells": checkpointed_cells,
        "remaining_unassessed_cells": max(0, eligible_cells - checkpointed_cells),
        "attempt_events_recorded_all_runs": dict(attempt_event_counts),
        "attempt_diagnostic_counts_all_runs": dict(attempt_diagnostic_counts),
        "validation_complete": unvalidated == 0 and not validator_failures,
        "validator_execution_failures": [item for item in validator_failures if item.get("kind") == "execution_error"],
        "validator_output_failures": [item for item in validator_failures if item.get("kind") != "execution_error"],
        "semantic_acceptance_rate_given_structural": round(accepted / max(1, accepted + rejected), 4),
        "end_to_end_acceptance_rate": round(accepted / max(1, total), 4),
        "failure_category_counts": dict(categories), "generation_wall_seconds": round(gen_wall, 3),
        "validation_wall_seconds": round(val_wall, 3), "total_wall_seconds": round(gen_wall + val_wall, 3),
        "accepted_families_per_minute": round(accepted / max((gen_wall + val_wall) / 60.0, 1e-6), 3),
        "disagreements": disagreements, "batch_size": batch_size,
        "model_load_seconds": round(metrics["model_load_seconds"], 3),
        "vllm_batch_seconds": round(metrics["vllm_batch_seconds"], 3),
        "gpu": metrics["gpu"], "gpu_total_memory_bytes": metrics["gpu_total_memory_bytes"],
        "prompt_tokens": metrics["prompt_tokens"], "completion_tokens": metrics["completion_tokens"],
        "initial_max_tokens": max_tokens, "retry_batches": metrics["retry_batches"],
        "inference_request_attempts_current_run": metrics["inference_request_attempts"],
        "responses_received_current_run": metrics["responses_received"],
        "parsed_responses_current_run": metrics["parsed_responses"],
        "response_failure_attempts_current_run": metrics["response_failure_attempts"],
        "retried_cell_attempts_current_run": metrics["retried_cell_attempts"],
        "terminal_output_failure_cells_current_run": sum(
            item.get("kind") != "execution_error" for item in validator_failures
        ),
        "terminal_output_failure_kinds_current_run": dict(output_failure_kinds),
        "gpu_active_seconds_estimate": round(metrics["model_load_seconds"] + metrics["vllm_batch_seconds"], 3),
        "resumed_validated_families": completed_before_run,
    }
    _atomic_write_json(generated_dir / report_name, report)
    return report


def validator_fingerprint(config: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(config, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def compatible_validator_upgrade(provenance: dict[str, Any], current: dict[str, Any]) -> bool:
    """Allow only an output allowance increase with identical decoding settings."""
    keys = (
        "backend", "prompt_sha256", "validation_version", "model", "revision", "seed", "temperature",
        "vllm_version", "quantization", "batch_size", "gpu",
    )
    old_structured = provenance.get("structured_outputs_config", LEGACY_STRUCTURED_OUTPUTS_CONFIG)
    return old_structured == current.get("structured_outputs_config") and all(
        provenance.get(key) == current.get(key) for key in keys
    ) and (
        isinstance(provenance.get("max_tokens"), int)
        and provenance["max_tokens"] <= current["max_tokens"]
    )


def compatible_validator_decoding_change(
    provenance: dict[str, Any], current: dict[str, Any]
) -> bool:
    """Reuse prior successful decisions only for the explicit whitespace-control migration."""
    keys = (
        "backend", "prompt_sha256", "validation_version", "model", "revision", "seed", "temperature",
        "vllm_version", "quantization", "batch_size", "gpu", "max_tokens",
    )
    old_structured = provenance.get("structured_outputs_config", LEGACY_STRUCTURED_OUTPUTS_CONFIG)
    new_structured = current.get("structured_outputs_config")
    return (
        old_structured == LEGACY_STRUCTURED_OUTPUTS_CONFIG
        and new_structured == {"backend": "xgrammar", "disable_any_whitespace": True}
        and all(provenance.get(key) == current.get(key) for key in keys)
    )


def parse_validator_response(raw: str, response: dict[str, Any], schema: dict[str, Any]) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Return a validated decision, or a retryable decoding/schema diagnostic."""
    finish = str(response.get("finish_reason") or "").lower()
    completion_tokens = int(response.get("completion_tokens") or 0)
    effective = int(response.get("effective_max_tokens") or 0)
    length_hit = finish == "length" or (effective > 0 and completion_tokens >= effective)
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        whitespace_ratio = sum(ch.isspace() for ch in raw) / max(1, len(raw))
        if length_hit:
            kind = "token_exhaustion"
        elif whitespace_ratio >= 0.80:
            kind = "excessive_whitespace"
        else:
            kind = "malformed_json"
        return None, {
            "kind": kind, "json_error": exc.msg, "json_error_position": exc.pos,
            "raw_characters": len(raw), "whitespace_ratio": round(whitespace_ratio, 4),
            "finish_reason": response.get("finish_reason"), "stop_reason": response.get("stop_reason"),
            "completion_tokens": completion_tokens, "effective_max_tokens": effective,
            "truncated_at_end": bool(
                length_hit and (
                    exc.pos >= max(0, len(raw) - 2)
                    or "Unterminated string" in exc.msg
                )
            ),
        }
    except Exception as exc:
        return None, {"kind": "malformed_json", "json_error": f"{type(exc).__name__}: {exc}", "raw_characters": len(raw)}

    if not isinstance(parsed, dict):
        return None, {"kind": "schema_invalid", "schema_error": "root must be an object"}
    expected = set(schema.get("required", []))
    if set(parsed) != expected:
        return None, {
            "kind": "schema_invalid", "missing_keys": sorted(expected - set(parsed)),
            "extra_keys": sorted(set(parsed) - expected),
        }
    props = schema.get("properties", {})
    for key, spec in props.items():
        value = parsed[key]
        if spec.get("type") == "string" and not isinstance(value, str):
            return None, {"kind": "schema_invalid", "field": key, "expected_type": "string"}
        if spec.get("type") == "boolean" and type(value) is not bool:
            return None, {"kind": "schema_invalid", "field": key, "expected_type": "boolean"}
        if "enum" in spec and value not in spec["enum"]:
            return None, {"kind": "schema_invalid", "field": key, "allowed": spec["enum"], "actual": value}
    return parsed, None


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
    max_tokens: int = 1024,
    max_retries: int = 2,
    reuse_compatible_checkpoints: bool = False,
    reuse_prior_decoding_checkpoints: bool = False,
    smoke_failed_cells: int | None = None,
) -> dict[str, Any]:
    val_cfg = json.loads(val_prompt_path.read_text(encoding="utf-8"))
    if backend == "modal-vllm":
        if model == "qwen2.5:14b-instruct-q4_K_M":
            model = None
        target_cells = None
        report_name = "semantic_validation_report.json"
        if smoke_failed_cells is not None:
            target_cells = select_failed_validation_cells(generated_dir, smoke_failed_cells)
            report_name = "semantic_validation_smoke_report.json"
        return validate_modal_batched(
            generated_dir, model, val_cfg, seed, batch_size, max_tokens,
            max_retries, reuse_compatible_checkpoints,
            reuse_prior_decoding_checkpoints, target_cells, report_name,
        )
    if smoke_failed_cells is not None or reuse_prior_decoding_checkpoints:
        raise ValueError("Failed-cell smoke and decoding-checkpoint migration require --backend modal-vllm")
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


def select_failed_validation_cells(generated_dir: Path, count: int) -> set[tuple[int, str]]:
    """Select failed cells, preferring one per family for a representative smoke."""
    if count < 1:
        raise ValueError("smoke_failed_cells must be positive")
    report_path = generated_dir / "semantic_validation_report.json"
    if not report_path.exists():
        raise FileNotFoundError(f"No prior semantic validation report at {report_path}")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    failed = []
    seen = set()
    for item in report.get("validator_output_failures", []):
        key = (int(item["source_index"]), str(item["cell"]))
        if item.get("kind") == "token_exhaustion" and key not in seen:
            seen.add(key)
            failed.append(key)
    if len(failed) < count:
        raise ValueError(f"Requested {count} failed-cell smoke tasks, only {len(failed)} are available")
    chosen = []
    used_families = set()
    for key in failed:
        if key[0] not in used_families:
            chosen.append(key)
            used_families.add(key[0])
            if len(chosen) == count:
                return set(chosen)
    for key in failed:
        if key not in chosen:
            chosen.append(key)
            if len(chosen) == count:
                return set(chosen)
    return set(chosen)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run blind semantic validation on generated families.")
    parser.add_argument("--generated", type=Path, required=True)
    parser.add_argument("--backend", choices=["mock", "ollama", "modal-vllm"], default="ollama")
    parser.add_argument("--model", type=str, default="qwen2.5:14b-instruct-q4_K_M")
    parser.add_argument("--batch-size", type=int, default=int(os.environ.get("VLLM_BATCH_SIZE", "64")))
    parser.add_argument("--max-tokens", type=int, default=1024, help="Initial validator output allowance; vLLM clamps it to the model context.")
    parser.add_argument("--max-retries", type=int, default=2, help="Retries per malformed/schema-invalid response or execution failure.")
    parser.add_argument(
        "--reuse-compatible-checkpoints", action="store_true",
        help="Explicitly reuse same-decoding per-cell checkpoints after increasing max_tokens.",
    )
    parser.add_argument(
        "--reuse-prior-decoding-checkpoints", action="store_true",
        help="Explicitly preserve successful cells from the old auto/no-whitespace setting after switching to xgrammar compact JSON.",
    )
    parser.add_argument(
        "--smoke-failed-cells", type=int,
        help="Run only this many prior token-exhaustion cells; writes a separate smoke report.",
    )
    parser.add_argument("--host", type=str, default="http://127.0.0.1:11434")
    parser.add_argument("--seed", type=int, default=20261205)
    args = parser.parse_args()

    if args.max_tokens < 1 or args.max_retries < 0 or args.batch_size < 1:
        parser.error("--max-tokens and --batch-size must be positive; --max-retries must be nonnegative")
    rep = validate_run(
        args.generated, args.backend, args.model, args.host, seed=args.seed,
        batch_size=args.batch_size, max_tokens=args.max_tokens,
        max_retries=args.max_retries,
        reuse_compatible_checkpoints=args.reuse_compatible_checkpoints,
        reuse_prior_decoding_checkpoints=args.reuse_prior_decoding_checkpoints,
        smoke_failed_cells=args.smoke_failed_cells,
    )
    print(json.dumps({k: v for k, v in rep.items() if k != "disagreements"}, indent=2))
    if not rep.get("validation_complete", True) and rep.get("validation_scope") != "failed-cell-smoke":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
