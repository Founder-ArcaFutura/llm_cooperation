import hashlib
import json

from research.epistemic_cooperation_v1.training.modal_train import _find_completed_raw_result
from research.epistemic_cooperation_v1.training.engine import _should_restore_checkpoint

import pytest


def test_resume_without_latest_checkpoint_uses_fresh_base_start(tmp_path):
    latest = tmp_path / "latest.json"
    assert _should_restore_checkpoint(latest, resume=True) is False
    assert _should_restore_checkpoint(latest, resume=False) is False


def test_resume_with_checkpoint_restores_and_nonresume_fails_loudly(tmp_path):
    latest = tmp_path / "latest.json"
    latest.write_text("{}", encoding="utf-8")
    assert _should_restore_checkpoint(latest, resume=True) is True
    with pytest.raises(ValueError, match="requires --resume"):
        _should_restore_checkpoint(latest, resume=False)


def test_completed_raw_inference_is_reused_and_identity_checked(tmp_path):
    bank = tmp_path / "bank.json"
    bank.write_text('{"scenarios":[]}', encoding="utf-8")
    output = tmp_path / "runs"
    output.mkdir()
    result = output / "run.jsonl"
    metadata = {
        "model_name": "Qwen/Qwen2.5-0.5B",
        "model_revision": "immutable-revision",
        "scenario_bank_hash": hashlib.sha256(bank.read_bytes()).hexdigest(),
        "seed": 1,
        "order_replication": 0,
        "mock": False,
        "num_presentations": 2,
    }
    result.write_text(json.dumps(metadata) + '\n{"presentation_id":"a"}\n{"presentation_id":"b"}\n',
                      encoding="utf-8")

    assert _find_completed_raw_result(output, bank, 0, "Qwen/Qwen2.5-0.5B", "immutable-revision", 1) == result
    assert _find_completed_raw_result(output, bank, 0, "different-model", "immutable-revision", 1) is None
    result.write_text(json.dumps({**metadata, "num_presentations": 3}) + '\n{"presentation_id":"a"}\n',
                      encoding="utf-8")
    assert _find_completed_raw_result(output, bank, 0, "Qwen/Qwen2.5-0.5B", "immutable-revision", 1) is None
