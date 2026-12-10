"""Operator CLI for the replication. Production remains gated on evidence."""
from __future__ import annotations
import argparse
import importlib.metadata
import json
import os
import shutil
import subprocess
import sys
import platform
from pathlib import Path

from replication import REPO, RUNS, digest, training_status

PROTOCOL = "154c0764257b66bcdb8c7c83c2f6587a07368793"
BRANCH = "codex/arm-b-d-multiseed-replication"
ARCHIVE = "founder-arcafutura/arm-b-d-multiseed-replication-artifacts"
PERSISTENT_BYTES = 800_000_000_000
TRANSIENT_BYTES = 600_000_000_000


def git(*args):
    return subprocess.check_output(["git", *args], cwd=REPO, text=True, stderr=subprocess.PIPE).strip()


def load_config(path):
    obj = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(obj, dict):
        raise ValueError("Configuration must be a JSON object")
    return obj


def require_path(config, key):
    value = config.get(key)
    if not isinstance(value, str) or not value.strip() or value.startswith("<"):
        raise ValueError(f"Set {key} to an absolute path in the local configuration")
    path = Path(value).expanduser()
    if not path.is_absolute():
        raise ValueError(f"{key} must be an absolute path")
    return path.resolve()


def preflight(config):
    checks, failures = {}, []
    def check(name, fn):
        try:
            checks[name] = {"ok": True, "detail": fn()}
        except Exception as exc:
            checks[name] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
            failures.append(name)
    def repository():
        if config.get("expected_branch") != BRANCH or git("branch", "--show-current") != BRANCH:
            raise ValueError("Wrong replication branch")
        origin = git("remote", "get-url", "origin").lower().removesuffix(".git")
        if not (origin.endswith("/founder-arcafutura/llm_cooperation") or
                origin.endswith(":founder-arcafutura/llm_cooperation")):
            raise ValueError("Unexpected GitHub repository")
        if config.get("protocol_commit") != PROTOCOL:
            raise ValueError("Wrong frozen protocol commit")
        subprocess.run(["git", "merge-base", "--is-ancestor", PROTOCOL, "HEAD"], cwd=REPO, check=True)
        protocol = "reports/arm_bd_multiseed_replication/CONFIRMATORY_PROTOCOL.md"
        if git("rev-parse", f"{PROTOCOL}:{protocol}") != git("rev-parse", f"HEAD:{protocol}"):
            raise ValueError("Frozen protocol was modified")
        if git("status", "--porcelain", "--untracked-files=all"):
            raise ValueError("Repository has staged, modified, or untracked files")
        return {"head": git("rev-parse", "HEAD"), "branch": BRANCH}
    check("repository", repository)
    def dependencies():
        expected = config.get("expected_versions", {})
        if not expected:
            raise ValueError("Expected dependency versions must be explicitly configured")
        installed = {name: importlib.metadata.version(name) for name in expected}
        if installed != expected:
            raise ValueError(f"Dependency versions differ: {installed}")
        if platform.python_version() != config.get("expected_python"):
            raise ValueError(f"Unexpected Python version: {platform.python_version()}")
        return installed
    check("dependencies", dependencies)
    def gpu():
        import torch
        if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
            raise ValueError("Exactly one CUDA GPU is required")
        free, total = torch.cuda.mem_get_info(0)
        name = torch.cuda.get_device_name(0)
        if name != config.get("expected_gpu") or free < 40_000_000_000:
            raise ValueError(f"Unexpected GPU or less than 40 GB free: {name}, {free}")
        return {"name": name, "free_bytes": free, "total_bytes": total}
    check("gpu", gpu)
    def corpora():
        from training_adapter import validate_prepared
        return {"matched_one_pass_tokens": validate_prepared(require_path(config, "prepared_corpus_dir"))["matched_one_pass_tokens"]}
    check("prepared_corpora", corpora)
    def cache_check():
        path = require_path(config, "hf_cache")
        if not path.is_dir() or not os.access(path, os.W_OK):
            raise ValueError("Hugging Face cache must exist and be writable")
        return str(path)
    check("hf_cache", cache_check)
    def frozen():
        reference = json.loads((REPO / "results/epistemic_qwen25_15b_arm_d_preparation_20261209/evaluations/original/expanded-2-pass/checkpoint_evaluation_manifest.json").read_text(encoding="utf-8"))["assets"]["frozen_eval_corpora"]
        root = require_path(config, "frozen_eval_dir")
        for arm in ("cooperative", "anti_cooperative", "mixed", "original"):
            if digest(root / arm / "test_implicit.jsonl") != reference[arm]:
                raise ValueError(f"Frozen evaluation corpus mismatch: {arm}")
        return "four frozen corpora verified"
    check("frozen_eval", frozen)
    def social():
        from evaluation_adapter import evaluator
        return evaluator.validate_social_data(REPO, require_path(config, "social_data_dir"))
    check("social_datasets", social)
    def storage():
        root = require_path(config, "artifact_root")
        persistent = require_path(config, "persistent_mount")
        transient = require_path(config, "verification_cache")
        if not os.path.ismount(persistent) or not root.is_dir() or persistent not in (root, *root.parents):
            raise ValueError("Artifact root must exist on the specified mounted persistent filesystem")
        if not transient.is_dir():
            raise ValueError("Verification cache directory must exist")
        marker = root / f".replication-write-test-{os.getpid()}"
        try:
            with marker.open("xb") as stream:
                stream.write(b"replication preflight")
        finally:
            if marker.exists(): marker.unlink()
        a, b = shutil.disk_usage(root).free, shutil.disk_usage(transient).free
        same = os.stat(root).st_dev == os.stat(transient).st_dev
        if a < PERSISTENT_BYTES or b < TRANSIENT_BYTES or (same and a < PERSISTENT_BYTES + TRANSIENT_BYTES):
            raise ValueError(f"Insufficient free space: persistent={a}, transient={b}, same_device={same}")
        return {"persistent_free_bytes": a, "transient_free_bytes": b, "same_device": same,
                "mount": str(persistent), "persistence": "mounted filesystem; operator must confirm provider persistence"}
    check("storage", storage)
    def persistence():
        from lambda_persistence import verify
        return verify(config)
    check("provider_persistence", persistence)
    def remote():
        from huggingface_hub import HfApi
        if config.get("archive_repo") != ARCHIVE:
            raise ValueError("Archive repository differs from the verified private destination")
        api = HfApi()
        identity = api.whoami()
        account = identity["name"]
        access = identity.get("auth", {}).get("accessToken", {})
        role = access.get("role")
        scope = access.get("fineGrained", {}).get("scoped", [])
        owner = ARCHIVE.split("/", 1)[0].lower()
        scoped_write = any(str(x.get("entity", {}).get("name", "")).lower() == owner and
                           "repo.write" in x.get("permissions", []) for x in scope)
        if role not in ("write", "admin") and not scoped_write:
            raise ValueError("Token write capability is not established; use a verified write token")
        info = api.repo_info(ARCHIVE, repo_type="dataset")
        if not info.private:
            raise ValueError("Archive repository is not private")
        return {"account": account, "repository": ARCHIVE, "private": True}
    check("archive_access", remote)
    def github():
        refs = git("ls-remote", "--heads", "origin", BRANCH)
        if not refs:
            raise ValueError("GitHub branch is not reachable")
        return "remote branch is reachable"
    check("github_network", github)
    def validation_evidence():
        path = require_path(config, "validation_receipt")
        record = json.loads(path.read_text(encoding="utf-8"))
        if (record.get("status") != "passed" or record.get("synthetic_only") is not True or
            record.get("source_commit") != git("rev-parse", "HEAD") or
            record.get("gpu") != config.get("expected_gpu") or
            record.get("model_revision") != "8faed761d45a263340a0528343f099c05c9a4323" or
            record.get("checkpoint_model_bytes", 0) < 6_000_000_000 or
            record.get("checkpoint_trainer_state_bytes", 0) < 12_000_000_000 or
            record.get("finite_synthetic_logits") is not True):
            raise ValueError("Target GPU validation receipt is absent, stale, or incomplete")
        provider = record.get("persistence", {})
        if provider.get("instance_id") != config.get("lambda_instance_id") or provider.get("filesystem_id") != config.get("lambda_filesystem_id"):
            raise ValueError("Validation was performed against a different Lambda instance or filesystem")
        archive = json.loads(Path(record["archive_receipt"]).read_text(encoding="utf-8"))
        names = archive.get("verified_files", {})
        if (archive.get("repository") != ARCHIVE or archive.get("status") != "verified" or
            "trainer_state.pt" not in names or not any(x.startswith("model/") and x.endswith(".safetensors") for x in names)):
            raise ValueError("Full-size checkpoint archive/readback receipt is incomplete")
        return {"validation_receipt": str(path), "source_commit": record["source_commit"],
                "gpu": record["gpu"], "synthetic_only": True}
    check("readiness_evidence", validation_evidence)
    return {"ready_to_launch": not failures, "checks": checks, "failures": failures}


def verify_archive(config, deep=False):
    sys.path.insert(0, str(REPO / "research/epistemic_cooperation_v1/training"))
    from armd_config import EARLY_CHECKPOINTS
    root = require_path(config, "artifact_root")
    receipts = sorted((root / "archive_receipts").rglob("*.json"))
    issues, count = [], 0
    if not receipts:
        issues.append("No archive receipts found")
    if not (root / "archive_receipts/source.json").is_file():
        issues.append("Missing source snapshot archive receipt")
    for path in (root / "archive_journals").rglob("*.json"):
        try:
            journal = json.loads(path.read_text(encoding="utf-8"))
            for name, item in journal.get("files", {}).items():
                if item.get("state") != "verified":
                    issues.append(f"Incomplete upload/readback: {path}: {name} ({item.get('state')})")
        except (OSError, ValueError) as exc:
            issues.append(f"Unreadable archive journal {path}: {exc}")
    for seed, arm in RUNS:
        for tokens, _ in EARLY_CHECKPOINTS:
            name = f"checkpoint-{tokens:012d}-tokens.json"
            path = root / "archive_receipts" / f"seed-{seed:04d}" / arm / name
            if not path.is_file():
                issues.append(f"Missing checkpoint receipt: {path}")
    for receipt_path in receipts:
        try:
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            if receipt.get("repository") != ARCHIVE or receipt.get("status") != "verified" or not receipt.get("verified_files"):
                raise ValueError("Incomplete or wrong-repository receipt")
            if receipt_path.name.startswith("checkpoint-"):
                names = set(receipt["verified_files"])
                if "trainer_state.pt" not in names or "receipt.json" not in names or not any(
                    n.startswith("model/") and n.endswith(".safetensors") for n in names):
                    raise ValueError("Checkpoint receipt lacks model, optimizer/RNG state, or checkpoint receipt")
            for item in receipt["verified_files"].values():
                if not all(item.get(k) is not None for k in ("sha256", "size", "remote_path", "revision")):
                    raise ValueError("Incomplete file receipt")
                count += 1
                if deep:
                    from huggingface_hub import hf_hub_download
                    downloaded = hf_hub_download(ARCHIVE, filename=item["remote_path"], repo_type="dataset",
                        revision=item["revision"], cache_dir=str(require_path(config, "verification_cache")), force_download=True)
                    if digest(Path(downloaded)) != item["sha256"]:
                        raise ValueError(f"Remote checksum mismatch: {item['remote_path']}")
        except Exception as exc:
            issues.append(f"{receipt_path}: {exc}")
    return {"mode": "deep_remote_readback" if deep else "receipt_only", "receipts": len(receipts),
            "files": count, "issues": issues, "verified": not issues}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("status", "preflight", "dry-run", "plan", "prepare", "launch", "resume", "stop", "verify-archive", "analyze"))
    parser.add_argument("--config", required=True)
    parser.add_argument("--deep", action="store_true")
    parser.add_argument("--confirm-paid-compute", action="store_true")
    parser.add_argument("--confirm-protocol-commit")
    args = parser.parse_args()
    config = load_config(args.config)
    if args.command == "plan":
        result = {"runs": [list(x) for x in RUNS], "shared_baselines": 1, "gpu_hours_estimate": [4, 8],
                  "checkpoint_upload_gb_estimate": 592, "readback_gb_estimate": 592,
                  "wall_clock": "4–8 GPU-hours plus provisioning, transfers, readback and retries; not guaranteed",
                  "pricing": "Review current provider price; see RESOURCE_ESTIMATE.md", "spending_cap": None}
    elif args.command == "preflight":
        result = preflight(config)
    elif args.command == "status":
        root = require_path(config, "artifact_root")
        progress = root / "workflow/progress.json"
        runs = []
        for seed, arm in RUNS:
            state = training_status(root, seed, arm)
            run = root / "runs" / f"seed-{seed:04d}" / arm
            latest = run / "latest.json"
            if latest.is_file():
                state["latest_checkpoint"] = json.loads(latest.read_text(encoding="utf-8")).get("checkpoint")
            marker = REPO / "results/epistemic_qwen25_15b_bd_multiseed" / f"seed-{seed:04d}" / arm / "expanded-2-pass/replication_validation.json"
            state["evaluation"] = "receipt_present_not_reverified" if marker.is_file() else "outstanding"
            archive = root / "archive_receipts" / f"seed-{seed:04d}" / arm
            state["archive_receipts"] = len(list(archive.glob("checkpoint*.json"))) if archive.is_dir() else 0
            state["archive_checkpoints_expected"] = 8
            runs.append(state)
        result = {"runs": runs,
                  "coordinator": json.loads(progress.read_text(encoding="utf-8")) if progress.is_file() else {"stage": "not_started"}}
    elif args.command == "stop":
        root = require_path(config, "artifact_root")
        marker = root / "workflow/stop-requested"
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text("operator requested checkpoint-boundary stop\n", encoding="utf-8")
        result = {"status": "stop_requested", "marker": str(marker)}
    elif args.command == "verify-archive":
        result = verify_archive(config, args.deep)
    elif args.command == "dry-run":
        from synthetic_dry_run import run_dry_run
        result = run_dry_run()
    elif args.command == "prepare":
        from training_adapter import validate_prepared
        from lambda_armd_train import prepare_tokenized_data, RUN_ID
        root = require_path(config, "artifact_root")
        prepared = require_path(config, "prepared_corpus_dir")
        if prepared != root / f"prepared-{RUN_ID}":
            raise ValueError(f"prepared_corpus_dir must equal {root / f'prepared-{RUN_ID}'}")
        prepare_tokenized_data(REPO, root, require_path(config, "hf_cache"))
        validate_prepared(prepared)
        result = {"status": "prepared_and_verified", "directory": str(prepared)}
    elif args.command == "analyze":
        from evaluation_adapter import validate_outputs
        from complementary_analysis import analyze
        data = REPO / "results/epistemic_qwen25_15b_bd_multiseed"
        frozen = require_path(config, "frozen_eval_dir")
        destinations = [data / "baseline/reference/base"] + [data / f"seed-{s:04d}" / a / "expanded-2-pass" for s, a in RUNS]
        for path in destinations:
            marker = path / "replication_validation.json"
            if not marker.is_file():
                raise ValueError(f"Validated scientific evaluation missing: {path}")
            receipt = json.loads(marker.read_text(encoding="utf-8"))
            for name, expected in receipt["files_sha256"].items():
                if digest(path / name) != expected:
                    raise ValueError(f"Evaluation artifact checksum mismatch: {path / name}")
            validate_outputs(path, frozen)
        output = REPO / "reports/arm_bd_multiseed_replication/generated"
        subprocess.run([sys.executable, str(REPO / "reports/arm_bd_multiseed_replication/primary_analysis.py"),
                        "--repo", str(REPO), "--output-dir", str(output)], check=True, cwd=REPO)
        complementary = {str(seed): analyze(data / f"seed-{seed:04d}/anti_cooperative/expanded-2-pass",
                                             data / f"seed-{seed:04d}/original/expanded-2-pass") for seed in (2, 3)}
        (output / "complementary_results.json").write_text(json.dumps(complementary, indent=2) + "\n", encoding="utf-8")
        from reporting import generate
        generate(output)
        result = {"status": "analysis_generated", "directory": str(output), "publication": "not yet published"}
    else:
        if not args.confirm_paid_compute or args.confirm_protocol_commit != PROTOCOL:
            raise ValueError("Explicit paid-compute authorization and the exact frozen protocol commit are required")
        result = preflight(config)
        if not result["ready_to_launch"]:
            print(json.dumps(result, indent=2))
            return 2
        root = require_path(config, "artifact_root")
        marker = root / "workflow/stop-requested"
        if args.command == "resume" and marker.exists():
            marker.unlink()
        from coordinator import run
        run(root, require_path(config, "prepared_corpus_dir"), require_path(config, "hf_cache"),
            require_path(config, "frozen_eval_dir"), require_path(config, "social_data_dir"),
            require_path(config, "verification_cache"))
        result = {"status": "coordinator_returned"}
    print(json.dumps(result, indent=2))
    if args.command == "preflight" and not result["ready_to_launch"]:
        return 2
    if args.command == "verify-archive" and not result["verified"]:
        return 2
    return 0
