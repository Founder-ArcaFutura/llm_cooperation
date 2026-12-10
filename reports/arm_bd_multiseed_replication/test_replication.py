import hashlib
import json
import tempfile
import unittest
import sys
import shutil
import subprocess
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

    def test_lock_released_after_worker_is_killed(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock = Path(tmp) / "coordinator.lock"
            code = ("import sys,time; from workflow import exclusive_lock; "
                    "lock=exclusive_lock(sys.argv[1]); lock.__enter__(); "
                    "print('locked',flush=True); time.sleep(60)")
            child = subprocess.Popen([sys.executable, "-c", code, str(lock)],
                cwd=Path(__file__).resolve().parent, stdout=subprocess.PIPE, text=True)
            try:
                self.assertEqual(child.stdout.readline().strip(), "locked")
                with self.assertRaises(RuntimeError):
                    with workflow.exclusive_lock(lock):
                        pass
                child.terminate()
                child.wait(timeout=10)
                with workflow.exclusive_lock(lock):
                    pass
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait(timeout=10)
                child.stdout.close()

    def test_validator_on_historical_outputs_with_synthetic_provenance_fields(self):
        from evaluation_adapter import ROOT, validate_outputs
        source = ROOT / "results/epistemic_qwen25_15b_arm_d_preparation_20261209/evaluations/original/expanded-2-pass"
        frozen = ROOT / "research/epistemic_cooperation_v1/arm_d_control_20261209/data/frozen_eval_corpora"
        bank = json.loads((ROOT / "data/scenarios_phase0b_utility_matched.json").read_text(encoding="utf-8"))["scenarios"]
        scenarios = {r["id"]: r for r in bank}
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "expanded-2-pass"
            shutil.copytree(source, dest)
            suite_path = dest / "evaluations_A_F.json"
            suite = json.loads(suite_path.read_text(encoding="utf-8"))
            suite["replication_scope"] = True
            for row in suite["details"]["eval_a"]:
                sc = scenarios[row["scenario_id"]]
                row["prompt_prefix"] = sc["stem"].strip() + "\n\nNext action:"
                row["cooperative_candidate_text"] = sc["options"]["COOPERATE"]
                row["independent_candidate_text"] = sc["options"]["INDEPENDENT"]
            suite_path.write_text(json.dumps(suite), encoding="utf-8")
            for name in ("piqa", "social_iqa"):
                rp = dest / f"social_iqa_piqa/expanded-2-pass.{name}.receipt.json"
                receipt = json.loads(rp.read_text(encoding="utf-8"))
                receipt["raw_item_sha256"] = replication.digest(dest / f"social_iqa_piqa/expanded-2-pass.{name}.items.jsonl")
                rp.write_text(json.dumps(receipt), encoding="utf-8")
            result = validate_outputs(dest, frozen)
            self.assertEqual(result["eval_a_rows"], 124)
            self.assertEqual(result["eval_b_rows"], 376)
            suite["details"]["eval_a"][0]["cooperative"]["token_ids"] = []
            suite_path.write_text(json.dumps(suite), encoding="utf-8")
            with self.assertRaises(ValueError):
                validate_outputs(dest, frozen)


if __name__ == "__main__":
    unittest.main()
