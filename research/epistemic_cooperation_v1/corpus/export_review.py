"""Export side-by-side Markdown review of generated counterfactual families."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--generated", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    sel = json.loads(args.selection.read_text(encoding="utf-8"))
    src = {r["source_index"]: r for sp in ("train", "val", "test_implicit") for r in sel["social"][sp]}
    recs = sorted((args.generated / "records").glob("*.json"))

    lines = ["# Pilot Side-by-Side Story Review\n"]
    accepted = 0
    failed = 0
    for f in recs:
        r = json.loads(f.read_text(encoding="utf-8"))
        sid = r["source_index"]
        is_ok = (r.get("status") == "accepted") or (r.get("structural_status") == "accepted")
        if not is_ok or not r.get("variants"):
            failed += 1
            continue
        accepted += 1
        v = r["variants"]
        orig_text = src[sid]["text"]
        sem_tag = f" | semantic={r['semantic_status']}" if "semantic_status" in r else ""
        lines.append(
            f"## Story {sid} | features={r['candidate_features']} | subtype=`{v['noncoop_subtype'] if 'noncoop_subtype' in v else r.get('components',{}).get('noncoop_subtype','')}` | cue=`{v.get('context_cue') or r.get('components',{}).get('context_cue','')}`{sem_tag}\n"
        )
        lines.append(f"**ORIGINAL ({len(orig_text.split())} words):**\n\n{orig_text}\n")
        for k in ("coop_pos", "coop_neg", "noncoop_pos", "noncoop_neg"):
            lines.append(f"**{k} ({len(v[k].split())} words):**\n\n{v[k]}\n")
        lines.append("---\n")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {args.output} (accepted={accepted}, failed={failed})")


if __name__ == "__main__":
    main()
