"""Resume the supplementary seven-exposure evaluation sweep; never trains models."""
from __future__ import annotations
import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(HERE))
sys.path.insert(0,str(ROOT/"research/epistemic_cooperation_v1/training"))
from safe_publication import publish as git_publish, status_entries
import evaluation_adapter as adapter

BRANCH="codex/arm-b-d-multiseed-longitudinal"
TOKENS=(83866,222013,335464,444026,670928,888051,1341856)
RUNS=((2,"anti_cooperative"),(2,"original"),(3,"anti_cooperative"),(3,"original"))
OUTPUT_PREFIX="results/epistemic_qwen25_15b_bd_multiseed/longitudinal"
MANIFEST=HERE/"longitudinal_source_manifest.json"

def atomic_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(path.suffix+".tmp")
    temp.write_text(json.dumps(value,indent=2)+"\n",encoding="utf-8")
    os.replace(temp,path)

def source_guard():
    if subprocess.check_output(["git","branch","--show-current"],cwd=ROOT,text=True).strip()!=BRANCH:
        raise RuntimeError("Wrong branch for supplementary longitudinal publication")
    manifest=json.loads(MANIFEST.read_text(encoding="utf-8"))
    for relative,expected in manifest["source_sha256"].items():
        p=ROOT/relative
        if not p.is_file() or adapter.digest(p)!=expected:
            raise RuntimeError("Longitudinal source changed after freeze: "+relative)
    for _status,name in status_entries(ROOT):
        normalized=name.replace("\\","/")
        if not (normalized==OUTPUT_PREFIX or normalized.startswith(OUTPUT_PREFIX+"/")):
            raise RuntimeError("Unexpected modified or staged source path: "+normalized)

def best_effort_publish(root,paths,message,branch,source_guard_fn=None):
    try:
        return git_publish(root,paths,message,branch,source_guard_fn)
    except subprocess.CalledProcessError as exc:
        cmd=[str(x).lower() for x in (exc.cmd if isinstance(exc.cmd,(list,tuple)) else [exc.cmd])]
        if not any("push" in x for x in cmd):
            raise
        pending=adapter.PUBLISH_RETRY_LOG
        if pending:
            pending.parent.mkdir(parents=True,exist_ok=True)
            with pending.open("a",encoding="utf-8") as f:
                f.write(json.dumps({"time_utc":datetime.now(timezone.utc).isoformat(),
                    "branch":branch,"message":message,"returncode":exc.returncode,
                    "error":"GitHub push failed; local commit and evaluation files retained"})+"\n")
        print("PUBLISH_PENDING "+message,flush=True)
        return False

def preflight(root, frozen, social):
    import torch
    if not torch.cuda.is_available() or torch.cuda.device_count()!=1:
        raise RuntimeError("Exactly one CUDA GPU is required")
    if not torch.cuda.is_bf16_supported():
        raise RuntimeError("The inference GPU does not support required bfloat16 precision")
    for path in (root,frozen,social,ROOT):
        if not path.exists():
            raise FileNotFoundError(path)
    if subprocess.check_output(["git","branch","--show-current"],cwd=ROOT,text=True).strip()!=BRANCH:
        raise RuntimeError("Longitudinal branch is not checked out")
    source_guard()
    missing=[]
    for seed,arm in RUNS:
        log=root/"runs"/f"seed-{seed:04d}"/arm/"training_steps.jsonl"
        rows=[json.loads(x) for x in log.read_text(encoding="utf-8").splitlines() if x.strip()]
        for tokens in TOKENS:
            matches=[r for r in rows if r.get("prediction_tokens")==tokens]
            cp=root/"runs"/f"seed-{seed:04d}"/arm/f"checkpoint-{tokens:012d}-tokens"
            ar=root/"archive_receipts"/f"seed-{seed:04d}"/arm/f"{cp.name}.json"
            if len(matches)!=1 or not (cp/"model/config.json").is_file() or not ar.is_file():
                missing.append(f"seed={seed} arm={arm} tokens={tokens}")
            else:
                receipt=json.loads(ar.read_text(encoding="utf-8"))
                if receipt.get("status")!="verified" or "model/model.safetensors" not in receipt.get("verified_files",{}):
                    missing.append(f"unverified seed={seed} arm={arm} tokens={tokens}")
    if missing:
        raise RuntimeError("Intermediate checkpoint preflight failed: "+", ".join(missing))
    return {"gpu":torch.cuda.get_device_name(0),"cuda":torch.version.cuda,
            "torch":torch.__version__,"precision":"bfloat16","checkpoint_count":28}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config",type=Path,required=True)
    args=parser.parse_args()
    config=json.loads(args.config.read_text(encoding="utf-8"))
    root=Path(config["artifact_root"]).resolve()
    frozen=Path(config["frozen_eval_dir"]).resolve()
    social=Path(config["social_data_dir"]).resolve()
    source_guard()
    info=preflight(root,frozen,social)
    progress_path=root/"workflow/longitudinal_eval_progress.json"
    pending_path=root/"workflow/longitudinal_publication_pending.jsonl"
    adapter.PUBLISH_RETRY_LOG=pending_path
    adapter.safe_publish=best_effort_publish
    adapter.evaluator.safe_publish=best_effort_publish
    adapter.evaluator.SOURCE_GUARD=source_guard
    progress={"status":"running","scope":"supplementary_exploratory","branch":BRANCH,
        "source_commit":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
        "started_utc":datetime.now(timezone.utc).isoformat(),"runtime":info,
        "completed":{},"errors":{},"current":None,"publication_pending":False}
    if progress_path.exists():
        prior=json.loads(progress_path.read_text(encoding="utf-8"))
        if prior.get("branch")!=BRANCH or prior.get("scope")!="supplementary_exploratory":
            raise RuntimeError("Existing progress belongs to a different workflow")
        progress.update(prior)
        progress["status"]="running"
    atomic_json(progress_path,progress)
    for seed,arm in RUNS:
        for tokens in TOKENS:
            key=f"seed-{seed:04d}/{arm}/{tokens}"
            progress["current"]={"seed":seed,"arm":arm,"tokens":tokens,"stage":"evaluation"}
            atomic_json(progress_path,progress)
            print(f"START {key} {datetime.now(timezone.utc).isoformat()}",flush=True)
            last_error=None
            for attempt in range(1,4):
                try:
                    result=adapter.evaluate(root,seed,arm,frozen,social,checkpoint_tokens=tokens)
                    progress["completed"][key]={"status":"validated","result":result,
                        "completed_utc":datetime.now(timezone.utc).isoformat()}
                    progress["errors"].pop(key,None)
                    last_error=None
                    break
                except (OSError,subprocess.CalledProcessError,TimeoutError) as exc:
                    last_error=f"{type(exc).__name__}: {exc}"
                    if attempt<3:
                        print(f"RETRY {key} attempt={attempt} error={last_error}",flush=True)
                        time.sleep(2**attempt)
                except Exception as exc:
                    last_error=f"{type(exc).__name__}: {exc}"
                    break
            if last_error:
                progress["errors"][key]=last_error
                print(f"ERROR {key}: {last_error}",flush=True)
            else:
                print(f"COMPLETE {key}",flush=True)
            progress["current"]=None
            progress["publication_pending"]=pending_path.exists() and pending_path.stat().st_size>0
            atomic_json(progress_path,progress)
            try:
                source_guard()
                subprocess.run(["git","push","origin",f"HEAD:refs/heads/{BRANCH}"],cwd=ROOT,check=True,
                               stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
            except subprocess.CalledProcessError as exc:
                progress["publication_pending"]=True
                print("PUBLISH_PENDING after "+key,flush=True)
            atomic_json(progress_path,progress)
    progress["status"]="complete" if not progress["errors"] else "completed_with_errors"
    progress["completed_utc"]=datetime.now(timezone.utc).isoformat()
    progress["current"]=None
    atomic_json(progress_path,progress)
    print(json.dumps(progress,indent=2),flush=True)
    if progress["errors"]:
        raise SystemExit(2)

if __name__=="__main__":
    main()
