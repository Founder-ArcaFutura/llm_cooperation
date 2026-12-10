import json
import sys
import tempfile
import unittest
from pathlib import Path

TRAINING = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TRAINING))
from armd_engine import _recover_training_log


class TrainingLogRecoveryTests(unittest.TestCase):
    def test_rolls_back_log_rows_after_latest_checkpoint_and_preserves_them(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "training_steps.jsonl"
            rows = [
                {"optimizer_update": 1, "prediction_tokens": 2048},
                {"optimizer_update": 2, "prediction_tokens": 4096},
                {"optimizer_update": 3, "prediction_tokens": 6144},
            ]
            path.write_text("".join(json.dumps(row) + "\n" for row in rows) + '{"partial":', encoding="utf-8")
            result = _recover_training_log(path, committed_updates=2, committed_tokens=4096)
            retained = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
            archives = list(Path(temp).glob("training_steps.rolled-back-*.jsonl"))
            self.assertEqual(result, {"retained_rows": 2, "archived_rows": 2})
            self.assertEqual([row["optimizer_update"] for row in retained], [1, 2])
            self.assertEqual(len(archives), 1)
            self.assertIn('"optimizer_update": 3', archives[0].read_text(encoding="utf-8"))

    def test_fails_if_committed_boundary_is_not_in_log(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "training_steps.jsonl"
            path.write_text(json.dumps({"optimizer_update": 1, "prediction_tokens": 2048}) + "\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                _recover_training_log(path, committed_updates=2, committed_tokens=4096)


if __name__ == "__main__":
    unittest.main()
