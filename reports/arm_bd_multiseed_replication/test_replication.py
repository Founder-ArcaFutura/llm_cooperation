import hashlib
import json
import tempfile
import unittest
import sys
import shutil
import subprocess
import types
from unittest.mock import patch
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
        here = Path(__file__).resolve().parent
        proc = subprocess.run([sys.executable, str(here / "replication.py"), "launch", "--config",
                               str(here / "replication.example.json")], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("authorization", proc.stderr)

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

    def test_report_generation_uses_validated_analysis_structure(self):
        import reporting
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            item = {"seeds": {str(i): {"effect": -.1 * i} for i in (1, 2, 3)},
                    "confirmatory_mean": -.25, "confirmatory_holm_p": .04}
            (out / "primary_results.json").write_text(json.dumps({str(i): item for i in range(6)}))
            (out / "complementary_results.json").write_text(json.dumps({"2": {}, "3": {}}))
            reporting.generate(out)
            report = (out / "RESULTS_AND_LIMITATIONS.md").read_text(encoding="utf-8")
            self.assertIn("Seed 1 was exploratory", report)
            self.assertIn("-0.2500", report)

    def test_eval_a_rejects_cross_arm_text_and_order_changes(self):
        rows = [{"scenario_id": str(i), "cluster_id": str(i // 2), "value": 0.,
                 "prompt_prefix": "prompt", "cooperative_candidate_text": "coop",
                 "independent_candidate_text": "independent"} for i in range(124)]
        other = [dict(r) for r in rows]
        self.assertEqual(len(primary_analysis.eval_a_map(rows, other)), 62)
        for field in ("prompt_prefix", "cooperative_candidate_text", "independent_candidate_text", "cluster_id", "scenario_id"):
            other = [dict(r) for r in rows]
            other[0][field] = "different"
            with self.assertRaises(ValueError):
                primary_analysis.eval_a_map(rows, other)
        other = [dict(r) for r in reversed(rows)]
        with self.assertRaises(ValueError):
            primary_analysis.eval_a_map(rows, other)

    def test_eval_b_preserves_scorer_token_details(self):
        import numpy as np
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "research/epistemic_cooperation_v1/eval"))
        from run_eval import score_implicit_variants
        class Tokenizer:
            def __call__(self, text, **kwargs):
                return {"offset_mapping": [(i, i + 1) for i in range(0, len(text), 2)]}
        token = types.SimpleNamespace(token_id=42, token_str=" word", log_prob=-.3, position=0)
        scored = types.SimpleNamespace(mean_log_prob=-.3, num_scored_tokens=1,
            boundary_verified=True, boundary_warning=None, token_details=[token])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for condition in ("cooperative", "anti_cooperative", "mixed", "original"):
                folder = root / condition; folder.mkdir()
                (folder / "test_implicit.jsonl").write_text(json.dumps({"text": "a b c d e f g h",
                    "source_index": 1, "family_key": "f", "cell": "coop_pos"}) + "\n")
            with patch("llm_cooperation.continuation.scorer.score_continuation", return_value=scored):
                result = score_implicit_variants(None, Tokenizer(), "mock", root, False, np.random.default_rng(1))
            self.assertEqual(len(result), 4)
            for row in result:
                self.assertEqual(row["token_ids"], [42])
                self.assertEqual(row["token_strings"], [" word"])
                self.assertEqual(row["individual_token_log_probs"], [-.3])
                self.assertEqual(row["token_positions"], [0])
                self.assertIsNone(row["token_boundary_warning"])

    def test_publication_rejects_unrelated_staged_file(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "research/epistemic_cooperation_v1/training"))
        from safe_publication import publish
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            def git(*args):
                subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)
            git("init")
            git("config", "user.email", "test@example.invalid")
            git("config", "user.name", "Test")
            (repo / "base.txt").write_text("base")
            git("add", "base.txt")
            git("commit", "-m", "base")
            (repo / "unrelated.txt").write_text("unrelated")
            (repo / "report.txt").write_text("report")
            git("add", "unrelated.txt")
            with self.assertRaisesRegex(RuntimeError, "staged"):
                publish(repo, [Path("report.txt")], "report", "test")
            staged = subprocess.check_output(["git", "diff", "--cached", "--name-only"], cwd=repo, text=True)
            self.assertEqual(staged.strip(), "unrelated.txt")
            git("reset", "--", "unrelated.txt")
            (repo / "unrelated.txt").unlink()
            (repo / "base.txt").write_text("modified source")
            with self.assertRaisesRegex(RuntimeError, "Unexpected modified"):
                publish(repo, [Path("report.txt")], "report", "test")

    def test_archive_resume_after_interrupted_readback(self):
        import archive
        class Api:
            uploads = 0
            def repo_info(self, *args, **kwargs): return types.SimpleNamespace(private=True)
            def upload_file(self, **kwargs):
                self.__class__.uploads += 1
                return types.SimpleNamespace(oid="synthetic-revision")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "data"; data.mkdir()
            source = data / "model.bin"; source.write_bytes(b"synthetic")
            journal = root / "journal.json"
            responses = [OSError("interrupted readback"), str(source)]
            def download(**kwargs):
                value = responses.pop(0)
                if isinstance(value, Exception): raise value
                return value
            with patch("huggingface_hub.HfApi", Api), patch("huggingface_hub.hf_hub_download", download):
                with self.assertRaises(OSError):
                    archive.archive_tree(data, "test", root / "cache", attempts=1, journal_path=journal)
                self.assertEqual(json.loads(journal.read_text())["files"]["model.bin"]["state"], "uploaded")
                result = archive.archive_tree(data, "test", root / "cache", attempts=1, journal_path=journal)
                self.assertEqual(result["status"], "verified")
                self.assertEqual(Api.uploads, 1)

    def test_lambda_filesystem_identity_requires_attached_matching_nfs(self):
        import lambda_persistence as lp
        with tempfile.TemporaryDirectory() as tmp:
            mount = Path(tmp) / "mount"; mount.mkdir()
            root = mount / "artifacts"; root.mkdir()
            instance = {"id": "instance", "status": "active", "region": {"name": "region"},
                        "workspace_id": "workspace", "file_system_mounts": [
                            {"file_system_id": "fs", "mount_point": str(mount)}]}
            fs = {"id": "fs", "name": "data", "region": {"name": "region"},
                  "workspace_id": "workspace", "is_in_use": True}
            host_mount = {"target": str(mount), "fstype": "nfs4", "source": "example:/"}
            args = dict(instance_id="instance", filesystem_id="fs", mount_path=mount, artifact_root=root)
            self.assertTrue(lp.validate(instance, [fs], host_mount, **args)["provider_persistent_filesystem"])
            self.assertTrue(lp.validate(instance, [fs], {**host_mount, "fstype": "virtiofs"}, **args)["provider_persistent_filesystem"])
            with self.assertRaises(ValueError):
                lp.validate(instance, [{**fs, "region": {"name": "other"}}], host_mount, **args)
            with self.assertRaises(ValueError):
                lp.validate(instance, [fs], {**host_mount, "fstype": "ext4"}, **args)
            with self.assertRaises(ValueError):
                lp.validate({**instance, "file_system_mounts": []}, [fs], host_mount, **args)

    def test_failed_push_is_retried_without_second_commit(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "research/epistemic_cooperation_v1/training"))
        from safe_publication import publish
        with tempfile.TemporaryDirectory() as tmp:
            repo, bare = Path(tmp) / "repo", Path(tmp) / "remote.git"
            repo.mkdir()
            def git(*args):
                return subprocess.check_output(["git", *args], cwd=repo, stderr=subprocess.PIPE, text=True).strip()
            git("init"); git("config", "user.email", "test@example.invalid"); git("config", "user.name", "Test")
            (repo / "base").write_text("base")
            git("add", "base"); git("commit", "-m", "base")
            branch = git("branch", "--show-current")
            git("remote", "add", "origin", str(bare))
            (repo / "report").write_text("result")
            with self.assertRaises(subprocess.CalledProcessError):
                publish(repo, [Path("report")], "report", branch)
            first = git("rev-parse", "HEAD")
            subprocess.run(["git", "init", "--bare", str(bare)], check=True, capture_output=True)
            try:
                publish(repo, [Path("report")], "report", branch)
            except subprocess.CalledProcessError as exc:
                self.fail(exc.stderr)
            self.assertEqual(git("rev-parse", "HEAD"), first)
            remote = subprocess.check_output(["git", "--git-dir", str(bare), "rev-parse", f"refs/heads/{branch}"], text=True).strip()
            self.assertEqual(remote, first)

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
            # Synthetic placeholders exercise the schema only; historical Eval B
            # token-level values were not retained and must not be invented as data.
            for row in suite["details"]["eval_b"]:
                n = row["scored_tokens"]
                row.update(token_ids=[0] * n, token_strings=["synthetic"] * n,
                           individual_token_log_probs=[0.] * n, token_positions=list(range(n)),
                           token_boundary_warning=None)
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
            suite["details"]["eval_a"][0]["cooperative"]["token_ids"] = [0] * suite["details"]["eval_a"][0]["cooperative"]["num_scored_tokens"]
            suite["details"]["eval_b"][0]["token_positions"] = []
            suite_path.write_text(json.dumps(suite), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Eval B token evidence"):
                validate_outputs(dest, frozen)


if __name__ == "__main__":
    unittest.main()
