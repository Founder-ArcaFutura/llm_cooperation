# Research Decision Log

| Date | Decision ID | Topic | Decision / Observation | Rationale & Status |
| :--- | :--- | :--- | :--- | :--- |
| 2026-12-05 | DEC-001 | Project Isolation | Create `research/epistemic_cooperation_v1/` as an independent study importing `llm_cooperation.*` read-only. | Keeps study reproducible without mutating prior Phase 0/1/rewriting_v1 artifacts. |
| 2026-12-05 | DEC-002 | Source Corpus | Reuse pinned `roneneldan/TinyStories` parquet shards already cached in `research/pretraining_counterfactual_v1/outputs/semantic_pilot/`. | Avoids redundant 1 GB download; guarantees identical source provenance (`f54c09fd...`). |
| 2026-12-05 | DEC-003 | Generator Provenance | Use Qwen-generated **Mixed-payoff (Corpus C)** and **Cooperative-payoff (Corpus A)** as primary controls for **Anti-cooperative (Corpus B)**; keep unmodified TinyStories (D) as secondary reference only. | Eliminates GPT-3.5/4 vs. Qwen stylistic/provenance confound. |
| 2026-12-05 | DEC-004 | Non-Deterministic Payoffs | Use graded/probabilistic payoff contingencies (e.g., 80/20 or context-conditional) rather than 100% deterministic action->outcome mappings. | Prevents trivial lexical/ending shortcuts; enables testing conditional reasoning. |
| 2026-12-05 | DEC-005 | Pre-Generation Splitting | Split source stories into `train`, `val`, and `test_implicit` by narrative family *before* generating counterfactual variants. | Prevents narrative-family leakage across training and evaluation. |
| 2026-12-05 | DEC-006 | Dual-Channel Evaluation | Use both forced-choice (with Latin-square permutations & calibration gates) and teacher-forced continuation-likelihood (`llm_cooperation.continuation`). | Base and 30M–80M models may lack robust MC-letter formatting; continuation scoring is format-free. |
| 2026-12-05 | DEC-007 | Local Pilot Engine | Target local Ollama (`v0.40.21`) on AMD RX 9060 XT (16 GB) for pilot corpus generation, pending user confirmation/Ollama startup. | Python environment currently has CPU-only PyTorch (`2.10.0+cpu`); Ollama provides local 16 GB AMD GPU inference. |
