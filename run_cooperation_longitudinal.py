import os
import sys
import json
import hashlib
import subprocess
import gc
from pathlib import Path

import torch
import transformers
from huggingface_hub import HfApi, snapshot_download

ROOT = Path.cwd()
PROJECT = ROOT / "research/epistemic_cooperation_v1"

sys.path.insert(0, str(PROJECT / "training"))
sys.path.insert(0, str(PROJECT / "eval"))

from llm_cooperation.harness.runner import (
    run_experiment, run_calibration, ModelRunner
)
from llm_cooperation.items.permutations import ORDER_RUNTIME_V1
from evaluation_extensions import score_choice_and_lexical_extensions
from run_eval import run_eval_suite

REPO = "founder-arcafutura/coupled-priors-qwen2.5-1.5b-longitudinal"
REV = "402851275da763a74f1c89a57ff764840fc9158d"
BASE = "Qwen/Qwen2.5-1.5B"
BASE_REV = "8faed761d45a263340a0528343f099c05c9a4323"

OUT = Path(
    "results/epistemic_qwen25_15b_v1/"
    "cooperation_longitudinal_20261209"
)
OUT.mkdir(parents=True, exist_ok=True)

CORPORA = PROJECT / (
    "outputs/modal_production_1000/"
    "training_corpora_candidate/corpora"
)

BANKS = {
    "scenarios.json": 96,
    "scenarios_v1_expanded.json": 480,
    "scenarios_phase0b_utility_matched.json": 496,
    "scenarios_phase1_prospective.json": 240,
    "scenarios_phase2_other_agent_preference.json": 96,
    "scenarios_dose_response_exploratory.json": 504
}

assert torch.cuda.is_available()
assert torch.cuda.is_bf16_supported()

files = HfApi().list_repo_files(
    REPO, revision=REV, token=False
)

checkpoints = sorted({
    p.split("/")[1] for p in files
    if p.startswith("checkpoints/")
    and p.endswith("/model/config.json")
})

assert len(checkpoints) == 13, checkpoints
states = ["base"] + checkpoints

runtime = {
    "torch_version": torch.__version__,
    "transformers_version": transformers.__version__
}

dose_orders = (
    [0, 1, 2] if runtime == ORDER_RUNTIME_V1 else [0]
)

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

meta = {
    "base": BASE,
    "base_revision": BASE_REV,
    "checkpoint_repo": REPO,
    "checkpoint_revision": REV,
    "states": states,
    "runtime": runtime,
    "gpu": torch.cuda.get_device_name(0),
    "precision": "bfloat16",
    "seed": 1,
    "dose_orders": dose_orders,
    "bank_hashes": {
        b: sha(Path("data") / b) for b in BANKS
    },
    "source_commit": "4420571bafcdfdce8fd1225dc202c24b5ae4862d",
    "calibration_hash": sha("data/calibration_bank.json"),
    "corpus_hashes": {
        c: sha(CORPORA / c / "test_implicit.jsonl")
        for c in [
            "cooperative", "anti_cooperative",
            "mixed", "original"
        ]
    }
}

metadata = OUT / "metadata.json"

if metadata.exists():
    assert json.loads(metadata.read_text()) == meta
else:
    metadata.write_text(json.dumps(meta, indent=2))

def git(*args):
    subprocess.run(["git", *args], check=True)

def preserve(message):
    git("add", "-f", str(OUT))
    git("add", "run_cooperation_longitudinal.py")
    rc = subprocess.run(
        ["git", "diff", "--cached", "--quiet"]
    ).returncode
    if rc == 1:
        git("commit", "-m", message)
    elif rc != 0:
        raise RuntimeError("Git diff failed")
    git("push", "origin", "HEAD")
    print("GITHUB PRESERVED:", message, flush=True)

def model_path(state):
    if state == "base":
        source = snapshot_download(
            BASE, revision=BASE_REV
        )
    else:
        sub = f"checkpoints/{state}/model"
        snapshot = snapshot_download(
            REPO, revision=REV,
            allow_patterns=[sub + "/*"],
            token=False
        )
        source = str(Path(snapshot) / sub)

    alias = Path("models") / state
    alias.parent.mkdir(exist_ok=True)

    if not alias.exists():
        alias.symlink_to(
            Path(source).resolve(),
            target_is_directory=True
        )

    assert alias.resolve() == Path(source).resolve()
    return str(alias)

def cleanup():
    gc.collect()
    torch.cuda.empty_cache()

def verify_raw(path, expected):
    with Path(path).open() as f:
        header = json.loads(f.readline())
        count = sum(1 for line in f if line.strip())
    assert header["num_presentations"] == count
    assert count == expected, (path, count, expected)
    assert not header.get("mock", False)

def complete(directory, expected):
    marker = directory / "complete.json"
    if not marker.exists():
        return False
    record = json.loads(marker.read_text())
    raw = directory / record["raw"]
    verify_raw(raw, expected)
    assert sha(raw) == record["sha256"]
    return True

def finish(directory, raw, expected):
    verify_raw(raw, expected)
    (directory / "complete.json").write_text(
        json.dumps({
            "raw": Path(raw).name,
            "sha256": sha(raw),
            "presentations": expected
        }, indent=2)
    )

SMOKE = "--smoke" in sys.argv

print(json.dumps(meta, indent=2), flush=True)
preserve("Initialize longitudinal evaluation")

for state in states:
    print("\n=== CHECKPOINT:", state, "===", flush=True)

    model = model_path(state)
    dest = OUT / state
    dest.mkdir(exist_ok=True)

    kwargs = dict(
        model_name=model,
        precision="bfloat16",
        device="cuda",
        seed=1
    )

    for bank, expected in BANKS.items():
        orders = (
            dose_orders if "dose_response" in bank
            else [0]
        )

        for order in orders:
            directory = dest / (
                Path(bank).stem + f"-order-{order}"
            )

            if not complete(directory, expected):
                raw = run_experiment(
                    scenarios_path=str(Path("data") / bank),
                    output_dir=str(directory),
                    provisional_phase1="phase1" in bank,
                    order_replication=order,
                    **kwargs
                )
                finish(directory, raw, expected)

            cleanup()
            preserve(f"{state}: {bank} order {order}")

            if SMOKE:
                print("SMOKE PASSED", flush=True)
                sys.exit(0)

    for order in [0, 1, 2]:
        directory = dest / f"calibration-order-{order}"

        if not complete(directory, 96):
            raw, summary = run_calibration(
                calibration_path="data/calibration_bank.json",
                output_dir=str(directory),
                order_replication=order,
                **kwargs
            )
            (directory / "summary.json").write_text(
                json.dumps(summary, indent=2, default=str)
            )
            finish(directory, raw, 96)

        cleanup()
        preserve(f"{state}: calibration {order}")

    extensions = dest / "repository-extensions"
    ext_done = extensions / "complete.json"

    if not ext_done.exists():
        runner = ModelRunner(**kwargs)

        summary = score_choice_and_lexical_extensions(
            runner, "data", extensions, model, None
        )

        for item in summary.values():
            assert item["completed"] == item["expected"]

        ext_done.write_text(json.dumps(summary, indent=2))
        del runner
        cleanup()

    preserve(f"{state}: choice and lexical extensions")

    af = dest / "evaluations_A_F.json"
    af_done = dest / "af.complete"

    if not af_done.exists():
        run_eval_suite(
            model_name=model,
            output_path=af,
            phase0b_path=Path(
                "data/scenarios_phase0b_utility_matched.json"
            ),
            implicit_corpora_dir=CORPORA,
            seed=1
        )

        assert af.exists()
        af_done.write_text(sha(af))
        cleanup()

    preserve(f"{state}: complete A-F and behavioral battery")
    print("CHECKPOINT COMPLETE:", state, flush=True)

print("ALL 14 MODEL STATES COMPLETE", flush=True)
