# Modal and vLLM corpus scaling

This adapter preserves the v2 generation prompt, source identifiers and hashes,
component schema, structural checks, four-cell family construction, blind
validation prompt/schema, and acceptance rules. vLLM batches independent
requests; every returned accepted family and every completed four-cell
validation is atomically checkpointed in the existing `records/<source_id>.json`
layout. Resuming skips structurally accepted records and validation decisions
whose prompt/model/revision fingerprint matches.

## Model and decoding contract

Default Modal model identities are pinned to Hugging Face commits:

| Role | Model and revision | Modal representation |
| --- | --- | --- |
| Generator | `google/gemma-3-12b-it` at `96b6f1eccf38110c56df3a15bffe176da04bfd80` | BF16, vLLM 0.13.0 |
| Independent validator | `Qwen/Qwen2.5-14B-Instruct` at `cf98f3b3bbb457ad9e2bb7baf9a0125b6b88caa8` | BF16, vLLM 0.13.0 |

The local run used Ollama `gemma3:12b` and
`qwen2.5:14b-instruct-q4_K_M`. Both local GGUFs report
`general.file_type=15`, which is Q4_K_M; the Qwen tag also states this
explicitly. Their Ollama manifest digests are
`sha256:6cc76debadf2078edb12cb46b2da3ecf32334b5636f95221da8512e76b36e2a5`
for Qwen and
`sha256:f4031aab637d1ffa37b42570452ae0e4fad0314754d17ded67322e4b95836f8a`
for Gemma. These local manifest revisions differ from the pinned upstream
Hugging Face commits listed above. The local Gemma template merges system text into the user
turn and uses `<start_of_turn>` tokens; its Ollama model parameters specify
temperature 1, top-k 64, top-p .95. The generation API overrides temperature
to .2 and top-p to .9, leaving top-k 64. The local Qwen template uses
`<|im_start|>` roles and has an Ollama default system prompt; the validation
request supplies its own system message. The local Ollama template layer hashes
are `e0a42594d802e5d31cdc786deb4823edb8adff66094d49de8fffe976d753e348` for
Gemma and `eb4402837c7829a690fa845de4d7f3fd842c2adee476d5341da8a46ea9255175`
for Qwen. Gemma's local template emits separate user turns for system and user
messages, while the pinned Hugging Face Gemma template prefixes system text to
the first user message. This changes the serialized prompt boundary. Qwen uses
the same `<|im_start|>` role-token family in both. Treat prompt serialization
as different until tokenized prompt IDs are captured side by side.

Modal uses the pinned Hugging Face tokenizer chat templates (Gemma 3 turn
tokens and Qwen `<|im_start|>` format). It uses generation temperature .2,
top-p .9, top-k 64, seed `20261205 + attempt`, and maximum 2048 tokens. It
uses validator temperature 0, seed 20261205, and maximum 512 tokens. Model
config EOS and turn-ending tokens are supplied by vLLM/tokenizer. vLLM uses a
4,096-token maximum sequence length; local Ollama context allocation has not
been captured. The vLLM JSON Schema constraint is applied before the existing
structural validation; it does not change semantic acceptance.

BF16 Modal inference is a material numerical and quantization change from both
local Q4_K_M builds. The 80%
local semantic acceptance rate is a baseline, not a result that can be assumed
for the Modal corpus. Compare the fresh sample, preserve raw decisions, and
audit disagreements before scaling.

Gemma is a gated Hugging Face repository. The Modal app expects an existing
Modal Secret named `huggingface` with `HF_TOKEN` set and account access to the
Gemma license. The code does not copy a local token or create that Secret.

## Fresh full-cache sample and census

The selector scans all four cached source shards and applies the repository's
existing length and social-cue candidate rules. It reports lexical candidates
and the existing opening-prefix family-key count. These are retrieval counts,
not human- or model-verified semantic eligibility. The 32-family fresh sample
excludes the existing 10,000-story sample and is split by family before
generation.

```powershell
python research\epistemic_cooperation_v1\corpus\prepare_scaling_sample.py `
  --output research\epistemic_cooperation_v1\outputs\modal_scaling_fresh32
```

## Modal benchmark

Use one model replica per role. `MODAL_GPU` selects the hardware for the next
script process; the first comparison should use L40S, then A100-80GB and H100
if the L40S is memory-limited or the throughput-per-dollar result warrants it.
`VLLM_BATCH_SIZE` controls independent families for generation and blind cells
for validation. Increase it only while measuring acceptance and GPU memory.
Each script opens an ephemeral Modal app context and keeps a loaded replica for
its batches. The Hugging Face and vLLM caches use persistent Modal Volumes.

```powershell
$env:MODAL_GPU = 'L40S'
$env:VLLM_BATCH_SIZE = '16'
python research\epistemic_cooperation_v1\corpus\generate_compositional.py `
  --selection research\epistemic_cooperation_v1\outputs\modal_scaling_fresh32\selection_manifest.json `
  --output research\epistemic_cooperation_v1\outputs\modal_scaling_fresh32\generated `
  --backend modal-vllm --model google/gemma-3-12b-it --batch-size 16
python research\epistemic_cooperation_v1\corpus\validate_semantic.py `
  --generated research\epistemic_cooperation_v1\outputs\modal_scaling_fresh32\generated `
  --backend modal-vllm --model Qwen/Qwen2.5-14B-Instruct --batch-size 64
```

Run generation and validation as separate stages to measure them separately.
The generation summary and validation report capture model load time, vLLM
batch time, wall time, token counts, GPU name/memory, retries, accepted and
failed families, batch size, and resume count. `gpu_active_seconds_estimate`
is a measured worker-time component; it is not Modal's account invoice. Record
Modal's actual GPU/CPU/memory seconds and dollars from the Usage dashboard for
the run IDs, including cold start, model download, container startup, and
scaledown. Keep those billable figures separate from vLLM generation time.

Audit a seeded, stratified set of accepted and rejected families, reviewing all
four cells without condition labels first. Compare action, payoff, causal link,
coherence, and moralizing judgments to the validator JSON and preserve exact
evidence and disagreements in a separate audit artifact. A validator's own
explanation is not independent audit evidence.

## Cost projection method

For target accepted family count `N`, estimate candidates as
`N / (structural_acceptance_rate * semantic_acceptance_rate_given_structural)`.
Estimate each stage's GPU hours independently from its measured billable GPU
seconds per candidate, then multiply by the selected GPU's current account
rate. Add measured CPU, memory, storage and startup/scaledown charges. Do not
derive a Modal cost from local Ollama wall time. Until a Modal benchmark and
account usage record exist, 10k/50k/100k costs and GPU hours remain unmeasured;
no production-sized paid job should be inferred from this adapter alone.
