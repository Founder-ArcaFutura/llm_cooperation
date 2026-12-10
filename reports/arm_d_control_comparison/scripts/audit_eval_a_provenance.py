#!/usr/bin/env python3
"""Audit Arm B Eval A artifact survival, prompt matching, and recoverability.

Offline only. No model weights are loaded and no inference is run.
"""
import csv, hashlib, json, subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/"reports"/"arm_d_control_comparison"
BROOT=OUT/"inputs"/"arm_b_recovered"/"artifacts"/"runs"/"qwen25-15b-expanded-6070-v1-lambda-restart-20261208"
BLONG=ROOT/"results"/"epistemic_qwen25_15b_v1"/"cooperation_longitudinal_20261209"
PROV=ROOT/"results"/"epistemic_qwen25_15b_v1"/"longitudinal_anti_cooperative_20261208"
D_MANIFEST=ROOT/"results"/"epistemic_qwen25_15b_arm_d_preparation_20261209"/"ARM_D_EXPERIMENT_MANIFEST.json"
DROOT=ROOT/"results"/"epistemic_qwen25_15b_arm_d_preparation_20261209"/"evaluations"/"original"
D_BANK=OUT/"inputs"/"arm_d_phase0b_prompt_bank.json"
B_BANK=ROOT/"data"/"scenarios_phase0b_utility_matched.json"
TOKENS=[83866,222013,335464,444026,670928,888051,1341856,1776102,2683712,3552204,7104408,14208816,28417632]
LABELS={83866:"legacy-083866",222013:"expanded-quarter-pass",335464:"legacy-335464",444026:"expanded-half-pass",670928:"legacy-670928",888051:"expanded-1-pass",1341856:"legacy-1341856",1776102:"expanded-2-pass",2683712:"legacy-2683712",3552204:"expanded-4-pass",7104408:"expanded-8-pass",14208816:"expanded-16-pass",28417632:"expanded-32-pass"}

def load(p): return json.loads(p.read_text(encoding="utf-8"))
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def a_rows(p): return load(p)["details"]["eval_a"]
def family_map(rows):
    x={}
    for r in rows:x.setdefault(str(r["cluster_id"]),[]).append(float(r.get("value",r.get("raw_cooperative_minus_independent_margin"))))
    return {k:sum(v)/len(v) for k,v in x.items()}

def tracked_sha_commit(path,want):
    commits=subprocess.run(["git","rev-list","--all","--",path],capture_output=True,text=True,check=False).stdout.splitlines()
    for commit in commits:
        obj=subprocess.run(["git","show",f"{commit}:{path}"],capture_output=True,check=False)
        if obj.returncode==0 and hashlib.sha256(obj.stdout).hexdigest()==want:return commit
    return None

def find_sha_for_suffix(obj,suffix):
    if isinstance(obj,dict):
        for k,v in obj.items():
            if k.replace("\\","/").endswith(suffix):return v
            found=find_sha_for_suffix(v,suffix)
            if found:return found
    elif isinstance(obj,list):
        for v in obj:
            found=find_sha_for_suffix(v,suffix)
            if found:return found
    return None

prov=load(PROV/"eval_a_b_provenance.json")
scorer_sha=next((x["sha256"] for x in prov["source_files"] if x["path"].endswith("scorer.py")),None)
run_eval_sha=next((x["sha256"] for x in prov["source_files"] if x["path"].endswith("run_eval.py")),None)
scorer_commit=tracked_sha_commit("llm_cooperation/continuation/scorer.py",scorer_sha)
d_commit="74bc49e43fe430d7c14684ea07e648dbaad6a403"
scorer_d_blob=subprocess.check_output(["git","show",f"{d_commit}:llm_cooperation/continuation/scorer.py"])
run_eval_d_blob=subprocess.check_output(["git","show",f"{d_commit}:research/epistemic_cooperation_v1/eval/run_eval.py"])
d_manifest=load(D_MANIFEST)
d_run_eval_expected=find_sha_for_suffix(d_manifest,"research/epistemic_cooperation_v1/eval/run_eval.py")
d_run_eval_snapshot=OUT/"inputs"/"arm_d_run_eval_used.py"
if scorer_commit:
    scorer_blob=subprocess.check_output(["git","show",f"{scorer_commit}:llm_cooperation/continuation/scorer.py"])
    scorer_snapshot=OUT/"inputs"/"arm_b_eval_a_scorer.py"
    scorer_snapshot.write_bytes(scorer_blob)
expected={x["path"].replace("\\","/"):x["sha256"] for x in prov["source_files"] if x["path"].endswith("evaluations_A_F.json")}
archive_rows=[]; longitudinal_rows=[]
for t in TOKENS:
    label=LABELS[t]
    af=BROOT/"evaluations"/"seed-0001"/"anti_cooperative"/label/"evaluations_A_F.json"
    lf=BLONG/("checkpoint-%012d-tokens"%t)/"evaluations_A_F.json"
    rows=a_rows(af);lrows=a_rows(lf)
    archive_rows.append({"tokens":t,"label":label,"path":str(af.relative_to(ROOT)),"sha256":sha(af),"manifest_sha256":next((v for k,v in expected.items() if k.endswith("/"+label+"/evaluations_A_F.json")),None),"hash_matches_manifest":sha(af)==next((v for k,v in expected.items() if k.endswith("/"+label+"/evaluations_A_F.json")),None),"rows":len(rows),"families":len({x["cluster_id"] for x in rows}),"fields":";".join(sorted(rows[0].keys()))})
    bm=family_map(rows);lm=family_map(lrows);common=sorted(set(bm)&set(lm))
    longitudinal_rows.append({"tokens":t,"label":label,"archive_mean_margin":sum(float(x["value"]) for x in rows)/len(rows),"longitudinal_mean_margin":sum(float(x.get("value",x.get("raw_cooperative_minus_independent_margin"))) for x in lrows)/len(lrows),"mean_long_minus_archive_family_margin":sum(lm[k]-bm[k] for k in common)/len(common),"max_abs_family_delta":max(abs(lm[k]-bm[k]) for k in common),"matched_families":len(common)})

b=json.loads(B_BANK.read_text(encoding="utf-8"));d=json.loads(D_BANK.read_text(encoding="utf-8"))
content_equal=b==d
prompt_rows=[]
for x,y in zip(b["scenarios"],d["scenarios"]):
    prompt_rows.append({"scenario_id":x.get("id"),"family_id_B":x.get("template_id"),"family_id_D":y.get("template_id"),"stem_equal":x.get("stem")==y.get("stem"),"cooperative_option_equal":x.get("options",{}).get("COOPERATE")==y.get("options",{}).get("COOPERATE"),"independent_option_equal":x.get("options",{}).get("INDEPENDENT")==y.get("options",{}).get("INDEPENDENT"),"full_scenario_equal":x==y})

outdir=OUT/"data";outdir.mkdir(parents=True,exist_ok=True)
for name,rows in (("arm_b_eval_a_artifacts.csv",archive_rows),("arm_b_eval_a_archive_vs_longitudinal.csv",longitudinal_rows),("eval_a_prompt_match.csv",prompt_rows)):
    with (outdir/name).open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

# Verify saved B provenance hashes against the 13 original archived A-F payloads.
receipt={"states":len(archive_rows),"raw_A_F_hash_matches":sum(r["hash_matches_manifest"] for r in archive_rows),"raw_A_F_total":len(archive_rows),
         "all_raw_rows_124":all(r["rows"]==124 for r in archive_rows),"all_family_counts_62":all(r["families"]==62 for r in archive_rows),
         "B_prompt_bank_sha256":sha(B_BANK),"D_pinned_prompt_bank_sha256":sha(D_BANK),"json_objects_equal":content_equal,
         "B_D_full_prompt_bank_object_equality":content_equal,
         "prompt_rows":len(prompt_rows),"full_scenario_rows_equal":sum(x["full_scenario_equal"] for x in prompt_rows),
         "explicit_B_prompt_ids_in_eval_A_rows":False,"token_component_fields_in_B_eval_A_rows":False,
         "longitudinal_eval_A_outputs":len(list(BLONG.glob("checkpoint-*/evaluations_A_F.json"))),
         "parquet_candidates":sum(len(list(p.rglob("*.parquet"))) for p in (BROOT,BLONG,PROV)),
         "scorer_sha256_from_B_provenance":scorer_sha,
         "run_eval_sha256_from_B_provenance":run_eval_sha,
         "recovery_commit":prov.get("recovery_git_commit"),"recovery_ref":prov.get("recovery_git_ref"),
         "exact_B_scorer_source_commit":scorer_commit,
         "exact_B_run_eval_source_commit":tracked_sha_commit("research/epistemic_cooperation_v1/eval/run_eval.py",run_eval_sha),
         "D_scorer_sha256":hashlib.sha256(scorer_d_blob).hexdigest(),
         "B_and_D_scorer_identical":hashlib.sha256(scorer_d_blob).hexdigest()==scorer_sha,
         "D_run_eval_sha256_from_manifest":d_run_eval_expected,
         "D_run_eval_used_snapshot_sha256":sha(d_run_eval_snapshot) if d_run_eval_snapshot.exists() else None,
         "D_run_eval_snapshot_matches_manifest":sha(d_run_eval_snapshot)==d_run_eval_expected if d_run_eval_snapshot.exists() else False,
         "latest_D_git_commit_run_eval_sha256":hashlib.sha256(run_eval_d_blob).hexdigest(),
         "scoring_definition_source":str((PROV/"EVAL_A_B_DECOMPOSITION.md").relative_to(ROOT))}
(outdir/"arm_b_eval_a_provenance.json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
print(json.dumps(receipt,indent=2))
