"""Reproduce matched Phase 0B argmax and option-probability difference-in-differences."""
from pathlib import Path
import csv, json, math
from collections import defaultdict
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
OUT = ROOT / "data"
B = REPO / "results/epistemic_qwen25_15b_v1/cooperation_longitudinal_20261209"
D = REPO / "results/epistemic_qwen25_15b_arm_d_preparation_20261209/evaluations/original"
INSTR = "phase0b_utility_matched"
N_BOOT, SEED = 10_000, 20261210


def raw_file(folder):
    files = sorted(folder.glob("*.jsonl"))
    if len(files) != 1:
        raise RuntimeError(f"Expected exactly one raw JSONL under {folder}, got {len(files)}")
    return files[0]


def load(path):
    result={}
    for line in path.read_text(encoding="utf-8").splitlines():
        obj=json.loads(line)
        if "presentation_id" not in obj:
            continue
        pid=str(obj["presentation_id"])
        if pid in result:
            raise RuntimeError(f"Duplicate presentation_id {pid} in {path}")
        result[pid]=obj
    return result


def source_paths():
    return {
      ("D_original","base"):raw_file(D/"base"/"behavioral_batteries"/INSTR),
      ("D_original","final"):raw_file(D/"expanded-2-pass"/"behavioral_batteries"/INSTR),
      ("B_anti_cooperative","base"):raw_file(B/"base"/"scenarios_phase0b_utility_matched-order-0"),
      ("B_anti_cooperative","final"):raw_file(B/"checkpoint-000001776102-tokens"/"scenarios_phase0b_utility_matched-order-0"),
    }


def mapped_values(row):
    l2s=row.get("letter_to_strategy") or {}
    probs=row.get("conditional_probs") or {}
    logs=row.get("conditional_logprobs") or {}
    coop_letters=[k for k,v in l2s.items() if v=="COOPERATE"]
    independent_letters=[k for k,v in l2s.items() if v=="INDEPENDENT"]
    if not coop_letters or not independent_letters:
        raise RuntimeError(f"Missing cooperative/independent options in {row.get('presentation_id')}")
    p_coop=sum(float(probs[k]) for k in coop_letters)
    p_ind=sum(float(probs[k]) for k in independent_letters)
    # Log-odds are computed from the frozen conditional option probabilities.
    if p_coop<=0 or p_ind<=0:
        raise RuntimeError(f"Nonpositive option probability at {row.get('presentation_id')}")
    forced=1.0 if row.get("forced_choice_argmax_strategy")=="COOPERATE" else 0.0
    return forced,p_coop,math.log(p_coop/p_ind)


def main():
    paths=source_paths()
    data={key:load(path) for key,path in paths.items()}
    idsets=[set(x) for x in data.values()]
    common=set.intersection(*idsets)
    if any(s!=common for s in idsets):
        raise RuntimeError(f"Presentation ID mismatch: counts={[len(s) for s in idsets]}, intersection={len(common)}")
    pids=sorted(common)
    families={}
    mismatches=[]
    for pid in pids:
        rows=[data[k][pid] for k in paths]
        family={str(r.get("template_family_id") or r.get("template_id")) for r in rows}
        if len(family)!=1: mismatches.append({"presentation_id":pid,"field":"family","values":sorted(family)})
        families[pid]=next(iter(family))
        maps={json.dumps(r.get("letter_to_strategy"),sort_keys=True) for r in rows}
        if len(maps)!=1: mismatches.append({"presentation_id":pid,"field":"letter_to_strategy","values":sorted(maps)})
        scenario_ids={str(r.get("scenario_id")) for r in rows}
        if len(scenario_ids)!=1: mismatches.append({"presentation_id":pid,"field":"scenario_id","values":sorted(scenario_ids)})
    if mismatches:
        raise RuntimeError(f"Identity or mapping mismatches found: {mismatches[:5]}")
    fam_ids=sorted(set(families.values()))
    if len(pids)!=496 or len(fam_ids)!=62:
        raise RuntimeError(f"Expected 496 presentations/62 families; got {len(pids)}/{len(fam_ids)}")

    metric_names=["forced_choice_cooperate","conditional_coop_probability","coop_minus_independent_log_odds"]
    wide=[]
    for pid in pids:
        r={"presentation_id":pid,"scenario_id":data[("D_original","base")][pid].get("scenario_id"),"family_id":families[pid]}
        for arm in ("D_original","B_anti_cooperative"):
            for state in ("base","final"):
                vals=mapped_values(data[(arm,state)][pid])
                for name,val in zip(metric_names,vals): r[f"{arm}_{state}_{name}"]=val
        for name in metric_names:
            r[name+"_DID"]=(r[f"B_anti_cooperative_final_{name}"]-r[f"B_anti_cooperative_base_{name}"])-(r[f"D_original_final_{name}"]-r[f"D_original_base_{name}"])
        wide.append(r)

    rng_ci=np.random.default_rng(SEED)
    rng_test=np.random.default_rng(SEED+1)
    output=[]
    null_p=[]
    for name in metric_names:
        family_did={fid:float(np.mean([r[name+"_DID"] for r in wide if r["family_id"]==fid])) for fid in fam_ids}
        estimate=float(np.mean(list(family_did.values())))
        draw=np.empty(N_BOOT)
        fvals=np.array([family_did[f] for f in fam_ids])
        picks=rng_ci.integers(0,len(fam_ids),size=(N_BOOT,len(fam_ids)))
        draw[:]=fvals[picks].mean(axis=1)
        lo,hi=np.quantile(draw,[.025,.975])
        null_draw=(fvals-fvals.mean())[rng_test.integers(0,len(fam_ids),size=(N_BOOT,len(fam_ids)))].mean(axis=1)
        p=(1+int(np.sum(np.abs(null_draw)>=abs(estimate))))/(N_BOOT+1)
        null_p.append(p)
        means={}
        for arm in ("D_original","B_anti_cooperative"):
            for state in ("base","final"):
                col=f"{arm}_{state}_{name}"
                means[f"{arm}_{state}_mean"]=float(np.mean([r[col] for r in wide]))
        output.append({"metric":name,"estimand":"(B_final-B_base)-(D_final-D_base)","estimate":estimate,
            "ci95_low":float(lo),"ci95_high":float(hi),"p_bootstrap_two_sided":p,
            "bootstrap_replicates":N_BOOT,"seed":SEED,
            "matched_presentations":len(pids),"matched_families":len(fam_ids),**means})

    # Holm familywise adjustment across the three closely related Phase 0B endpoints.
    order=np.argsort(null_p); adjusted=[0.0]*len(null_p); running=0.0
    for rank,idx in enumerate(order):
        running=max(running,min(1.0,(len(null_p)-rank)*null_p[idx]))
        adjusted[idx]=running
    for r,padj in zip(output,adjusted): r["p_holm_3"]=padj
    with (OUT/"phase0b_argmax_conditional_comparison.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(output[0]));w.writeheader();w.writerows(output)
    with (OUT/"phase0b_argmax_conditional_matched_items.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(wide[0]));w.writeheader();w.writerows(wide)
    audit={"source_paths":{f"{a}_{s}":str(p.relative_to(REPO)) for (a,s),p in paths.items()},
        "presentation_counts":{f"{a}_{s}":len(data[(a,s)]) for a,s in paths},
        "matched_presentations":len(pids),"matched_families":len(fam_ids),
        "letter_mapping_mismatches":0,"scenario_id_mismatches":0,"family_id_mismatches":0,
        "same_mapping_across_all_four_records":True,"bootstrap_replicates":N_BOOT,"seed":SEED,
        "multiplicity":"Holm adjustment over three correlated Phase 0B endpoint tests; CIs are marginal percentile intervals",
        "metric_definition":"conditional cooperative probability is summed over letters mapped to COOPERATE; log odds is log(p_cooperate/p_independent) from conditional option probabilities"}
    (OUT/"phase0b_argmax_conditional_audit.json").write_text(json.dumps(audit,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"audit":audit,"results":output},indent=2))


if __name__=="__main__":main()
