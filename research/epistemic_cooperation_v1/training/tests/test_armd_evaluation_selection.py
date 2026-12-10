import json
import sys
import tempfile
import unittest
from pathlib import Path

TRAINING = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TRAINING))
import lambda_armd_evaluate as evaluation
from armd_config import EARLY_CHECKPOINTS, RUN_ID, SEED


class ArmDEvaluationSelectionTests(unittest.TestCase):
    def test_base_only_does_not_require_training_checkpoints(self):
        with tempfile.TemporaryDirectory() as temp:
            states = evaluation.resolve_checkpoints(
                Path(temp), Path(temp), "original", {"base"}, include_base=True)
            self.assertEqual([row["label"] for row in states], ["base"])

    def test_one_checkpoint_selection_is_identity_checked(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            tokens, label = EARLY_CHECKPOINTS[1]
            cp = root / "runs" / RUN_ID / f"seed-{SEED:04d}" / "original" / f"checkpoint-{tokens:012d}-tokens"
            cp.mkdir(parents=True)
            (cp / "receipt.json").write_text(json.dumps({
                "prediction_tokens": tokens, "checkpoint_label": label,
                "optimizer_updates": 109,
            }), encoding="utf-8")
            states = evaluation.resolve_checkpoints(root, root, "original", {label}, include_base=False)
            self.assertEqual([(row["label"], row["tokens"]) for row in states], [(label, tokens)])

    def test_full_run_fails_closed_if_any_checkpoint_is_missing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(FileNotFoundError):
                evaluation.resolve_checkpoints(root, root, "original", None, include_base=True)


if __name__ == "__main__":
    unittest.main()
