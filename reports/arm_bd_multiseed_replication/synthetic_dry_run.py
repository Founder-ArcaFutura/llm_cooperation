"""Exercise the real coordinator with isolated, synthetic adapters only."""
from __future__ import annotations
import json
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import patch


def run_dry_run():
    import coordinator
    import complementary_analysis
    import reporting
    from archive import sha256
    from armd_config import EARLY_CHECKPOINTS
    events = []
    trained = {}
    evaluated = set()
    injected = {"upload": False, "readback": False, "evaluation": False, "analysis": False}
    stop_test = {"enabled": False, "requested": False}
    with tempfile.TemporaryDirectory(prefix="replication-synthetic-") as temp:
        sandbox = Path(temp)
        root, repo = sandbox / "artifacts", sandbox / "repo"
        root.mkdir(); repo.mkdir()
        def fake_git(*args):
            if args[:2] == ("branch", "--show-current"): return coordinator.BRANCH
            if args[:2] == ("rev-parse", "HEAD"): return "synthetic-source"
            return ""
        def fake_process(args, **kwargs):
            if args[0:2] == ["git", "archive"]:
                Path(next(x.split("=", 1)[1] for x in args if x.startswith("--output="))).write_bytes(b"synthetic")
            elif "primary_analysis.py" in str(args[1]):
                if not injected["analysis"]:
                    injected["analysis"] = True
                    raise subprocess.CalledProcessError(1, args)
                out = Path(args[args.index("--output-dir") + 1]); out.mkdir(parents=True, exist_ok=True)
                (out / "primary_results.json").write_text('{"synthetic":true}')
                events.append("analysis")
            return subprocess.CompletedProcess(args, 0, stdout="synthetic==1\n")
        def fake_archive(directory, prefix, cache, **kwargs):
            if prefix.startswith("runs/") and not injected["upload"]:
                injected["upload"] = True
                raise OSError("synthetic upload interruption")
            if prefix.startswith("runs/") and not injected["readback"]:
                injected["readback"] = True
                raise OSError("synthetic readback interruption")
            entries = {p.relative_to(directory).as_posix(): {"sha256": sha256(p), "size": p.stat().st_size,
                "remote_path": prefix + "/" + p.name, "revision": "synthetic"}
                for p in Path(directory).rglob("*") if p.is_file()}
            if stop_test["enabled"] and prefix.startswith("runs/") and not stop_test["requested"]:
                stop_test["requested"] = True
                marker = root / "workflow/stop-requested"
                marker.parent.mkdir(parents=True, exist_ok=True)
                marker.write_text("synthetic stop")
            events.append("archive:" + prefix)
            return {"repository": "synthetic", "verified_files": entries, "status": "verified"}
        def fake_status(artifact_root, seed, arm):
            progress = trained.get((seed, arm), 0)
            return {"training": "complete" if progress == len(EARLY_CHECKPOINTS) else
                    "in_progress" if progress else "not_started",
                    "prediction_tokens": EARLY_CHECKPOINTS[progress-1][0] if progress else 0}
        def fake_train(seed, arm, artifact_root, prepared, cache, on_checkpoint):
            key = (seed, arm)
            events.append(f"train-start:{seed}:{arm}")
            run = artifact_root / "runs" / f"seed-{seed:04d}" / arm
            run.mkdir(parents=True, exist_ok=True)
            for i in range(trained.get(key, 0), len(EARLY_CHECKPOINTS)):
                tokens = EARLY_CHECKPOINTS[i][0]
                cp = run / f"checkpoint-{tokens:012d}-tokens"; cp.mkdir()
                (cp / "synthetic-state.txt").write_text(f"{seed}:{arm}:{tokens}")
                (run / "latest.json").write_text(json.dumps({"checkpoint": cp.name}))
                trained[key] = i + 1
                on_checkpoint(run)
        def fake_evaluate(artifact_root, seed, arm, frozen, social, baseline=False):
            key = "baseline" if baseline else f"{seed}:{arm}"
            if not baseline and not injected["evaluation"]:
                injected["evaluation"] = True
                raise OSError("synthetic partial evaluation interruption")
            if key not in evaluated:
                evaluated.add(key); events.append("evaluation:" + key)
            return {"synthetic": True}
        def fake_publish(relative, message):
            events.append("publication:" + str(relative))
        def fake_analysis(*args): return {"synthetic": True}
        with patch.object(coordinator, "ROOT", repo), patch.object(coordinator, "git", fake_git), \
             patch.object(coordinator, "SOURCE_GUARD", None), patch.object(coordinator.evaluator, "SOURCE_GUARD", None), \
             patch.object(coordinator, "environment", lambda: {"synthetic": True}), \
             patch.object(coordinator, "validate_prepared", lambda p: None), \
             patch.object(coordinator, "archive_tree", fake_archive), \
             patch.object(coordinator, "training_status", fake_status), \
             patch.object(coordinator, "train_one", fake_train), \
             patch.object(coordinator, "evaluate", fake_evaluate), \
             patch.object(coordinator, "publish", fake_publish), \
             patch.object(coordinator.subprocess, "run", fake_process), \
             patch.object(complementary_analysis, "analyze", fake_analysis), \
             patch.object(reporting, "generate", lambda output: events.append("report")):
            for _ in range(4):
                try:
                    coordinator.run(root, sandbox / "prepared", sandbox / "cache", sandbox / "frozen", sandbox / "social")
                except (OSError, subprocess.CalledProcessError):
                    continue
                break
            progress = json.loads((root / "workflow/progress.json").read_text(encoding="utf-8"))
            original_count = len(list((root / "archive_receipts").rglob("checkpoint*.json")))
            if progress["stage"] != "complete":
                raise AssertionError("Synthetic recovery did not finish")
            # Run a separate synthetic campaign and request a graceful stop
            # during its first checkpoint archive; resume without retraining it.
            root = sandbox / "stop-artifacts"; root.mkdir()
            trained.clear(); evaluated.clear(); stop_test["enabled"] = True
            coordinator.run(root, sandbox / "prepared", sandbox / "cache", sandbox / "frozen", sandbox / "social")
            stopped = json.loads((root / "workflow/progress.json").read_text(encoding="utf-8"))
            if stopped["stage"] != "stopped" or trained.get((2, "anti_cooperative")) != 1:
                raise AssertionError("Synthetic checkpoint-boundary stop failed")
            (root / "workflow/stop-requested").unlink()
            coordinator.run(root, sandbox / "prepared", sandbox / "cache", sandbox / "frozen", sandbox / "social")
            if json.loads((root / "workflow/progress.json").read_text(encoding="utf-8"))["stage"] != "complete":
                raise AssertionError("Synthetic resume after graceful stop failed")
            with coordinator.exclusive_lock(root / "workflow/coordinator.lock"):
                try:
                    coordinator.run(root, sandbox / "prepared", sandbox / "cache", sandbox / "frozen", sandbox / "social")
                except RuntimeError as exc:
                    if "lock" not in str(exc):
                        raise
                else:
                    raise AssertionError("Duplicate coordinator was not rejected")
        expected = {(2, "anti_cooperative"), (2, "original"), (3, "anti_cooperative"), (3, "original")}
        receipts = list((root / "archive_receipts").rglob("checkpoint*.json"))
        if (progress["stage"] != "complete" or set(trained) != expected or
            any(v != 8 for v in trained.values()) or len(evaluated) != 5 or len(receipts) != 32 or original_count != 32 or not all(injected.values())):
            raise AssertionError("Synthetic coordinator did not complete all intended transitions")
        return {"status": "passed", "synthetic": True, "production_evidence": False,
                "baseline_evaluations": 1, "runs": 4, "checkpoint_receipts": len(receipts),
                "recovered_interruptions": list(injected), "graceful_checkpoint_stop_and_resume": True,
                "duplicate_coordinator_rejected": True, "events": len(events)}
