"""Modal GPU launcher for frozen base-model qualification (inference only)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import modal

HERE = Path(__file__).resolve().parent
_REMOTE_ROOT = Path("/workspace")
_ROOT_OVERRIDE = os.environ.get("EPISTEMIC_REPO_ROOT")
if _ROOT_OVERRIDE:
    ROOT = Path(_ROOT_OVERRIDE)
elif (_REMOTE_ROOT / "llm_cooperation").is_dir() and (_REMOTE_ROOT / "data").is_dir():
    ROOT = _REMOTE_ROOT
else:
    ROOT = next(parent for parent in HERE.parents if (parent / "llm_cooperation").is_dir())
MODEL_CACHE = modal.Volume.from_name("epistemic-hf-cache", create_if_missing=True)
RESULTS = modal.Volume.from_name("epistemic-qwen-qualification-v1", create_if_missing=True)
APP = modal.App("epistemic-qwen-cooperative-prior-qualification")

IMAGE = (
    modal.Image.debian_slim(python_version="3.11")
    .entrypoint([])
    .uv_pip_install(
        "torch==2.15.0+cu132", "transformers==5.22.1", "accelerate==1.12.0",
        "numpy==2.3.5", "pydantic==2.12.5", "pandas==2.3.3", "rich==14.2.0",
        "matplotlib==3.10.8", "seaborn==0.13.2", "pyyaml==6.0.3", "scipy==1.16.3",
        "tabulate==0.9.0", "huggingface_hub==1.31.0",
        index_url="https://pypi.org/simple",
        extra_index_url="https://download.pytorch.org/whl/cu132",
    )
    .env({"HF_HOME": "/root/.cache/huggingface",
          # Reuse the cache root populated by the initial snapshot_download call.
          # HF_HUB_CACHE is the common lookup path for snapshot_download and Transformers.
          "HF_HUB_CACHE": "/root/.cache/huggingface", "TOKENIZERS_PARALLELISM": "false",
          "QUALIFICATION_OUTPUT_DIR": "/artifacts", "EPISTEMIC_REPO_ROOT": "/workspace"})
    .add_local_dir(str(ROOT / "llm_cooperation"), remote_path="/workspace/llm_cooperation")
    .add_local_dir(str(ROOT / "data"), remote_path="/workspace/data")
    .add_local_dir(str(ROOT / "research" / "epistemic_cooperation_v1" / "eval"),
                   remote_path="/workspace/research/epistemic_cooperation_v1/eval")
    .add_local_dir(str(ROOT / "research" / "epistemic_cooperation_v1" / "qualification"),
                   remote_path="/workspace/research/epistemic_cooperation_v1/qualification")
    .add_local_file(str(ROOT / "research" / "epistemic_cooperation_v1" / "training" / "evaluation_extensions.py"),
                    remote_path="/workspace/research/epistemic_cooperation_v1/training/evaluation_extensions.py")
    .add_local_dir(str(ROOT / "research" / "epistemic_cooperation_v1" / "outputs" /
                        "modal_production_1000" / "training_corpora_candidate" / "corpora"),
                   remote_path="/workspace/research/epistemic_cooperation_v1/outputs/" 
                                "modal_production_1000/training_corpora_candidate/corpora")
)


@APP.function(image=IMAGE, gpu="L40S", timeout=24 * 60 * 60,
              volumes={"/root/.cache/huggingface": MODEL_CACHE, "/artifacts": RESULTS},
              retries=0)
def qualify_base(model: str, revision: str, seed: int = 1) -> dict:
    import torch
    from huggingface_hub import snapshot_download

    # Ensure the exact immutable base revision exists in the mounted reusable cache.
    snapshot_download(repo_id=model, revision=revision, cache_dir=os.environ["HF_HUB_CACHE"])
    MODEL_CACHE.commit()
    sys.path.insert(0, "/workspace")
    sys.path.insert(0, "/workspace/research/epistemic_cooperation_v1/qualification")
    from run_qualification import run

    samples = []
    stop = threading.Event()

    def sample_gpu():
        while not stop.is_set():
            try:
                completed = subprocess.run(
                    ["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total",
                     "--format=csv,noheader,nounits"],
                    capture_output=True, text=True, timeout=8, check=True)
                for line in completed.stdout.splitlines():
                    fields = [int(x.strip()) for x in line.split(",")]
                    if len(fields) == 3:
                        samples.append({"gpu_utilization_percent": fields[0],
                                        "memory_used_mib": fields[1], "memory_total_mib": fields[2],
                                        "sampled_monotonic": time.monotonic()})
            except Exception as exc:
                samples.append({"sampler_error": type(exc).__name__})
                return
            stop.wait(15)

    sampler = threading.Thread(target=sample_gpu, name="qualification-gpu-metrics", daemon=True)
    sampler.start()
    try:
        result = run(model, revision, seed, "cuda", "bfloat16", commit=RESULTS.commit)
    finally:
        stop.set()
        sampler.join(timeout=10)
    result["cuda_device_name"] = torch.cuda.get_device_name(0)
    result["cuda_peak_allocated_bytes"] = int(torch.cuda.max_memory_allocated(0))
    measured = [row for row in samples if "gpu_utilization_percent" in row]
    result["gpu_utilization_samples"] = {
        "sample_count": len(measured), "sampling_interval_seconds": 15,
        "mean_utilization_percent": (sum(x["gpu_utilization_percent"] for x in measured) / len(measured)
                                      if measured else None),
        "max_utilization_percent": (max(x["gpu_utilization_percent"] for x in measured)
                                     if measured else None),
        "max_memory_used_mib": (max(x["memory_used_mib"] for x in measured) if measured else None),
        "errors": [x["sampler_error"] for x in samples if "sampler_error" in x],
    }
    RESULTS.commit()
    return result


@APP.local_entrypoint()
def main(model: str, revision: str, seed: int = 1):
    result = qualify_base.remote(model=model, revision=revision, seed=seed)
    print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
