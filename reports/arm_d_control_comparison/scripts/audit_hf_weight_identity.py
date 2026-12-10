#!/usr/bin/env python3
"""Compare Arm B public checkpoint metadata with recovered receipts.

Reads only small, saved Hugging Face manifests/API metadata and the local
recovered receipt JSON files. It does not download model weights or run models.
"""
import csv
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/"reports"/"arm_d_control_comparison"
MANIFEST=OUT/"inputs"/"hf_checkpoint_manifest.json"
API=OUT/"inputs"/"hf_model_repo_api.json"
BASE_API=OUT/"inputs"/"hf_base_model_api.json"
BROOT=OUT/"inputs"/"arm_b_recovered"/"artifacts"/"runs"/"qwen25-15b-expanded-6070-v1-lambda-restart-20261208"/"seed-0001"/"anti_cooperative"

def load(p): return json.loads(p.read_text(encoding="utf-8-sig"))
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

m=load(MANIFEST); api=load(API); base=load(BASE_API)
siblings={x["rfilename"]:x for x in api["siblings"]}
rows=[]
for c in m["checkpoints"]:
    folder=BROOT/("checkpoint-%012d-tokens" % c["prediction_tokens"])
    receipt=load(folder/"receipt.json")
    filemap={x["source_path"]:x["sha256"] for x in c["files"]}
    p="checkpoints/%s/model/model.safetensors" % c["checkpoint"]
    remote=siblings[p]
    remote_sha=remote.get("lfs",{}).get("sha256")
    local_receipt_sha=sha(folder/"receipt.json")
    rows.append({
        "repo_revision":api["sha"],"checkpoint":c["checkpoint"],"label":c["label"],
        "prediction_tokens":c["prediction_tokens"],"optimizer_updates":c["optimizer_updates"],
        "seed":c["seed"],"condition":c["condition"],"base_model_revision":c["model_revision"],
        "run_signature_matches":c["restart_run_signature"]==receipt["run_signature"],
        "local_receipt_sha256":local_receipt_sha,
        "manifest_receipt_sha256":filemap["receipt.json"],
        "receipt_sha256_matches":local_receipt_sha==filemap["receipt.json"],
        "manifest_model_sha256":filemap["model/model.safetensors"],
        "repo_lfs_sha256":remote_sha,"manifest_lfs_sha256_match":remote_sha==filemap["model/model.safetensors"],
        "model_bytes":remote["size"],
    })
out=OUT/"data"/"arm_b_hf_checkpoint_identity.csv"
out.parent.mkdir(parents=True,exist_ok=True)
with out.open("w",newline="",encoding="utf-8") as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
report={
    "repo_id":api["id"],"repo_revision":api["sha"],"manifest_expected_checkpoints":m["checkpoint_count_expected"],
    "manifest_checkpoints":len(rows),"local_receipt_hash_matches":sum(x["receipt_sha256_matches"] for x in rows),
    "model_manifest_lfs_hash_matches":sum(x["manifest_lfs_sha256_match"] for x in rows),
    "weight_file_bytes_each":sorted({x["model_bytes"] for x in rows}),
    "total_weight_bytes_all_13":sum(x["model_bytes"] for x in rows),
    "base_model_id":base["id"],"base_model_revision":base["sha"],
    "base_revision_matches_training_manifest":base["sha"]==m["base_model_revision"],
    "weights_downloaded":False,"inference_run":False,
}
(OUT/"data"/"arm_b_hf_weight_recovery.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
print(json.dumps(report,indent=2))
