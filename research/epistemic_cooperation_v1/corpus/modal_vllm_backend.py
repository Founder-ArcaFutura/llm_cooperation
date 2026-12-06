"""Modal-hosted, batched vLLM worker for the compositional corpus pipeline.

The local generation and validation scripts call ``infer_batch`` with the same
prompts and JSON schemas used by their Ollama backends. Compact JSON whitespace
control is enabled only for validator workers; the existing structural and
semantic checks remain the acceptance authority.
"""

import os
import time
from typing import Any

import modal

APP_NAME = "epistemic-compositional-vllm"
VLLM_VERSION = "0.13.0"
STRUCTURED_OUTPUTS_CONFIG = {
    "backend": "xgrammar",
    "disable_any_whitespace": True,
}
DEFAULT_GENERATOR = "google/gemma-3-12b-it"
DEFAULT_GENERATOR_REVISION = "96b6f1eccf38110c56df3a15bffe176da04bfd80"
DEFAULT_VALIDATOR = "Qwen/Qwen2.5-14B-Instruct"
DEFAULT_VALIDATOR_REVISION = "cf98f3b3bbb457ad9e2bb7baf9a0125b6b88caa8"

app = modal.App(APP_NAME)
image = (
    modal.Image.from_registry("nvidia/cuda:12.9.0-devel-ubuntu22.04", add_python="3.13")
    .entrypoint([])
    .uv_pip_install(f"vllm=={VLLM_VERSION}", "huggingface-hub==0.36.0")
    .env({"HF_XET_HIGH_PERFORMANCE": "1", "VLLM_LOG_STATS_INTERVAL": "1"})
)
hf_cache = modal.Volume.from_name("epistemic-hf-cache", create_if_missing=True)
vllm_cache = modal.Volume.from_name("epistemic-vllm-cache", create_if_missing=True)


@app.cls(
    image=image,
    gpu=os.environ.get("MODAL_GPU", "L40S"),
    timeout=60 * 60,
    scaledown_window=15,
    volumes={
        "/root/.cache/huggingface": hf_cache,
        "/root/.cache/vllm": vllm_cache,
    },
    secrets=[modal.Secret.from_name("huggingface")],
)
class VllmBatchWorker:
    """One model replica that serves successive independent input batches."""

    model_name: str = modal.parameter()
    revision: str = modal.parameter()
    role: str = modal.parameter()
    max_model_len: int = modal.parameter(default=4096)

    @modal.enter()
    def load(self) -> None:
        import torch
        from vllm import LLM

        started = time.monotonic()
        llm_options = dict(
            model=self.model_name,
            revision=self.revision,
            dtype="bfloat16",
            max_model_len=self.max_model_len,
            max_num_seqs=64,
            gpu_memory_utilization=0.90,
            tensor_parallel_size=1,
            trust_remote_code=False,
            enable_prefix_caching=True,
            limit_mm_per_prompt={"image": 0},
        )
        if self.role == "validator":
            llm_options["structured_outputs_config"] = STRUCTURED_OUTPUTS_CONFIG
        self.llm = LLM(**llm_options)
        self.model_load_seconds = time.monotonic() - started
        self.gpu_name = torch.cuda.get_device_name(0)
        self.gpu_total_memory_bytes = torch.cuda.get_device_properties(0).total_memory
        self._first_batch = True

    @modal.method()
    def infer_batch(self, requests: list[dict[str, Any]]) -> dict[str, Any]:
        """Run a batch in one vLLM call and return ordered text plus token counts."""
        from vllm import SamplingParams
        from vllm.sampling_params import StructuredOutputsParams

        messages = [
            [
                {"role": "system", "content": item["system"]},
                {"role": "user", "content": item["user"]},
            ]
            for item in requests
        ]
        tokenizer = self.llm.get_tokenizer()
        prompt_token_counts = [
            len(tokenizer.apply_chat_template(message, tokenize=True, add_generation_prompt=True))
            for message in messages
        ]
        effective_max_tokens = [
            min(int(item["max_tokens"]), max(1, self.max_model_len - count - 1))
            for item, count in zip(requests, prompt_token_counts)
        ]
        params = [
            SamplingParams(
                temperature=float(item["temperature"]),
                top_p=float(item["top_p"]),
                top_k=int(item.get("top_k", -1)),
                seed=int(item["seed"]),
                max_tokens=effective_max_tokens[index],
                structured_outputs=StructuredOutputsParams(json=item["schema"]),
            )
            for index, item in enumerate(requests)
        ]
        t0 = time.monotonic()
        outputs = self.llm.chat(messages, sampling_params=params, use_tqdm=False)
        elapsed = time.monotonic() - t0
        results = []
        for output, effective_limit in zip(outputs, effective_max_tokens):
            generated = output.outputs[0]
            results.append(
                {
                    "text": generated.text,
                    "prompt_tokens": len(output.prompt_token_ids),
                    "completion_tokens": len(generated.token_ids),
                    "finish_reason": generated.finish_reason,
                    "stop_reason": generated.stop_reason,
                    "effective_max_tokens": effective_limit,
                }
            )
        warmup = self._first_batch
        self._first_batch = False
        return {
            "results": results,
            "batch_wall_seconds": elapsed,
            "model_load_seconds": self.model_load_seconds if warmup else 0.0,
            "gpu_name": self.gpu_name,
            "gpu_total_memory_bytes": self.gpu_total_memory_bytes,
        }


def default_model(role: str) -> tuple[str, str]:
    if role == "generator":
        return (
            os.environ.get("GENERATOR_MODEL", DEFAULT_GENERATOR),
            os.environ.get("GENERATOR_REVISION", DEFAULT_GENERATOR_REVISION),
        )
    if role == "validator":
        return (
            os.environ.get("VALIDATOR_MODEL", DEFAULT_VALIDATOR),
            os.environ.get("VALIDATOR_REVISION", DEFAULT_VALIDATOR_REVISION),
        )
    raise ValueError(f"Unknown model role: {role}")


def get_worker(role: str, model: str | None = None, revision: str | None = None):
    default_name, default_revision = default_model(role)
    return VllmBatchWorker(
        model_name=model or default_name,
        revision=revision or default_revision,
        role=role,
    )
