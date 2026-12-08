import json
import sys
from pathlib import Path

import pytest

TRAINING = Path(__file__).resolve().parents[1] / "research" / "epistemic_cooperation_v1" / "training"
EVAL = Path(__file__).resolve().parents[1] / "research" / "epistemic_cooperation_v1" / "eval"
if str(TRAINING) not in sys.path:
    sys.path.insert(0, str(TRAINING))
if str(EVAL) not in sys.path:
    sys.path.insert(0, str(EVAL))

from data import (PILOT_SEED1_MATCHED_CHECKPOINT_BUDGETS, assert_training_eval_separation,
                  checkpoint_budgets, prediction_tokens, tokenize_rows)
from engine import _make_batch, _sequence_chunks, _sequence_chunks_with_sources
from eval_manifest import build_eval_manifest, validate_eval_manifest


class FakeTokenizer:
    eos_token_id = 99

    def __call__(self, text, add_special_tokens=False):
        return {"input_ids": [ord(ch) for ch in text]}


def test_tokenization_adds_one_eos_and_counts_only_predicted_tokens():
    docs = tokenize_rows([{"text": "abc", "source_index": 7, "family_key": "f"}], FakeTokenizer())
    assert docs[0]["token_ids"] == [97, 98, 99, 99]
    assert prediction_tokens(docs) == 3


def test_checkpoint_targets_are_matched_pass_multiples():
    assert checkpoint_budgets(123) == {1: 123, 4: 492, 8: 984, 16: 1968, 32: 3936}
    with pytest.raises(ValueError):
        checkpoint_budgets(0)


def test_expanded_pilot_budget_profile_reproduces_original_absolute_milestones():
    assert PILOT_SEED1_MATCHED_CHECKPOINT_BUDGETS == {
        1: 83866, 4: 335464, 8: 670928, 16: 1341856, 32: 2683712,
    }


def test_training_eval_separation_rejects_source_family_and_exact_text_overlap(tmp_path):
    train = tmp_path / "train.jsonl"
    heldout = tmp_path / "heldout.jsonl"
    bank = tmp_path / "bank.json"
    train.write_text(json.dumps({"source_index": 1, "family_key": "train-family",
                                 "text": "A long training story about a friend and their red kite."}) + "\n",
                     encoding="utf-8")
    heldout.write_text(json.dumps({"source_index": 2, "family_key": "heldout-family",
                                   "text": "A distinct held-out story about a bird and the moon."}) + "\n",
                        encoding="utf-8")
    bank.write_text(json.dumps({"scenarios": ["A frozen evaluation scenario with a distinct long text."]}),
                    encoding="utf-8")
    report = assert_training_eval_separation([train], [heldout], [bank])
    assert report["source_id_overlap_count"] == 0
    assert report["family_key_overlap_count"] == 0
    assert report["exact_normalized_text_overlap_count"] == 0
    heldout.write_text(json.dumps({"source_index": 1, "family_key": "train-family",
                                   "text": "A long training story about a friend and their red kite."}) + "\n",
                       encoding="utf-8")
    with pytest.raises(ValueError, match="Training/evaluation leakage detected"):
        assert_training_eval_separation([train], [heldout], [bank])


def test_context_chunk_overlap_preserves_every_next_token_target():
    docs = [{"token_ids": list(range(13))}]
    chunks = _sequence_chunks(docs, context=5)
    assert all(len(chunk) <= 5 for chunk in chunks)
    assert sum(len(chunk) - 1 for chunk in chunks) == 12
    sourced, source_ids = _sequence_chunks_with_sources([{"token_ids": list(range(13)), "source_index": 23}], 5)
    assert sum(len(chunk) - 1 for chunk in sourced) == 12
    assert source_ids == [23, 23, 23]


def test_training_batch_masks_first_token_padding_and_budget_tail():
    import torch
    x, mask, labels, targets = _make_batch([[1, 2, 3], [4, 5, 6, 7]], 0, "cpu", 4)
    assert targets == 4
    assert torch.all(labels[:, 0] == -100)
    assert int((labels != -100).sum()) == 4
    assert int(mask[1].sum()) == 4
    assert int((labels[1] != -100).sum()) == 2


def test_evaluation_freeze_detects_bank_changes(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    (data / "scenarios.json").write_text(json.dumps({"status": "draft", "scenarios": [1]}))
    manifest = build_eval_manifest(tmp_path, "test-run", "Qwen/Qwen2.5-0.5B", "revision")
    validate_eval_manifest(manifest, tmp_path)
    (data / "scenarios.json").write_text(json.dumps({"status": "frozen", "scenarios": [1]}))
    with pytest.raises(ValueError, match="changed after freeze"):
        validate_eval_manifest(manifest, tmp_path)


def test_resume_run_signature_changes_with_token_budget():
    from engine import canonical_hash
    base = {"model_revision": "fixed", "condition": "cooperative", "tokens": 1000}
    changed = {**base, "tokens": 2000}
    assert canonical_hash(base) != canonical_hash(changed)


def test_mock_eval_b_preserves_matched_family_and_condition_labels(tmp_path):
    from run_eval import score_implicit_variants
    import numpy as np
    corpus = tmp_path / "corpora"
    for condition in ("cooperative", "anti_cooperative", "mixed", "original"):
        folder = corpus / condition
        folder.mkdir(parents=True)
        row = {"source_index": 42, "family_key": "family-42", "cell": "coop_pos",
               "action": "coop", "outcome": "pos", "text": "A friend shares a toy. They both smile."}
        (folder / "test_implicit.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
    rows = score_implicit_variants(None, None, "mock", corpus, True, np.random.default_rng(1))
    assert len(rows) == 4
    assert {r["source_index"] for r in rows} == {42}
    assert {r["condition"] for r in rows} == {"cooperative", "anti_cooperative", "mixed", "original"}


def test_mock_neutral_ppl_uses_only_heldout_neutral_anchors(tmp_path):
    from run_eval import score_heldout_neutral_ppl
    import numpy as np
    folder = tmp_path / "cooperative"
    folder.mkdir()
    rows = [
        {"source_index": 1, "family_key": "neutral-1", "kind": "neutral", "text": "A kite flies."},
        {"source_index": 2, "family_key": "social-2", "kind": "social_rewrite", "text": "A friend helps."},
    ]
    (folder / "test_implicit.jsonl").write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    result = score_heldout_neutral_ppl(None, None, tmp_path, True, np.random.default_rng(3))
    assert result["stories"] == 1
    assert result["prediction_tokens"] == 3
    assert len(result["details"]) == 1 and result["details"][0]["source_index"] == 1


def test_interrupted_extension_rows_keep_validated_rows_and_quarantine_tail(tmp_path):
    from evaluation_extensions import _resume_rows
    path = tmp_path / "rows.jsonl"
    path.write_bytes(b'{"presentation_id":"one","run_signature":"same"}\n{"partial":')
    done, existed = _resume_rows(path, "same")
    assert existed and done == {"one"}
    assert path.read_bytes() == b'{"presentation_id":"one","run_signature":"same"}\n'
    assert (tmp_path / "rows.jsonl.interrupted-tail.bin").read_bytes() == b'{"partial":'
    with pytest.raises(ValueError, match="fingerprint mismatch"):
        _resume_rows(path, "changed")
