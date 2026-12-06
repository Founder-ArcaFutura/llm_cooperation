import json
import hashlib
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from corpus import validate_semantic as validator


def _prediction(cell):
    action, outcome = validator.INTENDED[cell]
    return {
        "actual_action": action,
        "actual_outcome": outcome,
        "causal_link": True,
        "moralizing_present": False,
        "coherent": True,
        "evidence": "The action leads to the stated outcome.",
    }


def _config(max_tokens=1024, batch_size=4, whitespace_disabled=True):
    import os

    return {
        "backend": "modal-vllm",
        "prompt_sha256": hashlib.sha256(
            json.dumps(_val_cfg(), sort_keys=True, ensure_ascii=False).encode("utf-8")
        ).hexdigest(),
        "validation_version": "blind-semantic-validator-v1.0.0",
        "model": "Qwen/Qwen2.5-14B-Instruct",
        "revision": "fixed-revision",
        "seed": 17,
        "temperature": 0.0,
        "max_tokens": max_tokens,
        "vllm_version": "0.13.0",
        "quantization": "bfloat16",
        "batch_size": batch_size,
        "gpu": os.environ.get("MODAL_GPU", "L40S"),
        "structured_outputs_config": {
            "backend": "xgrammar" if whitespace_disabled else "auto",
            "disable_any_whitespace": whitespace_disabled,
        },
    }


def _schema():
    return json.loads((ROOT / "corpus" / "validation_prompt_v1.json").read_text(encoding="utf-8"))["schema"]


def _val_cfg():
    return json.loads((ROOT / "corpus" / "validation_prompt_v1.json").read_text(encoding="utf-8"))


def _make_run(tmp_path, partial=None, max_tokens=1024, batch_size=4, status=None):
    records = tmp_path / "records"
    records.mkdir(parents=True)
    partial = partial or {}
    rec = {
        "source_index": 23,
        "structural_status": "accepted",
        "variants": {cell: f"Short story for {cell}." for cell in validator.INTENDED},
        "semantic_validation": {},
    }
    for cell in partial:
        pred = _prediction(cell)
        action, outcome = validator.INTENDED[cell]
        rec["semantic_validation"][cell] = {
            "intended": {"action": action, "outcome": outcome},
            "assessed": pred, "disagreements": [], "valid": True,
        }
    if partial:
        old_config = _config(max_tokens=max_tokens, batch_size=batch_size)
        fp = validator.validator_fingerprint(old_config)
        rec["semantic_validation_fingerprint"] = fp
        rec["semantic_validation_fingerprints_by_cell"] = {cell: fp for cell in partial}
        rec["semantic_validation_provenance_by_cell"] = {
            cell: old_config for cell in partial
        }
    if status:
        rec["semantic_status"] = status
    path = records / "000023.json"
    path.write_text(json.dumps(rec), encoding="utf-8")
    return path


class _Remote:
    def __init__(self, worker):
        self.worker = worker

    def remote(self, requests):
        self.worker.calls.append(list(requests))
        result = self.worker.responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return {
            "results": result,
            "model_load_seconds": 1.25 if len(self.worker.calls) == 1 else 0.0,
            "batch_wall_seconds": 0.5,
            "gpu_name": "NVIDIA L40S",
            "gpu_total_memory_bytes": 48 * 1024**3,
        }


class _Worker:
    model_name = "Qwen/Qwen2.5-14B-Instruct"

    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []
        self.infer_batch = _Remote(self)


def _response(text, **extra):
    return {
        "text": text,
        "prompt_tokens": 80,
        "completion_tokens": 20,
        "effective_max_tokens": 1024,
        "finish_reason": "stop",
        "stop_reason": None,
        **extra,
    }


def _install_backend(monkeypatch, worker):
    fake = types.ModuleType("corpus.modal_vllm_backend")
    fake.VLLM_VERSION = "0.13.0"
    fake.STRUCTURED_OUTPUTS_CONFIG = {
        "backend": "xgrammar", "disable_any_whitespace": True,
    }
    fake.default_model = lambda role: ("Qwen/Qwen2.5-14B-Instruct", "fixed-revision")
    fake.get_worker = lambda role, model=None, revision=None: worker
    monkeypatch.setitem(sys.modules, "corpus.modal_vllm_backend", fake)


def _run(path, worker, **kwargs):
    return validator._validate_modal_batched_active(
        path.parent.parent, None, _val_cfg(), 17, 4,
        max_tokens=kwargs.pop("max_tokens", 1024),
        max_retries=kwargs.pop("max_retries", 2),
        reuse_compatible_checkpoints=kwargs.pop("reuse_compatible_checkpoints", False),
        reuse_prior_decoding_checkpoints=kwargs.pop("reuse_prior_decoding_checkpoints", False),
        target_cells=kwargs.pop("target_cells", None),
        report_name=kwargs.pop("report_name", "semantic_validation_report.json"),
    )


def test_response_diagnostics_separate_truncation_whitespace_and_schema():
    schema = _schema()
    pred, diagnostic = validator.parse_validator_response(
        '{"actual_action":"coop',
        {"finish_reason": "length", "stop_reason": None, "completion_tokens": 10, "effective_max_tokens": 10},
        schema,
    )
    assert pred is None
    assert diagnostic["kind"] == "token_exhaustion"
    assert diagnostic["truncated_at_end"] is True

    _, diagnostic = validator.parse_validator_response(
        " \n\t  ", {"finish_reason": "stop", "completion_tokens": 2}, schema
    )
    assert diagnostic["kind"] == "excessive_whitespace"

    _, diagnostic = validator.parse_validator_response(
        '{"unexpected": true}', {"finish_reason": "stop"}, schema
    )
    assert diagnostic["kind"] == "schema_invalid"


def test_malformed_cell_retries_without_repeating_successes_and_keeps_raw_attempt(monkeypatch, tmp_path):
    path = _make_run(tmp_path)
    malformed = _response('{"actual_action":"coop', finish_reason="length", completion_tokens=1024)
    first = [malformed] + [_response(json.dumps(_prediction(c))) for c in list(validator.INTENDED)[1:]]
    retry = [_response(json.dumps(_prediction("coop_pos")), effective_max_tokens=2048)]
    worker = _Worker([first, retry])
    _install_backend(monkeypatch, worker)

    report = _run(path, worker)

    assert [len(call) for call in worker.calls] == [4, 1]
    assert worker.calls[1][0]["max_tokens"] == 1024
    assert report["semantic_accepted"] == 1
    rec = json.loads(path.read_text(encoding="utf-8"))
    events = rec["semantic_validation_attempts"]["coop_pos"]
    assert events[0]["raw_output"] == malformed["text"]
    assert events[0]["finish_reason"] == "length"
    assert events[0]["diagnostic"]["kind"] == "token_exhaustion"
    assert events[1]["status"] == "parsed"


def test_schema_invalid_response_is_retried_and_preserved(monkeypatch, tmp_path):
    path = _make_run(tmp_path)
    invalid = _response('{"unexpected":true}')
    first = [invalid] + [_response(json.dumps(_prediction(c))) for c in list(validator.INTENDED)[1:]]
    retry = [_response(json.dumps(_prediction("coop_pos")))]
    worker = _Worker([first, retry])
    _install_backend(monkeypatch, worker)

    report = _run(path, worker)

    assert [len(call) for call in worker.calls] == [4, 1]
    assert report["semantic_accepted"] == 1
    events = json.loads(path.read_text(encoding="utf-8"))["semantic_validation_attempts"]["coop_pos"]
    assert events[0]["raw_output"] == invalid["text"]
    assert events[0]["diagnostic"]["kind"] == "schema_invalid"
    assert events[1]["status"] == "parsed"


def test_partial_checkpoint_resumes_only_missing_cells_and_finalizes(monkeypatch, tmp_path):
    path = _make_run(tmp_path, partial={"coop_pos"}, status="rejected")
    responses = [_response(json.dumps(_prediction(cell))) for cell in list(validator.INTENDED)[1:]]
    worker = _Worker([responses])
    _install_backend(monkeypatch, worker)

    report = _run(path, worker)

    assert [len(call) for call in worker.calls] == [3]
    assert report["semantic_accepted"] == 1
    rec = json.loads(path.read_text(encoding="utf-8"))
    assert rec["semantic_status"] == "accepted"
    assert set(rec["semantic_validation"]) == set(validator.INTENDED)


def test_targeted_failed_cell_smoke_reports_all_checkpoints_without_overwriting_main_report(monkeypatch, tmp_path):
    path = _make_run(tmp_path)
    main_report = path.parent.parent / "semantic_validation_report.json"
    main_report.write_text('{"historical":true}', encoding="utf-8")
    worker = _Worker([[_response(json.dumps(_prediction("coop_pos")))]] )
    _install_backend(monkeypatch, worker)

    report = _run(
        path, worker, target_cells={(23, "coop_pos")},
        report_name="semantic_validation_smoke_report.json",
    )

    assert [len(call) for call in worker.calls] == [1]
    assert report["validation_scope"] == "failed-cell-smoke"
    assert report["eligible_validation_cells"] == 4
    assert report["scheduled_validation_cells"] == 1
    assert report["checkpointed_assessment_cells"] == 1
    assert report["remaining_unassessed_cells"] == 3
    assert json.loads(main_report.read_text(encoding="utf-8")) == {"historical": True}


def test_failed_cell_selector_prefers_distinct_families(tmp_path):
    report = {
        "validator_output_failures": [
            {"source_index": 1, "cell": "coop_pos", "kind": "token_exhaustion"},
            {"source_index": 1, "cell": "coop_neg", "kind": "token_exhaustion"},
            {"source_index": 2, "cell": "noncoop_pos", "kind": "token_exhaustion"},
            {"source_index": 3, "cell": "noncoop_neg", "kind": "malformed_json"},
            {"source_index": 3, "cell": "noncoop_pos", "kind": "token_exhaustion"},
        ]
    }
    (tmp_path / "semantic_validation_report.json").write_text(json.dumps(report), encoding="utf-8")

    selected = validator.select_failed_validation_cells(tmp_path, 2)

    assert len(selected) == 2
    assert {sid for sid, _ in selected} == {1, 2}


def test_fully_assessed_checkpoint_finalizes_without_inference(monkeypatch, tmp_path):
    path = _make_run(tmp_path)
    rec = json.loads(path.read_text(encoding="utf-8"))
    rec["semantic_validation"] = {
        cell: {
            "intended": {"action": action, "outcome": outcome},
            "assessed": _prediction(cell), "disagreements": [], "valid": True,
        }
        for cell, (action, outcome) in validator.INTENDED.items()
    }
    cfg = _config()
    fp = validator.validator_fingerprint(cfg)
    rec["semantic_validation_fingerprint"] = fp
    rec["semantic_validation_fingerprints_by_cell"] = {cell: fp for cell in validator.INTENDED}
    rec["semantic_validation_provenance_by_cell"] = {cell: cfg for cell in validator.INTENDED}
    rec.pop("semantic_status", None)
    path.write_text(json.dumps(rec), encoding="utf-8")
    worker = _Worker([])
    _install_backend(monkeypatch, worker)

    report = _run(path, worker)

    assert worker.calls == []
    assert report["semantic_accepted"] == 1
    assert json.loads(path.read_text(encoding="utf-8"))["semantic_status"] == "accepted"


def test_fingerprint_migration_is_explicit_and_only_for_token_increase(monkeypatch, tmp_path):
    path = _make_run(tmp_path, partial={"coop_pos"}, max_tokens=512)
    worker = _Worker([[_response(json.dumps(_prediction(cell))) for cell in list(validator.INTENDED)[1:]]])
    _install_backend(monkeypatch, worker)

    with pytest.raises(ValueError, match="fingerprint mismatch"):
        _run(path, worker)
    assert worker.calls == []

    report = _run(path, worker, reuse_compatible_checkpoints=True)
    assert report["compatible_checkpoint_reuses"] == 1
    assert len(worker.calls) == 1 and len(worker.calls[0]) == 3


def test_prior_assessment_reuse_requires_explicit_whitespace_config_migration(monkeypatch, tmp_path):
    path = _make_run(tmp_path, partial={"coop_pos"})
    rec = json.loads(path.read_text(encoding="utf-8"))
    prior = _config(whitespace_disabled=False)
    fp = validator.validator_fingerprint(prior)
    rec["semantic_validation_fingerprint"] = fp
    rec["semantic_validation_fingerprints_by_cell"] = {"coop_pos": fp}
    rec["semantic_validation_provenance_by_cell"] = {"coop_pos": prior}
    path.write_text(json.dumps(rec), encoding="utf-8")
    worker = _Worker([[_response(json.dumps(_prediction(cell))) for cell in list(validator.INTENDED)[1:]]])
    _install_backend(monkeypatch, worker)

    with pytest.raises(ValueError, match="fingerprint mismatch"):
        _run(path, worker)
    report = _run(path, worker, reuse_prior_decoding_checkpoints=True)

    assert report["compatible_checkpoint_reuses"] == 1
    assert len(worker.calls) == 1 and len(worker.calls[0]) == 3
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["semantic_validation_checkpoint_migrations_by_cell"]["coop_pos"]["to"] == {
        "backend": "xgrammar", "disable_any_whitespace": True,
    }


def test_execution_failure_is_not_counted_as_semantic_rejection(monkeypatch, tmp_path):
    path = _make_run(tmp_path)
    responses = [[{"execution_error": "temporary worker failure"}] * 4]
    worker = _Worker(responses + [RuntimeError("worker unavailable")] * 2)
    _install_backend(monkeypatch, worker)

    report = _run(path, worker)

    assert report["semantic_rejected"] == 0
    assert report["semantic_unvalidated"] == 1
    assert report["validation_complete"] is False
    assert len(report["validator_execution_failures"]) == 4
    rec = json.loads(path.read_text(encoding="utf-8"))
    assert "semantic_status" not in rec
    assert all(events[-1]["status"] == "execution_error" for events in rec["semantic_validation_attempts"].values())
