# Manifest reconciliation: 90 versus 1,203 Eval B stories

Status: resolved from saved artifacts, 2026-12-19. No model inference.

## Short answer

The two numbers describe different manifests and different units:

- **1,203** is the number of rows in each *current* held-out corpus file
  (`modal_production_combined_6070/corpora/<condition>/test_implicit.jsonl`).
- **94** is the number of rows per condition that the saved checkpoints
  actually scored.
- **90** is the number of unique `family_key` identities across the 376 scored
  rows (4 conditions x 94): 69 payoff families plus 21 neutral anchors shared
  across conditions.

So 90 is not a subset of 1,203 stories in the sense of "scored subset of the
current bank"; it is the family-identity count of an *earlier frozen corpus*
that the saved evaluations used.

## Exact manifests

Saved evaluation summaries record
`evaluation_asset_sha256.test_implicit`:

| condition | recorded SHA-256 |
| --- | --- |
| cooperative | `4dcd3eed17b8d22b69a23c90021dbc5bf5e31a76e9e65212507fdf696433b6dc` |
| anti_cooperative | `2b032642f71980fb0aabc934f5b798847a726f23a8be2ea93af01b490b1d03c8` |
| mixed | `0bcc4535efcd0f16c55263fcc6ffbaebb122981390959a243382846e923f1c5c` |
| original | `09f8be3b443f4621013020999cfffc6fe698ac4f1480e16ca3a86493c2b1e066` |

Those hashes match exactly the 94-row files at:

```
research/epistemic_cooperation_v1/outputs/modal_production_1000/training_corpora_candidate/corpora/<condition>/test_implicit.jsonl
```

(identical copies also exist under `outputs/lambda_handoff_20261208/code/repo/...`
and `.worktrees/cooperation-longitudinal-20261209-isolated/.../arm_d_control_20261209/data/frozen_eval_corpora/`).

The current 1,203-row files have different hashes:

| condition | current SHA-256 | rows |
| --- | --- | --- |
| cooperative | `e186c0b7657b4bab78f9de8ab7aa77a973fa446b7f7e4f5742d3ce2e981a4f08` | 1,203 |
| anti_cooperative | `75a82902ac2071f211a8bc39c548b1e11f72afc2cc18ebcb178d867d5dbbe42e` | 1,203 |
| mixed | `85223500e18c5c4bbfe77e5fd7a314555656dd1175942f5468ea90e3ccc16358` | 1,203 |
| original | `c19bff051254147979e8b52c40ad916378ad4ae82b4099f78193e3c201e118a4` | 1,203 |

The current files are a later corpus expansion (298 neutral + 905 social
rewrites per condition). They are not the manifest behind the reported Eval B
numbers.

## What the 376 scored rows contain

Each saved `evaluations_A_F.json` (seed 1, seed 2, seed 3, both arms) has 376
Eval B detail rows: 94 per condition. Per condition that is 73 payoff rows plus
21 neutral anchors. Unique `family_key` identities across all 376 rows: 90
(69 payoff + 21 neutral-only). Of those 90 identities, 87 contribute exactly
one `(condition, cell)` entry, 2 contribute seven, and 1 contributes eight (the
shared neutral anchor). This is the source of the manuscript's "87 of 90".

The manuscript sentence "94 held-out payoff stories per condition (plus 21
shared neutral anchors)" is therefore imprecise: 94 is the total per condition
*including* the anchors, and 69 is the union of payoff family identities. The
appendix's "69 family identities, 87 of 90 stories" is internally correct.

## Consequences

1. The repaired bank is separate from both manifests and does not reuse either.
2. Overlap screening for the repaired bank now includes **both** the current
   1,203-row corpora and the 94-row frozen scored corpora. The 19 saved
   eligible families show no index, family, exact-text or 13-gram overlap with
   the frozen scored manifest.
3. The manuscript should name the scored manifest and its hash explicitly, and
   should not describe the 1,203-row files as the scored set.
