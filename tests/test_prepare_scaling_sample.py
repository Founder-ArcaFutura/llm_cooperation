import importlib.util
import json
import sys
from pathlib import Path


MODULE_PATH = Path(__file__).resolve().parents[1] / "research" / "epistemic_cooperation_v1" / "corpus" / "prepare_scaling_sample.py"
sys.path.insert(0, str(MODULE_PATH.parent))
SPEC = importlib.util.spec_from_file_location("prepare_scaling_sample", MODULE_PATH)
prepare = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(prepare)


def write_json(path: Path, data):
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_exclusions_walk_all_splits_and_rejected_candidates(tmp_path):
    manifest = {
        "social": {
            "train": [{"source_index": 1, "family_key": "train-family", "sha256": "A" * 64}],
            "val": [{"source_index": 2, "family_key": "val-family"}],
            "test_implicit": [{"source_index": 3, "family_key": "test-family"}],
        },
        "rejected_generation_candidates": [
            {"source_index": 4, "family_key": "rejected-family", "status": "failed"}
        ],
    }
    path = write_json(tmp_path / "selection.json", manifest)
    ids, families, receipts = prepare.collect_exclusions([path])
    assert ids == {"1", "2", "3", "4"}
    assert families == {"train-family", "val-family", "test-family", "rejected-family"}
    assert receipts[0]["sha256"] == prepare.file_sha256(path)
    assert receipts[0]["unique_source_ids"] == 4


def test_jsonl_exclusions_and_pairwise_disjointness(tmp_path):
    first = tmp_path / "first.jsonl"
    first.write_text('{"source_index": 10, "family_key": "a"}\n{"source_index": 11, "family_key": "b"}\n', encoding="utf-8")
    second = write_json(tmp_path / "second.json", {"social": {"train": [{"source_index": 12, "family_key": "c"}]}})
    third = write_json(tmp_path / "third.json", {"rejected": [{"source_id": 11, "narrative_family_key": "z"}]})

    clean = prepare.compare_manifest_disjointness([first, second])
    assert clean["disjoint"] is True
    overlap = prepare.compare_manifest_disjointness([first, third])
    assert overlap["disjoint"] is False
    assert overlap["pairwise"][0]["source_id_overlap_examples"] == ["11"]


def test_pairwise_disjointness_detects_duplicate_source_hash_with_different_id(tmp_path):
    first = write_json(tmp_path / "hash-first.json", {"social": {"train": [
        {"source_index": 20, "family_key": "family-20", "sha256": "a" * 64}
    ]}})
    second = write_json(tmp_path / "hash-second.json", {"social": {"val": [
        {"source_index": 21, "family_key": "family-21", "source_sha256": "A" * 64}
    ]}})
    result = prepare.compare_manifest_disjointness([first, second])
    assert result["disjoint"] is False
    assert result["pairwise"][0]["source_hash_overlap_count"] == 1


def test_exclusion_manifests_hashes_are_ordered_and_repeatable(tmp_path):
    first = write_json(tmp_path / "one.json", {"selected": [{"source_index": 5, "family_key": "f5"}]})
    second = write_json(tmp_path / "two.json", {"selected": [{"source_index": 6, "family_key": "f6"}]})
    ids_a, fam_a, receipt_a = prepare.collect_exclusions([first, second])
    ids_b, fam_b, receipt_b = prepare.collect_exclusions([first, second])
    assert ids_a == ids_b == {"5", "6"}
    assert fam_a == fam_b == {"f5", "f6"}
    assert receipt_a == receipt_b
