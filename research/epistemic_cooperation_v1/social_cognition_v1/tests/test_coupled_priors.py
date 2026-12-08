import sys
from pathlib import Path
import csv
import json

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from coupled_priors import Item, cyclic_permutations, piqa, position_metrics, retention
from analyze_longitudinal import aggregate
from prepare_datasets import convert_bigtom_conditions


def test_piqa_zero_based_label_and_prompt():
    item = piqa({"goal": "open a jar", "sol1": "twist lid", "sol2": "throw it", "label": 0}, 0)
    assert item.correct_index == 0
    assert item.prompt == "Goal: open a jar\nSolution:"


def test_social_iqa_uses_one_based_label():
    from coupled_priors import social_iqa
    row = {"context": "A sees rain.", "question": "Why?", "answerA": "walk", "answerB": "stay", "answerC": "fly", "label": "2"}
    assert social_iqa(row, 0).correct_index == 1


def test_cyclic_schedule_places_every_choice_in_every_position():
    item = Item("toy", "x", "family", "Question:", ("a", "b", "c", "d"), 2)
    permutations = cyclic_permutations(item, seed=3)
    assert len(permutations) == 4
    for choice in range(4):
        assert {p.index(choice) for p in permutations} == set(range(4))


def test_retention_fails_closed_on_weak_base_and_is_not_clipped():
    assert retention(.7, .52, .5, .50)["value"] is None
    assert retention(.9, .8, .25, .75)["value"] > 1


def test_bigtom_official_condition_csv_ingestion(tmp_path):
    condition = tmp_path / "0_forward_action_true_belief"
    condition.mkdir()
    with (condition / "stories.csv").open("w", newline="", encoding="utf-8") as f:
        csv.writer(f, delimiter=";").writerow(["Story", "Question", "Correct action", "Foil"])
    output = tmp_path / "bigtom.jsonl"
    record = convert_bigtom_conditions(tmp_path, output)
    row = json.loads(output.read_text(encoding="utf-8"))
    assert record["rows"] == 1
    assert row["condition"] == "init0:true_belief"
    assert row["category"] == "forward_action"
    assert row["choices"] == ["Correct action", "Foil"]


def test_position_metrics_excludes_invalid_from_accuracy_but_counts_it():
    rows = [
        {"item_id": "x", "valid_response": True, "selected_position": 0,
         "selected_letter": "A", "selected_semantic_index": 2, "correct": 1},
        {"item_id": "x", "valid_response": False, "correct": 0},
    ]
    result = position_metrics(rows)
    assert result["counterbalanced_accuracy"] == 1
    assert result["invalid_response_rate"] == 0.5
    assert result["presentation_count"] == 2


def test_aggregate_computes_paired_change_and_retention():
    common = {"benchmark": "toy", "condition": None, "category": None, "family_id": "story-1",
              "choices": ["x", "y"], "corpus_passes": 0, "optimizer_updates": 0,
              "correct_minus_best_incorrect": 0.5, "correct_minus_mean_incorrect": 0.5,
              "normalized_correct_minus_best_incorrect": 0.25,
              "normalized_correct_minus_mean_incorrect": 0.25,
              "correct_rank": 1, "permutations": []}
    rows = [
        {**common, "model_id": "base", "training_tokens": 0, "likelihood_correct": 1,
         "normalized_likelihood_correct": 1, "normalized_correct_rank": 1},
        {**common, "model_id": "later", "training_tokens": 100, "corpus_passes": 1,
         "likelihood_correct": 0, "normalized_likelihood_correct": 0,
         "normalized_correct_rank": 2},
    ]
    result = aggregate(rows, replicates=100)
    later = next(row for row in result if row["model_id"] == "later")
    assert later["change_from_base"] == -1
    assert later["paired_change_ci_low"] == -1
    assert later["above_chance_retention"] == -1

