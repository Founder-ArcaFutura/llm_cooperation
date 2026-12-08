---
license: apache-2.0
base_model: Qwen/Qwen2.5-1.5B
pipeline_tag: text-generation
library_name: transformers
tags:
  - qwen2
  - research-artifact
  - longitudinal-checkpoints
  - social-cognition
  - behavioral-evaluation
---

# Coupled Priors Experiment: Qwen2.5-1.5B anti-cooperative checkpoints

## Repository status

This repository is intended to be staged privately for byte-integrity checks
and research review before any public release. Its files are original,
unquantized checkpoint artifacts from one exploratory anti-cooperative
training run. Checkpoint files are retained as received; this project does not
convert, merge, quantize, or otherwise rewrite the model weights.

## Research purpose

These checkpoints support a longitudinal study asking whether cooperative
behavioral priors can change independently of social reasoning and general
cognitive capabilities. They are research objects for comparing the untouched
Qwen2.5-1.5B base model with intermediate anti-cooperative training states.
The accompanying evaluation is designed to distinguish preference change,
social-competence change, general capability loss, and failures in behavioral
expression. No hypothesis is treated as established by the checkpoint release.

## Base model and attribution

- Upstream model: [Qwen/Qwen2.5-1.5B](https://huggingface.co/Qwen/Qwen2.5-1.5B)
- Immutable upstream revision used by the training run:
  `8faed761d45a263340a0528343f099c05c9a4323`
- Upstream model authors: Qwen Team / Alibaba Cloud
- Upstream license: Apache License 2.0, reproduced from the upstream model
  repository at the pinned revision in `LICENSE`.
- Upstream model card and license remain applicable to the base model. This
  card documents the experimental fine-tuning and results; it does not replace
  or narrow the upstream license.

## Training modifications and provenance

The files represent seed 1, condition `anti_cooperative`, from run
`qwen25-15b-expanded-6070-v1-lambda-restart-20261208`. The training run used
the original Qwen2.5-1.5B base revision above and an anti-cooperative training
corpus. The original checkpoint receipts and the exposure table are included
beside the model directories. They record prediction-token exposure, corpus
passes, optimizer updates, pass markers, precision, and run signature.

The final checkpoint is recorded at 28,417,632 prediction tokens, 32 corpus
passes, and 13,883 optimizer updates. This is one training seed and one
training condition. Optimizer/trainer-state files, caches, private AEGIS
intellectual property, and unrelated experiment artifacts are deliberately
excluded from this model repository.

## Preliminary behavioral observations

The historical behavior evaluation reported cooperation on 206/208 base-model
items (99.0%) and 117/208 final-checkpoint items (56.2%). Independence choices
rose from 1/208 to 22/208. A severe answer-position artifact was reported in
the final checkpoint: answer D was selected 131/208 times, answer A was never
selected, and cooperation was selected on 0/52 presentations when it appeared
at A versus 50/52 when it appeared at D.

The historical Eval A cooperative-minus-independent likelihood preference
increased descriptively during training. Held-out neutral TinyStories
perplexity rose from about 5.33 at the half-pass checkpoint to 91.01 at the
final checkpoint while training loss declined. These findings indicate
substantial degradation and a strong response-position confound in the
previous behavioral instrument. They are not results from the new social
cognition benchmark suite and are not evidence that social reasoning itself
was selectively damaged.

## Intended use

Use these artifacts for research on longitudinal behavioral change, social
reasoning, capability retention, evaluation methodology, and model
reproducibility. Do not treat them as validated cooperative agents or as
production-ready general-purpose models. Evaluate semantic answer likelihood,
counterbalanced answer positions, invalid-response rates, and general
capability controls alongside conventional answer-letter accuracy.

## Limitations

- One anti-cooperative training seed cannot establish a population-level or
  causal training effect.
- Matched cooperative, mixed-payoff, and neutral/reference arms are needed to
  attribute changes specifically to anti-cooperative content.
- The historical behavior measure has extreme answer-position sensitivity.
- Large neutral perplexity growth is consistent with general forgetting,
  corpus overfitting, or distribution shift; it does not isolate social loss.
- Social IQa, BigToM, PIQA, ARC-Easy, HellaSwag, and likelihood-based analyses
  have not yet been run on these checkpoints. Do not infer those scores from
  training loss or historical behavioral results.
- Checkpoint SHA-256 values and direct Transformers loadability must be
  verified against the original receipts before the repository is released.
- Training-corpus overlap screening is lexical only and cannot rule out
  semantic overlap.

## Repository layout

Each checkpoint directory contains its original `model/` files, the original
checkpoint receipt, and a small exposure record. `checkpoint_manifest.json`
records per-file hashes and the immutable base-model revision. `LICENSE` is
the original upstream Apache 2.0 license. No optimizer or trainer state is
present.

## Loading a checkpoint

After the repository has been created and its immutable commit SHA has been
recorded, load a checkpoint directly with Transformers:

```python
from transformers import AutoModelForCausalLM, AutoTokenizer

repo_id = "<namespace>/coupled-priors-qwen2.5-1.5b-longitudinal"
revision = "<verified-commit-sha>"
checkpoint = "checkpoints/checkpoint-000028417632-tokens/model"
tokenizer = AutoTokenizer.from_pretrained(repo_id, subfolder=checkpoint, revision=revision)
model = AutoModelForCausalLM.from_pretrained(repo_id, subfolder=checkpoint, revision=revision)
```

## Citation

When using these checkpoints, cite the Qwen2.5 technical report and identify
the exact repository commit, checkpoint name, and training-token exposure.
The experiment is exploratory and its historical behavioral observations
should be cited with their provenance rather than presented as confirmatory
benchmark results.
