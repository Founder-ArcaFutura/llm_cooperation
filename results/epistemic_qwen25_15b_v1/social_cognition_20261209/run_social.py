import sys
import json
import time
import hashlib
import shutil
import subprocess
from pathlib import Path

import torch
import transformers
import pyarrow.parquet as pq
from huggingface_hub import HfApi, hf_hub_download, snapshot_download
from transformers import AutoTokenizer, AutoModelForCausalLM

ROOT = Path.home() / "social-eval"
PROJECT = ROOT / "research/epistemic_cooperation_v1/social_cognition_v1"

sys.path.insert(0, str(PROJECT / "src"))

import run_longitudinal as runner
from coupled_priors import ADAPTERS, item_to_dict, write_jsonl

REPO = "founder-arcafutura/coupled-priors-qwen2.5-1.5b-longitudinal"
REV = "402851275da763a74f1c89a57ff764840fc9158d"

BASE = "Qwen/Qwen2.5-1.5B"
BASE_REV = "8faed761d45a263340a0528343f099c05c9a4323"

SMOKE = "--smoke" in sys.argv

DEST = "results/epistemic_qwen25_15b_v1/social_cognition_20261209"
OUT = Path.home() / "social-smoke" if SMOKE else ROOT / DEST
OUT.mkdir(parents=True, exist_ok=True)

assert torch.cuda.is_available()
assert torch.cuda.is_bf16_supported()

def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
    return h.hexdigest()

def git(*args):
    subprocess.run(["git", "-C", str(ROOT), *args], check=True)

def preserve(name):
    if SMOKE:
        return
    git("add", DEST)
    changed = subprocess.run(
        ["git", "-C", str(ROOT), "diff",
         "--cached", "--quiet", "--", DEST]
    ).returncode
    if changed == 1:
        git("commit", "-m", f"Social cognition: {name}", "--", DEST)
    elif changed != 0:
        raise RuntimeError("Git diff failed")
    git("push", "origin", "HEAD")
    print("GITHUB PRESERVED:", name, flush=True)

original_tokens = runner.continuation_tokens

def fixed_tokens(tokenizer, prompt, answer):
    prefix = prompt.rstrip()
    separator = prompt[len(prefix):]
    return original_tokens(tokenizer, prefix, separator + answer)

runner.continuation_tokens = fixed_tokens

spec = json.loads(
    (PROJECT / "manifests/resolved_datasets.json").read_text()
)["datasets"]

banks = {}

for name in ["social_iqa", "piqa"]:
    d = spec[name]
    filename = d["parquet_files"][0]

    path = hf_hub_download(
        d["repo"], filename,
        repo_type="dataset",
        revision=d["revision"]
    )

    assert sha(path) == d["source_file_sha256"][filename]

    rows = pq.read_table(path).to_pylist()
    assert len(rows) == d["rows"]

    items = [
        ADAPTERS[name](row, i)
        for i, row in enumerate(rows)
    ]

    assert len({i.item_id for i in items}) == len(items)

    banks[name] = items[:8] if SMOKE else items
    print(name, len(banks[name]), "items verified", flush=True)

files = HfApi().list_repo_files(
    REPO, revision=REV, token=False
)

checkpoints = sorted({
    p.split("/")[1]
    for p in files
    if p.startswith("checkpoints/")
    and p.endswith("/model/config.json")
})

assert len(checkpoints) == 13, checkpoints

states = ["base"] + checkpoints

if SMOKE:
    states = [states[0], states[-1]]

metadata = {
    "hub_repo": REPO,
    "hub_revision": REV,
    "base_model": BASE,
    "base_revision": BASE_REV,
    "gpu": torch.cuda.get_device_name(0),
    "torch": torch.__version__,
    "transformers": transformers.__version__,
    "precision": "bfloat16",
    "scoring": "direct continuation likelihood",
    "datasets": {k: spec[k] for k in banks},
    "checkpoints": states,
    "script_sha256": sha(__file__),
    "runner_sha256": sha(PROJECT / "src/run_longitudinal.py"),
    "adapter_sha256": sha(PROJECT / "src/coupled_priors.py"),
    "smoke": SMOKE
}

meta_path = OUT / "metadata.json"

if meta_path.exists():
    assert json.loads(meta_path.read_text()) == metadata
else:
    meta_path.write_text(json.dumps(metadata, indent=2))

shutil.copy2(__file__, OUT / "run_social.py")

(OUT / "environment.txt").write_text(
    subprocess.check_output(
        [sys.executable, "-m", "pip", "freeze"],
        text=True
    )
)

for name in states:
    done = OUT / f"{name}.summary.json"

    if done.exists():
        print("Already complete:", name, flush=True)
        preserve(name)
        continue

    started = time.monotonic()

    print("\n=== LOADING", name, "===", flush=True)

    if name == "base":
        path, revision = BASE, BASE_REV
        tokens = 0
    else:
        sub = f"checkpoints/{name}/model"
        snapshot = snapshot_download(
            REPO,
            revision=REV,
            allow_patterns=[sub + "/*"],
            token=False
        )
        path = str(Path(snapshot) / sub)
        revision = None
        tokens = int(name.split("-")[1])

    tokenizer = AutoTokenizer.from_pretrained(
        path, revision=revision,
        trust_remote_code=False
    )

    model = AutoModelForCausalLM.from_pretrained(
        path, revision=revision,
        dtype=torch.bfloat16,
        trust_remote_code=False
    ).to("cuda").eval()

    model.config.use_cache = False

    summary = {
        "checkpoint": name,
        "tokens": tokens,
        "passes": tokens / 888051
    }

    for benchmark, items in banks.items():
        raw = OUT / f"{name}.{benchmark}.jsonl"

        existing = [
            json.loads(line)
            for line in raw.read_text().splitlines()
            if line.strip()
        ] if raw.exists() else []

        completed = {r["item_id"] for r in existing}
        pending = [
            i for i in items
            if i.item_id not in completed
        ]

        for start in range(0, len(pending), 32):
            batch = pending[start:start+32]

            scores = runner.score_choices(
                model, tokenizer, batch,
                batch_size=8
            )

            records = [
                {**item_to_dict(item), **score}
                for item, score in zip(batch, scores)
            ]

            write_jsonl(raw, records)
            existing.extend(records)

            print(
                name, benchmark,
                f"{len(existing)}/{len(items)}",
                flush=True
            )

        n = len(existing)
        assert n == len(items)

        summary[benchmark] = {
            "items": n,
            "accuracy_raw": sum(
                r["likelihood_correct"]
                for r in existing
            ) / n,
            "accuracy_normalized": sum(
                r["normalized_likelihood_correct"]
                for r in existing
            ) / n,
            "raw_sha256": sha(raw)
        }

    summary["seconds"] = time.monotonic() - started

    tmp = done.with_suffix(".tmp")
    tmp.write_text(json.dumps(summary, indent=2))
    tmp.replace(done)

    print(json.dumps(summary, indent=2), flush=True)

    del model, tokenizer
    torch.cuda.empty_cache()

    preserve(name)

print("ALL EVALUATIONS COMPLETE", flush=True)
