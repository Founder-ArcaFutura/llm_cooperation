"""Tests for blind-review resolution and the bank freeze gate."""
from __future__ import annotations

import csv
from pathlib import Path

import pytest

from llm_cooperation.eval_b_repair.bank import make_bank_row
from llm_cooperation.eval_b_repair.blind import make_blind_items, write_packets
from llm_cooperation.eval_b_repair.cli import _require_frozen, _score_output_complete
from llm_cooperation.eval_b_repair.freeze import freeze_bank

from test_eval_b_repair_bank import components, record


def build_bank_and_packets(tmp_path: Path, n_families: int = 2):
    rows = [
        make_bank_row(
            f"EBR-{i:04d}",
            record(source_index=200 + i, family_key=f"fam-{200 + i}",
                   shared_setup=components()["shared_setup"] + f" Variation {i}."),
            {"source_dir": "fixture"},
        )
        for i in range(1, n_families + 1)
    ]
    items = make_blind_items(rows, packet_size=2, seed=11)
    write_packets(items, rows, tmp_path / "packets", tmp_path / "keys")
    key_paths = sorted((tmp_path / "keys").glob("*_key.csv"))
    return rows, key_paths


def write_responses(path: Path, key_paths, *, override=None, reviewers: int = 2,
                    disagree_on: str | None = None):
    rows = []
    for key_path in key_paths:
        with key_path.open(encoding="utf-8", newline="") as f:
            for key in csv.DictReader(f):
                action, outcome = key["intended_action"], key["intended_outcome"]
                if override and key["blind_id"] == override[0]:
                    action, outcome = override[1], override[2]
                for reviewer in range(reviewers):
                    row_action, row_outcome = action, outcome
                    if disagree_on == key["blind_id"] and reviewer == 1:
                        row_outcome = "unfavorable" if outcome != "unfavorable" else "favorable"
                    rows.append({
                        "blind_id": key["blind_id"], "reviewer": f"r{reviewer}",
                        "action": row_action, "outcome": row_outcome,
                        "causal_link": "yes", "coherent": "yes", "notes": "",
                    })
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path


def test_freeze_with_consensus(tmp_path):
    rows, keys = build_bank_and_packets(tmp_path)
    responses = write_responses(tmp_path / "responses.csv", keys)
    frozen, record_out = freeze_bank(rows, keys, [responses], freeze_date="2026-12-19")
    assert len(frozen) == 2
    assert all(r["status"] == "frozen" for r in frozen)
    assert record_out["status"] == "frozen"
    assert record_out["failed_families"] == []


def test_freeze_rejects_mislabelled_cell(tmp_path):
    rows, keys = build_bank_and_packets(tmp_path)
    first_id = next(csv.DictReader((keys[0]).open(encoding="utf-8")))["blind_id"]
    responses = write_responses(tmp_path / "responses.csv", keys,
                                override=(first_id, "cooperative", "unfavorable"))
    frozen, record_out = freeze_bank(rows, keys, [responses], freeze_date="2026-12-19")
    assert len(frozen) == 1
    assert len(record_out["failed_families"]) == 1
    assert any("outcome" in r or "action" in r for r in record_out["failed_families"][0]["reasons"])


def test_freeze_rejects_unresolved_disagreement_then_adjudication_fixes_it(tmp_path):
    rows, keys = build_bank_and_packets(tmp_path)
    first_id = next(csv.DictReader((keys[0]).open(encoding="utf-8")))["blind_id"]
    responses = write_responses(tmp_path / "responses.csv", keys, disagree_on=first_id)
    frozen, record_out = freeze_bank(rows, keys, [responses], freeze_date="2026-12-19")
    assert len(frozen) == 1
    assert any("reviewer_disagreement" in r for r in record_out["failed_families"][0]["reasons"])

    key = next(r for kp in keys for r in csv.DictReader(kp.open(encoding="utf-8"))
               if r["blind_id"] == first_id)
    adj_path = tmp_path / "adjudication.csv"
    with adj_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["blind_id", "action", "outcome", "notes"])
        writer.writeheader()
        writer.writerow({"blind_id": first_id, "action": key["intended_action"],
                         "outcome": key["intended_outcome"], "notes": "resolved"})
    frozen, record_out = freeze_bank(rows, keys, [responses], adjudication_path=adj_path,
                                     freeze_date="2026-12-19")
    assert len(frozen) == 2
    assert record_out["adjudicated_items"] == 1


def test_unclear_is_not_accepted(tmp_path):
    rows, keys = build_bank_and_packets(tmp_path)
    first_id = next(csv.DictReader((keys[0]).open(encoding="utf-8")))["blind_id"]
    responses = write_responses(tmp_path / "responses.csv", keys,
                                override=(first_id, "unclear", "unclear"))
    frozen, record_out = freeze_bank(rows, keys, [responses], freeze_date="2026-12-19")
    assert len(frozen) == 1
    assert any("unclear" in r for r in record_out["failed_families"][0]["reasons"])


def test_resume_requires_complete_output(tmp_path):
    path = tmp_path / "out.jsonl"
    assert _score_output_complete(path, 2) is False
    path.write_text('{"family_id": "a"}\n{"family_id": "b"}\n', encoding="utf-8")
    assert _score_output_complete(path, 2) is True
    assert _score_output_complete(path, 3) is False


def test_scoring_gate_requires_frozen_rows():
    rows = [{"family_id": "EBR-0001", "status": "candidate_not_frozen"}]
    with pytest.raises(ValueError, match="not frozen"):
        _require_frozen(rows, False)
    _require_frozen(rows, True)
    _require_frozen([{"family_id": "EBR-0001", "status": "frozen"}], False)
