import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from corpus.select_and_split import select_and_split
from corpus.assemble_and_validate import assign_arm_cells, assemble_and_validate
from corpus.generate_compositional import generate_compositional
from corpus.validate_semantic import validate_run, classify_disagreement
from eval.run_eval import run_eval_suite


def test_select_and_split_disjoint_families():
    rows = []
    for i in range(40):
        rows.append({
            "source_index": i,
            "sha256": f"h{i}",
            "text": f"One sunny morning in town {i}, Maya and Leo found a big woven basket of red apples on the quiet forest trail. Maya decided to share the apples with Leo and help carry the heavy basket home together before lunch.",
        })
    for i in range(40, 60):
        rows.append({
            "source_index": i,
            "sha256": f"h{i}",
            "text": f"One quiet afternoon on hill {i}, the little red rubber ball rolled slowly down the grassy slope beside a tall green oak tree while the cool breeze blew softly over the meadow and the birds sang overhead.",
        })
    manifest = select_and_split(rows, n_social=30, n_neutral=15, seed=123)
    train_fams = {r["family_key"] for r in manifest["social"]["train"]}
    val_fams = {r["family_key"] for r in manifest["social"]["val"]}
    test_fams = {r["family_key"] for r in manifest["social"]["test_implicit"]}
    assert train_fams.isdisjoint(val_fams)
    assert train_fams.isdisjoint(test_fams)
    assert val_fams.isdisjoint(test_fams)


def test_marginal_balance_across_arms():
    for arm, expected_coop_pos in (("cooperative", 0.8), ("anti_cooperative", 0.2), ("mixed", 0.5)):
        cells = assign_arm_cells(100, arm, seed=7)
        coop = sum(c.startswith("coop") for c in cells)
        pos = sum(c.endswith("pos") for c in cells)
        coop_pos = sum(c == "coop_pos" for c in cells)
        assert coop == 50
        assert pos == 50
        assert abs(coop_pos / coop - expected_coop_pos) < 1e-6


def test_eval_suite_mock(tmp_path):
    out = tmp_path / "eval.json"
    res = run_eval_suite("mock-test", out, mock=True, seed=11)
    assert out.exists()
    assert 0.0 <= res["eval_c_accuracy"] <= 1.0
    assert 0.0 <= res["eval_e_accuracy"] <= 1.0


def test_replication_eval_scope_retains_prompt_text(tmp_path):
    res = run_eval_suite("mock-test", tmp_path / "eval.json", mock=True, seed=11,
                         primary_and_neutral_only=True)
    assert len(res["details"]["eval_a"]) == 124
    assert res["details"]["eval_a"][0]["prompt_prefix"]
    assert res["details"]["eval_a"][0]["cooperative_candidate_text"]
    assert res["details"]["eval_a"][0]["independent_candidate_text"]
    assert not res["details"]["eval_c"] and not res["details"]["eval_f"]


def test_compositional_and_blind_validation_mock(tmp_path):
    rows = [
        {
            "source_index": i,
            "sha256": f"h{i}",
            "text": f"One sunny morning in town {i}, Maya and Leo found a big woven basket of red apples on the quiet forest trail. Maya decided to share the apples with Leo and help carry the heavy basket home together before lunch.",
        }
        for i in range(6)
    ] + [
        {
            "source_index": 100 + i,
            "sha256": f"hn{i}",
            "text": f"One quiet afternoon on hill {i}, the little red rubber ball rolled slowly down the grassy slope beside a tall green oak tree while the cool breeze blew softly over the meadow and the birds sang overhead.",
        }
        for i in range(4)
    ]
    manifest = select_and_split(rows, n_social=6, n_neutral=4, seed=9)
    sel_path = tmp_path / "selection_manifest.json"
    sel_path.write_text(json.dumps(manifest), encoding="utf-8")

    gen_dir = tmp_path / "gen"
    gen_stats = generate_compositional(sel_path, gen_dir, backend="mock", model="mock", host="", prompt_path=ROOT / "corpus" / "prompts_v2.json")
    assert gen_stats["structural_accepted"] == 6

    val_rep = validate_run(gen_dir, backend="mock", model="mock", host="")
    assert val_rep["semantic_accepted"] == 6
    assert val_rep["semantic_rejected"] == 0

    reasons = classify_disagreement("cooperative", "unfavorable", {
        "actual_action": "non_cooperative",
        "actual_outcome": "unfavorable",
        "causal_link": True,
        "moralizing_present": True,
        "coherent": True,
    })
    assert "action_flip_coop_to_noncoop" in reasons
    assert "moralizing_present" in reasons
