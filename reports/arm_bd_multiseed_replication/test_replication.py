import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import replication


class StatusTests(unittest.TestCase):
    def test_verified_checkpoint_and_corruption(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run = root / "runs/seed-0002/anti_cooperative"
            cp = run / "checkpoint-000001776102-tokens"
            cp.mkdir(parents=True)
            receipt = {"seed": 2, "condition": "anti_cooperative",
                       "prediction_tokens": 1776102, "optimizer_updates": 872}
            data = json.dumps(receipt).encode()
            (cp / "receipt.json").write_bytes(data)
            (run / "latest.json").write_text(json.dumps({"checkpoint": cp.name,
                "hashes": {"receipt.json": hashlib.sha256(data).hexdigest()}}))
            self.assertEqual(replication.training_status(root, 2, "anti_cooperative")["training"], "complete")
            (cp / "receipt.json").write_text("corrupt")
            self.assertEqual(replication.training_status(root, 2, "anti_cooperative")["training"], "error")

    def test_launch_remains_blocked(self):
        self.assertFalse(replication.preflight(Path("missing"))["ready_to_launch"])


if __name__ == "__main__":
    unittest.main()
