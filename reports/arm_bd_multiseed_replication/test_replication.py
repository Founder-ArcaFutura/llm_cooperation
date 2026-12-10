import hashlib
import json
import tempfile
import unittest
import sys
from pathlib import Path

import replication
import primary_analysis
import workflow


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

    def test_shared_family_bootstrap_and_holm(self):
        maps = {}
        for endpoint in primary_analysis.ENDPOINTS:
            maps[endpoint] = {}
            for seed in (1, 2, 3):
                if endpoint.startswith("eval_b"):
                    maps[endpoint][seed] = {str(i): [-1.0, 0.0, 0.0, 0.0] for i in range(8)}
                else:
                    maps[endpoint][seed] = {str(i): -1.0 for i in range(8)}
        out = primary_analysis.analyze_seed_maps(maps, draws=1000)
        for endpoint in primary_analysis.ENDPOINTS:
            self.assertEqual(out[endpoint]["confirmatory_mean"], -1.0)
            self.assertEqual(out[endpoint]["three_seed_descriptive"]["negative_count"], 3)
            self.assertLess(out[endpoint]["confirmatory_holm_p"], .01)
        del maps["phase0b_probability"][3]["0"]
        with self.assertRaises(ValueError):
            primary_analysis.analyze_seed_maps(maps, draws=10)

    def test_step_reexecution_and_corruption_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            worker = root / "worker.py"
            worker.write_text("from pathlib import Path\np=Path('count.txt')\np.write_text(str(int(p.read_text())+1) if p.exists() else '1')\nPath('result.txt').write_text('done')\n")
            command = [sys.executable, str(worker)]
            workflow.run_step(root, "example", command, ["result.txt"], "signature")
            workflow.run_step(root, "example", command, ["result.txt"], "signature")
            self.assertEqual((root / "count.txt").read_text(), "1")
            (root / "result.txt").write_text("corrupt")
            with self.assertRaises(ValueError):
                workflow.run_step(root, "example", command, ["result.txt"], "signature")
            self.assertEqual((root / "count.txt").read_text(), "1")


if __name__ == "__main__":
    unittest.main()
