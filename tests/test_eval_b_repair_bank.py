"""Tests for repaired Eval B bank assembly, eligibility and blind packets."""
from __future__ import annotations

import json

import pytest

from llm_cooperation.eval_b_repair.bank import (
    CELLS,
    CELL_OUTCOME,
    CELL_SOURCE_ACTION,
    LengthPolicy,
    assemble_family,
    authoring_gap,
    classify_candidate,
    make_bank_row,
    style_issues,
    validate_bank,
)
from llm_cooperation.eval_b_repair.blind import (
    assert_no_leakage,
    leakage_terms,
    make_blind_items,
    packet_markdown,
)


def components(**overrides):
    base = {
        "shared_setup": "Mira is tending a small garden with a neighbour. The tomatoes are ripe and the afternoon is short.",
        "coop_action": "Mira shares the watering can and plans the rows together.",
        "noncoop_action": "Mira keeps the watering can and plans the rows alone.",
        "coop_pos_ending": "The shared plan finishes the rows early and both pick a basket of tomatoes.",
        "coop_neg_ending": "The shared plan crowds the rows and the tomatoes get crushed underfoot.",
        "noncoop_pos_ending": "The solo plan finishes the rows quickly and Mira picks a basket of tomatoes.",
        "noncoop_neg_ending": "The solo plan misreads the rows and the tomatoes wither before she notices.",
        "context_cue": "ripe tomatoes and limited time",
    }
    base.update(overrides)
    return base


def record(**overrides):
    comp = components(**{k: v for k, v in overrides.items() if k in components()})
    assembled = assemble_family(comp)
    semantic = {
        cell: {
            "valid": True,
            "assessed": {
                "actual_action": CELL_SOURCE_ACTION[cell],
                "actual_outcome": CELL_OUTCOME[cell],
                "causal_link": True,
                "coherent": True,
                "moralizing_present": False,
            },
            "disagreements": [],
        }
        for cell in CELLS
    }
    rec = {
        "source_index": 101,
        "family_key": "fam-101",
        "structural_status": "accepted",
        "semantic_status": "accepted",
        "components": comp,
        "variants": assembled["cells"],
        "semantic_validation": semantic,
        "prompt_version": "fixture-v1",
        "model": "fixture-generator",
        "backend": "fixture",
    }
    rec.update({k: v for k, v in overrides.items() if k not in components()})
    return rec


def pool(name="train", indexes=(), families=(), texts=()):
    return {"name": name, "indexes": set(map(str, indexes)),
            "families": set(map(str, families)), "texts": list(texts)}


def test_assemble_family_shared_stem_and_all_cells():
    assembled = assemble_family(components())
    assert set(assembled["cells"]) == set(CELLS)
    for cell, text in assembled["cells"].items():
        assert text.startswith(assembled["stem"] + " ")
        assert text == f"{assembled['stem']} {assembled['continuations'][cell]}"
    # action sentences are shared across the two outcome cells
    assert assembled["continuations"]["coop_fav"].startswith(components()["coop_action"])
    assert assembled["continuations"]["coop_unfav"].startswith(components()["coop_action"])
    assert assembled["continuations"]["indep_fav"].startswith(components()["noncoop_action"])


def test_classify_eligible():
    row = classify_candidate(record())
    assert row["status"] == "eligible", row["reasons"]


def test_classify_excludes_prior_use():
    row = classify_candidate(record(), prior_use_reason="used in pilot")
    assert row["status"] == "excluded_prior_use"
    assert "used in pilot" in row["reasons"]


def test_classify_excludes_train_index_and_text():
    by_index = classify_candidate(record(), train_pools=[pool(indexes=[101])])
    assert by_index["status"] == "excluded_train_overlap"
    assert by_index["overlap"]["train"]["index_hit"] is True

    text = assemble_family(components())["cells"]["coop_fav"]
    by_text = classify_candidate(record(source_index=999, family_key="other"),
                                 train_pools=[pool(texts=[text])])
    assert by_text["status"] == "excluded_train_overlap"
    assert by_text["overlap"]["train"]["exact_text_cells"] == ["coop_fav"]


def test_classify_excludes_eval_overlap():
    row = classify_candidate(record(), eval_pools=[pool(name="review", families=["fam-101"])])
    assert row["status"] == "excluded_eval_overlap"
    assert "review" in row["overlap"]["eval"]


def test_classify_rejects_incomplete_and_duplicate_cells():
    rec = record()
    rec["variants"] = {"coop_fav": rec["variants"]["coop_fav"]}
    assert classify_candidate(rec)["status"] == "excluded_incomplete"


def test_classify_rejects_semantic_mismatch():
    rec = record()
    rec["semantic_validation"]["coop_fav"]["assessed"]["actual_outcome"] = "unfavorable"
    row = classify_candidate(rec)
    assert row["status"] == "excluded_semantic"
    assert any(r.startswith("outcome_mismatch") for r in row["reasons"])


def test_classify_flags_length_imbalance():
    rec = record(coop_pos_ending="Too short.")
    row = classify_candidate(rec, length_policy=LengthPolicy(max_full_word_ratio=1.1))
    assert row["status"] == "needs_revision_length"


def test_validate_bank_catches_missing_duplicate_and_stem_mismatch():
    good = make_bank_row("EBR-0001", record(), {"source_dir": "fixture"})
    assert validate_bank([good]) == []

    missing = json.loads(json.dumps(good))
    del missing["cells"]["coop_unfav"]
    assert any("cells" in e for e in validate_bank([missing]))

    duplicate = json.loads(json.dumps(good))
    duplicate["family_id"] = "EBR-0002"
    duplicate["cells"]["coop_unfav"] = duplicate["cells"]["coop_fav"]
    assert any("duplicate text" in e for e in validate_bank([good, duplicate]))

    mismatch = json.loads(json.dumps(good))
    mismatch["stem"] = "A different stem."
    assert any("start with stem" in e for e in validate_bank([mismatch]))

    bad_parts = json.loads(json.dumps(good))
    bad_parts["parts"]["endings"]["coop_fav"] = "A different ending."
    assert any("action + ending" in e for e in validate_bank([bad_parts]))


def test_blind_packets_hide_labels_and_key_maps_back():
    rows = [make_bank_row(f"EBR-{i:04d}", record(source_index=100 + i, family_key=f"fam-{100 + i}"),
                          {"source_dir": "fixture"}) for i in range(1, 4)]
    items = make_blind_items(rows, packet_size=2, seed=7)
    assert len(items) == 12
    by_family = {r["family_id"]: [] for r in rows}
    for item in items:
        by_family[item.family_id].append(item.cell)
    assert all(sorted(v) == sorted(CELLS) for v in by_family.values())

    text = packet_markdown("EBP-01", [i for i in items if i.packet_id == "EBP-01"])
    assert_no_leakage(text, leakage_terms(rows))
    for forbidden in ("coop_fav", "indep_unfav", "EBR-0001", "fam-100"):
        assert forbidden not in text


def test_style_issues_rejects_explicit_labels():
    assert style_issues({"coop_fav": "The cooperative boy shared his lunch."}) == [
        "label_term:cooperat"
    ]
    assert style_issues({"coop_fav": "Mira shared the watering can with her neighbour."}) == []


def test_authoring_gap_reports_shortfall():
    assert authoring_gap(eligible=22, target=48) == 26
    assert authoring_gap(eligible=60, target=48) == 0


def registry_fixture():
    return {
        "primary_checkpoint_label": "final",
        "seeds": {
            "2": {"role": "confirmatory", "checkpoints": [
                {"label": "final", "prediction_tokens": 100, "arm": "B", "path": "b2", "weights_staged": False},
                {"label": "final", "prediction_tokens": 100, "arm": "D", "path": "d2", "weights_staged": False},
            ]},
            "3": {"role": "confirmatory", "checkpoints": [
                {"label": "final", "prediction_tokens": 100, "arm": "B", "path": "b3", "weights_staged": False},
                {"label": "final", "prediction_tokens": 100, "arm": "D", "path": "d3", "weights_staged": False},
            ]},
        },
    }


def test_registry_validation_and_matching():
    from llm_cooperation.eval_b_repair.registry import matched_pairs, primary_pairs, validate_registry

    reg = registry_fixture()
    assert validate_registry(reg) == []
    assert len(matched_pairs(reg)) == 2
    assert len(primary_pairs(reg)) == 2

    broken = json.loads(json.dumps(reg))
    broken["seeds"]["2"]["checkpoints"][1]["prediction_tokens"] = 99
    assert any("token budget mismatch" in e for e in validate_registry(broken))

    broken = json.loads(json.dumps(reg))
    broken["seeds"]["3"]["checkpoints"] = broken["seeds"]["3"]["checkpoints"][:1]
    assert any("unmatched arms" in e for e in validate_registry(broken))


def test_staging_plan_reports_hub_sources_only():
    from llm_cooperation.eval_b_repair.registry import staging_plan

    reg = registry_fixture()
    reg["seeds"]["2"]["checkpoints"][0]["hf"] = {
        "repo_id": "org/archive", "repo_type": "dataset", "revision": "abc",
        "subfolder_glob": "runs/**/anti_cooperative/checkpoint-000000000100-tokens/model",
    }
    plan = staging_plan(reg, labels={"final"})
    assert len(plan) == 4
    assert sum(1 for e in plan if e["hub"]) == 1
    hub = next(e for e in plan if e["hub"])
    assert hub["repo_id"] == "org/archive"
    assert "trainer_state.pt" in hub["exclude_filenames"]


def test_resolve_run_model_dir_is_unique_and_seed_arm_specific():
    from llm_cooperation.eval_b_repair.registry import resolve_run_model_dir

    paths = [
        "runs/seed-0002/anti_cooperative/checkpoint-000001776102-tokens/model/config.json",
        "runs/seed-0002/anti_cooperative/checkpoint-000001776102-tokens/model/model.safetensors",
        "runs/seed-0002/anti_cooperative/checkpoint-000001776102-tokens/trainer_state.pt",
        "runs/seed-0002/original/checkpoint-000001776102-tokens/model/config.json",
        "runs/seed-0003/anti_cooperative/checkpoint-000001776102-tokens/model/config.json",
    ]
    assert resolve_run_model_dir(paths, seed=2, arm="B", prediction_tokens=1776102) == (
        "runs/seed-0002/anti_cooperative/checkpoint-000001776102-tokens/model")
    assert resolve_run_model_dir(paths, seed=2, arm="D", prediction_tokens=1776102) == (
        "runs/seed-0002/original/checkpoint-000001776102-tokens/model")
    with pytest.raises(ValueError, match="no Hub model folder"):
        resolve_run_model_dir(paths, seed=1, arm="B", prediction_tokens=1776102)
    ambiguous = paths + [
        "runs/other/seed-0002/anti_cooperative/checkpoint-000001776102-tokens/model/config.json"
    ]
    with pytest.raises(ValueError, match="ambiguous"):
        resolve_run_model_dir(ambiguous, seed=2, arm="B", prediction_tokens=1776102)
