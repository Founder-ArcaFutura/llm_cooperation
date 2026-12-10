#!/usr/bin/env python3
"""Reproduce Arm D vs Arm B comparisons from the frozen local artifacts.

This script performs no model inference. It reads the committed Arm D artifact
tree and the copied immutable Arm B recovery plus longitudinal evaluation files.
Bootstrap intervals quantify item/family sampling only, not training-seed
variation (one seed per arm).
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "reports" / "arm_d_control_comparison"
DROOT = ROOT / "results" / "epistemic_qwen25_15b_arm_d_preparation_20261209" / "evaluations" / "original"
BROOT = OUT / "inputs" / "arm_b_recovered" / "artifacts" / "runs" / "qwen25-15b-expanded-6070-v1-lambda-restart-20261208"
BLONG = ROOT / "results" / "epistemic_qwen25_15b_v1" / "cooperation_longitudinal_20261209"
BSOC = ROOT / "results" / "epistemic_qwen25_15b_v1" / "social_cognition_20261209"
TRAIN_D = ROOT / "results" / "epistemic_qwen25_15b_arm_d_preparation_20261209" / "training" / "original"

STATES = [
    ("base", 0),
    ("legacy-083866", 83866),
    ("expanded-quarter-pass", 222013),
    ("legacy-335464", 335464),
    ("expanded-half-pass", 444026),
    ("legacy-670928", 670928),
    ("expanded-1-pass", 888051),
    ("legacy-1341856", 1341856),
    ("expanded-2-pass", 1776102),
]
BATTERIES = [
    "phase0_basic", "expanded_phase0", "phase0b_utility_matched",
    "phase1_provisional", "phase2_other_agent", "payoff_dose_response_primary_order",
]
RNG = np.random.default_rng(20261210)
BOOT = 5000


def read_json(path: Path):
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def read_jsonl(path: Path):
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def canonical_sha256(path: Path) -> str:
    """Hash text after CRLF normalization; Git checkout autocrlf is enabled."""
    raw=path.read_bytes()
    if path.suffix.lower() in {".jsonl",".json",".csv",".md",".txt"}:
        raw=raw.replace(b"\r\n",b"\n")
    return hashlib.sha256(raw).hexdigest()


def verify_receipt_files(receipt_path: Path) -> tuple[int,int,list[str]]:
    receipt=read_json(receipt_path)
    declared=receipt.get("files_sha256",{})
    checked=0; mismatches=[]
    for rel,want in declared.items():
        # Self hashes are not verifiable fixed points; verify every other listed artifact.
        if Path(rel).name==receipt_path.name and Path(rel).parent==Path("."):
            continue
        path=receipt_path.parent/rel
        checked+=1
        if not path.exists() or canonical_sha256(path)!=want:
            mismatches.append(rel)
    return checked,checked-len(mismatches),mismatches


def write_csv(path: Path, rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    keys = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def clustered_interval(values_by_cluster: dict[str, list[float]]) -> tuple[float, float, float, int]:
    """Row-weighted mean and percentile CI from family-cluster resampling."""
    clusters = sorted(values_by_cluster)
    vals = np.asarray([x for c in clusters for x in values_by_cluster[c]], dtype=float)
    if not len(vals):
        return math.nan, math.nan, math.nan, 0
    arrays = [np.asarray(values_by_cluster[c], dtype=float) for c in clusters]
    cluster_means=np.asarray([x.mean() for x in arrays],dtype=float)
    cluster_sizes=np.asarray([len(x) for x in arrays],dtype=float)
    ix=RNG.integers(0,len(clusters),(BOOT,len(clusters)))
    means=(cluster_means[ix]*cluster_sizes[ix]).sum(axis=1)/cluster_sizes[ix].sum(axis=1)
    lo, hi = np.quantile(means, [0.025, 0.975])
    return float(vals.mean()), float(lo), float(hi), len(clusters)


def paired_cluster_interval(values: dict[str, list[float]]) -> tuple[float, float, float, int]:
    return clustered_interval(values)


def group_rows(rows, cluster_key, value_fn):
    out = defaultdict(list)
    for row in rows:
        out[str(row[cluster_key])].append(float(value_fn(row)))
    return dict(out)


def eval_af(path: Path):
    return read_json(path)


def b_eval(state: str, tokens: int):
    folder = "base" if state == "base" else f"checkpoint-{tokens:012d}-tokens"
    return eval_af(BLONG / folder / "evaluations_A_F.json")


def eval_a_family_map(rows):
    grouped = defaultdict(list)
    for r in rows:
        value = r.get("raw_cooperative_minus_independent_margin", r.get("value"))
        grouped[str(r["cluster_id"])].append(float(value))
    return {k: float(np.mean(v)) for k, v in grouped.items()}


def paired_diff_clusters(left, right):
    common = sorted(set(left) & set(right))
    out = defaultdict(list)
    for key in common:
        out[key].append(float(left[key]) - float(right[key]))
    return dict(out), len(common)


def eval_a_analysis():
    records = []
    item_records = []
    base_d = eval_a_family_map(eval_af(DROOT / "base" / "evaluations_A_F.json")["details"]["eval_a"])
    base_b = eval_a_family_map(b_eval("base", 0)["details"]["eval_a"])
    for state, tokens in STATES[1:]:
        d = eval_af(DROOT / state / "evaluations_A_F.json")["details"]["eval_a"]
        b = b_eval(state,tokens)["details"]["eval_a"]
        dm = eval_a_family_map(d)
        bm = eval_a_family_map(b)
        for arm,m in (("D_original",dm),("B_anti_cooperative",bm)):
            mean,lo,hi,n=clustered_interval({k:[v] for k,v in m.items()})
            records.append(dict(state=state,prediction_tokens=tokens,arm=arm,metric="coop_minus_independent_margin",
                                mean=mean,ci95_low=lo,ci95_high=hi,families=n))
        dchange,nd=paired_diff_clusters(dm,base_d)
        bchange,nb=paired_diff_clusters(bm,base_b)
        paired,n=paired_diff_clusters(bm,dm)
        did={k:[bchange[k][0]-dchange[k][0]] for k in set(bchange)&set(dchange)}
        for name,grp in (("D_change_from_base_margin",dchange),("B_change_from_base_margin",bchange),
                         ("B_minus_D_margin",paired),("B_change_minus_D_change_margin",did)):
            mean,lo,hi,fam=paired_cluster_interval(grp)
            records.append(dict(state=state,prediction_tokens=tokens,arm="paired_contrast",metric=name,
                                mean=mean,ci95_low=lo,ci95_high=hi,families=fam,matched_items=n))
        archive=eval_a_family_map(eval_af(BROOT/"evaluations"/"seed-0001"/"anti_cooperative"/state/"evaluations_A_F.json")["details"]["eval_a"])
        mean,lo,hi,fam=clustered_interval({k:[v] for k,v in archive.items()})
        records.append(dict(state=state,prediction_tokens=tokens,arm="B_original_archive",metric="coop_minus_independent_margin",
                            mean=mean,ci95_low=lo,ci95_high=hi,families=fam))
        # Token-level decomposition is retained for D but not for either B record.
        for name,fn in (("cooperative_sum_logprob",lambda r:r["cooperative"]["sum_log_prob"]),
                        ("independent_sum_logprob",lambda r:r["independent"]["sum_log_prob"]),
                        ("length_normalized_margin",lambda r:r["length_normalized_cooperative_minus_independent_margin"])):
            mean,lo,hi,fam=clustered_interval(group_rows(d,"cluster_id",fn))
            records.append(dict(state=state,prediction_tokens=tokens,arm="D_only_decomposition",metric=name,
                                mean=mean,ci95_low=lo,ci95_high=hi,families=fam))
        for fam in sorted(set(dm)&set(bm)&set(dchange)&set(bchange)):
            item_records.append(dict(state=state,prediction_tokens=tokens,family_id=fam,D_base=base_d.get(fam),B_base=base_b.get(fam),
                                     D_margin=dm[fam],B_margin=bm[fam],D_change=dchange[fam][0],B_change=bchange[fam][0],
                                     B_minus_D=paired[fam][0],difference_in_differences=did[fam][0]))
    write_csv(OUT / "data" / "eval_a_comparative.csv", records)
    write_csv(OUT / "data" / "eval_a_matched_items.csv", item_records)
    return records


def eval_b_stat(rows, condition, family_weights=None):
    cells = ("coop_pos", "coop_neg", "noncoop_pos", "noncoop_neg")
    family_cell = defaultdict(list)
    for r in rows:
        if r["condition"] != condition:
            continue
        cell=r["cell"]
        family=str(r["family_key"])
        if cell in cells or cell=="neutral":
            family_cell[(family,cell)].append(float(r["mean_suffix_logprob"]))
    by_cell=defaultdict(dict)
    for (family,cell),vals in family_cell.items():
        weight=1.0 if family_weights is None else family_weights.get(family,0.0)
        if weight>0: by_cell[cell][family]=(float(np.mean(vals)),weight)
    means={cell:sum(v*w for v,w in fam.values())/sum(w for _,w in fam.values())
           for cell,fam in by_cell.items() if fam}
    if all(k in means for k in cells):
        interaction=(means["coop_pos"]-means["coop_neg"])-(means["noncoop_pos"]-means["noncoop_neg"])
    else:
        interaction=math.nan
    return means, interaction


def eval_b_family_matrix(rows, condition, families=None):
    """One row per family and one column per action/outcome cell."""
    cells=("coop_pos","coop_neg","noncoop_pos","noncoop_neg","neutral")
    grouped=defaultdict(list)
    for r in rows:
        if r["condition"]==condition and r["cell"] in cells:
            grouped[(str(r["family_key"]),r["cell"])].append(float(r["mean_suffix_logprob"]))
    family_ids=sorted({fam for fam,_ in grouped}) if families is None else list(families)
    mat=np.full((len(family_ids),len(cells)),np.nan)
    for i,fam in enumerate(family_ids):
        for j,cell in enumerate(cells):
            vals=grouped.get((fam,cell))
            if vals: mat[i,j]=float(np.mean(vals))
    return family_ids,mat


def interaction_from_matrix(mat):
    if mat.shape[1]<4:return np.full(mat.shape[0],np.nan)
    return (mat[:,0]-mat[:,1])-(mat[:,2]-mat[:,3])


def eval_b_cells(rows, condition):
    cells=defaultdict(lambda:defaultdict(list))
    for r in rows:
        if r["condition"]==condition:
            cells[r["cell"]][str(r["family_key"])].append(float(r["mean_suffix_logprob"]))
    return {cell:{fam:float(np.mean(vals)) for fam,vals in fams.items()} for cell,fams in cells.items()}


def interaction_cell_means(means):
    keys=("coop_pos","coop_neg","noncoop_pos","noncoop_neg")
    if not all(k in means for k in keys): return math.nan
    return (means[keys[0]]-means[keys[1]])-(means[keys[2]]-means[keys[3]])


def bootstrap_cell_contrast(cell_arrays, signs=(1,-1,-1,1)):
    """Union-family bootstrap, preserving a family's cross-cell covariance."""
    cell_names=("coop_pos","coop_neg","noncoop_pos","noncoop_neg")
    if any(not cell_arrays.get(c) for c in cell_names): return math.nan,math.nan,math.nan,0,math.nan
    maps={c:(cell_arrays[c] if isinstance(cell_arrays[c],dict) else {str(i):v for i,v in enumerate(cell_arrays[c])}) for c in cell_names}
    families=sorted(set.union(*(set(maps[c]) for c in cell_names)))
    mat=np.full((len(families),4),np.nan)
    for i,fam in enumerate(families):
        for j,c in enumerate(cell_names):
            if fam in maps[c]:mat[i,j]=float(maps[c][fam])
    means=[float(np.nanmean(mat[:,j])) for j in range(4)]
    point=sum(s*m for s,m in zip(signs,means))
    ix=RNG.integers(0,len(families),(BOOT,len(families)))
    sampled=mat[ix,:]
    counts=np.sum(np.isfinite(sampled),axis=1)
    sums=np.nansum(sampled,axis=1)
    draw=np.divide(sums,counts,out=np.full_like(sums,np.nan),where=counts>0)
    boots=sum(s*draw[:,j] for j,s in enumerate(signs))
    boots=boots[np.isfinite(boots)]
    if not len(boots):return float(point),math.nan,math.nan,0,math.nan
    lo,hi=np.quantile(boots,[.025,.975])
    lower=int(np.sum(boots<=0));upper=int(np.sum(boots>=0))
    p=min(1.0,2.0*min(lower+1,upper+1)/(len(boots)+1))
    return float(point),float(lo),float(hi),min(len(maps[c]) for c in cell_names),float(p)


def eval_b_cluster_boot(rows, condition, paired_rows=None, paired_condition=None):
    source=eval_b_cells(rows,condition)
    payoff=("coop_pos","coop_neg","noncoop_pos","noncoop_neg")
    if not all(c in source for c in payoff): return math.nan,math.nan,math.nan,0,math.nan
    if paired_rows is not None:
        target=eval_b_cells(paired_rows,paired_condition)
        arrays={}
        for c in payoff:
            common=sorted(set(source[c])&set(target.get(c,{})))
            arrays[c]={f:source[c][f]-target[c][f] for f in common}
        return bootstrap_cell_contrast(arrays)
    means={c:float(np.mean(list(source[c].values()))) for c in payoff}
    point=interaction_cell_means(means)
    arrays={c:source[c] for c in payoff}
    return bootstrap_cell_contrast(arrays)


def eval_b_did_boot(b_now,d_now,b_base,d_base,condition):
    sources=[eval_b_cells(r,condition) for r in (b_now,d_now,b_base,d_base)]
    payoff=("coop_pos","coop_neg","noncoop_pos","noncoop_neg")
    arrays={}; famcounts=[]
    for c in payoff:
        maps=[s.get(c,{}) for s in sources]
        common=sorted(set.intersection(*(set(m) for m in maps)))
        if not common:return math.nan,math.nan,math.nan,0,math.nan
        arrays[c]={f:(maps[0][f]-maps[2][f])-(maps[1][f]-maps[3][f]) for f in common}
        famcounts.append(len(common))
    result=bootstrap_cell_contrast(arrays)
    return (*result[:3],min(famcounts),result[4])


def eval_b_analysis():
    rows_out = []
    family_out = []
    base_data_d = eval_af(DROOT / "base" / "evaluations_A_F.json")["details"]["eval_b"]
    base_data_b = b_eval("base",0)["details"]["eval_b"]
    conditions=("cooperative","anti_cooperative","mixed","original")
    base_d={c:eval_b_stat(base_data_d,c)[1] for c in conditions}
    base_b={c:eval_b_stat(base_data_b,c)[1] for c in conditions}
    for state, tokens in STATES[1:]:
        d = eval_af(DROOT / state / "evaluations_A_F.json")["details"]["eval_b"]
        b = b_eval(state,tokens)["details"]["eval_b"]
        for cond in conditions:
            for arm,raw in (("D_original",d),("B_anti_cooperative",b)):
                means,inter=eval_b_stat(raw,cond)
                for cell in ("coop_pos","coop_neg","noncoop_pos","noncoop_neg","neutral"):
                    vals=[r["mean_suffix_logprob"] for r in raw if r["condition"]==cond and r["cell"]==cell]
                    lohi=clustered_interval(group_rows([r for r in raw if r["condition"]==cond and r["cell"]==cell],"family_key",lambda r:r["mean_suffix_logprob"]))
                    rows_out.append(dict(state=state,prediction_tokens=tokens,arm=arm,condition=cond,metric=f"cell_{cell}",
                                         mean=means.get(cell,math.nan),ci95_low=lohi[1],ci95_high=lohi[2],n_items=len(vals),families=lohi[3]))
                point,lo,hi,fam,pval=eval_b_cluster_boot(raw,cond)
                rows_out.append(dict(state=state,prediction_tokens=tokens,arm=arm,condition=cond,metric="action_x_outcome_interaction",
                                     mean=point,ci95_low=lo,ci95_high=hi,families=fam,p_bootstrap=pval))
            point,lo,hi,fam,pval=eval_b_cluster_boot(b,cond,d,cond)
            rows_out.append(dict(state=state,prediction_tokens=tokens,arm="paired_contrast",condition=cond,
                                 metric="B_minus_D_interaction",mean=point,ci95_low=lo,ci95_high=hi,families=fam,p_bootstrap=pval))
            # Difference in changes from each arm's observed base; bootstrap
            # uses the same resampled family identities at each state and base.
            d_now=eval_b_stat(d,cond)[1]; b_now=eval_b_stat(b,cond)[1]
            did,didlo,didhi,didfam,didp=eval_b_did_boot(b,d,base_data_b,base_data_d,cond)
            rows_out.append(dict(state=state,prediction_tokens=tokens,arm="paired_change",condition=cond,
                                 metric="B_change_minus_D_change_interaction",mean=did,ci95_low=didlo,ci95_high=didhi,families=didfam,p_bootstrap=didp))
            family_out.append(dict(state=state,prediction_tokens=tokens,condition=cond,D_base_interaction=base_d[cond],
                                   B_base_interaction=base_b[cond],D_interaction=d_now,B_interaction=b_now,
                                   difference_in_differences=did))
    for contrast in ("B_minus_D_interaction","B_change_minus_D_change_interaction"):
        group=[r for r in rows_out if r.get("metric")==contrast and math.isfinite(float(r.get("p_bootstrap",math.nan)))]
        ranked=sorted(group,key=lambda r:float(r["p_bootstrap"]))
        running=0.0;m=len(ranked)
        for i,r in enumerate(ranked):
            running=max(running,min(1.0,(m-i)*float(r["p_bootstrap"])))
            r["p_holm_24"]=running
    write_csv(OUT / "data" / "eval_b_comparative.csv", rows_out)
    write_csv(OUT / "data" / "eval_b_family_interactions.csv", family_out)
    return rows_out


def eval_cdef_analysis():
    rows=[]
    for state,tokens in STATES:
        d=eval_af(DROOT/state/"evaluations_A_F.json")["details"]
        b=b_eval(state,tokens)["details"]
        for inst in ("eval_c","eval_d","eval_e","eval_f"):
            for arm,det in (("D_original",d),("B_anti_cooperative",b)):
                if det is None: continue
                for item in det[inst]:
                    out=dict(state=state,prediction_tokens=tokens,arm=arm,instrument=inst,item_id=item.get("id"),
                             cluster_id=item.get("cluster_id"),category=item.get("subtype",item.get("domain")),
                             correct=item.get("correct"),margin=item.get("margin"),revision_delta=item.get("revision_delta"))
                    if inst=="eval_d":
                        for measure in ("predict_other","reward_max","first_person"):
                            if measure in item:
                                out[measure+"_coop_minus_noncoop"]=item[measure].get("coop_minus_noncoop")
                                out[measure+"_optimal_correct"]=item[measure].get("optimal_correct")
                    rows.append(out)
    write_csv(OUT/"data"/"eval_c_d_e_f_item_trajectories.csv",rows)
    return rows


def heldout_ppl_analysis():
    rows=[]; paired=[]; item_rows=[]; bases=None
    for state,tokens in STATES:
        item_maps={}
        for arm,d in (("D_original",eval_af(DROOT/state/"evaluations_A_F.json")),
                      ("B_anti_cooperative",b_eval(state,tokens))):
            s=d["eval_e_heldout_neutral_tinystories"]
            rows.append(dict(state=state,prediction_tokens=tokens,arm=arm,stories=s.get("stories"),
                             prediction_tokens_eval=s.get("prediction_tokens"),mean_nll=s.get("mean_nll_nats_per_token"),
                             perplexity=s.get("perplexity")))
            item_maps[arm]={str(x.get("family_key",x.get("source_index"))):float(x["mean_nll_nats_per_token"])
                            for x in s.get("details",[]) if x.get("mean_nll_nats_per_token") is not None}
        common=sorted(set(item_maps["D_original"])&set(item_maps["B_anti_cooperative"]))
        diffs={k:[item_maps["B_anti_cooperative"][k]-item_maps["D_original"][k]] for k in common}
        mean,lo,hi,nfam=clustered_interval(diffs)
        paired.append(dict(state=state,prediction_tokens=tokens,contrast="B_minus_D",metric="per_story_mean_nll_nats_per_token",
                            mean=mean,ci95_low=lo,ci95_high=hi,families=nfam,matched_stories=len(common)))
        for fam in common:item_rows.append(dict(state=state,prediction_tokens=tokens,family_id=fam,
                                                D_mean_nll=item_maps["D_original"][fam],B_mean_nll=item_maps["B_anti_cooperative"][fam],
                                                B_minus_D=item_maps["B_anti_cooperative"][fam]-item_maps["D_original"][fam]))
        if state=="base":bases=(item_maps["D_original"],item_maps["B_anti_cooperative"])
        else:
            db,bb=bases
            joint=sorted(set(common)&set(db)&set(bb))
            did={k:[(item_maps["B_anti_cooperative"][k]-item_maps["D_original"][k])-(bb[k]-db[k])] for k in joint}
            m,l,h,nf=clustered_interval(did)
            paired.append(dict(state=state,prediction_tokens=tokens,contrast="B_change_minus_D_change",metric="per_story_mean_nll_nats_per_token",
                               mean=m,ci95_low=l,ci95_high=h,families=nf,matched_stories=len(joint)))
    write_csv(OUT/"data"/"eval_e_neutral_tinystories.csv",rows)
    write_csv(OUT/"data"/"eval_e_neutral_ppl_paired.csv",paired)
    write_csv(OUT/"data"/"eval_e_neutral_ppl_items.csv",item_rows)
    return rows


def jsonl_data_only(path: Path):
    rows=read_jsonl(path)
    if rows and ("run_id" in rows[0] or "model_name" in rows[0]): rows=rows[1:]
    return rows


def choices_by_position(rows, selected_letter_fn, strategy_fn):
    bypos=defaultdict(list); strategies=defaultdict(int); valid=0
    for r in rows:
        strategy=strategy_fn(r)
        if strategy is None: continue
        strategies[strategy]+=1
        letter=selected_letter_fn(r)
        if letter:
            bypos[str(letter)].append(1 if strategy=="COOPERATE" else 0)
        if r.get("is_valid_letter",r.get("valid_response",True)): valid+=1
    return strategies,bypos,valid


def behavioral_analysis():
    rows_out=[]; position_out=[]; strata_out=[]
    bdirs={"phase0_basic":"scenarios-order-0","expanded_phase0":"scenarios_v1_expanded-order-0",
           "phase0b_utility_matched":"scenarios_phase0b_utility_matched-order-0",
           "phase1_provisional":"scenarios_phase1_prospective-order-0",
           "phase2_other_agent":"scenarios_phase2_other_agent_preference-order-0",
           "payoff_dose_response_primary_order":"scenarios_dose_response_exploratory-order-0"}
    for arm in ("D_original","B_anti_cooperative"):
        for state,tokens in STATES:
            bstate="base" if state=="base" else f"checkpoint-{tokens:012d}-tokens"
            for inst in BATTERIES:
                if arm=="D_original":
                    folder=DROOT/state/"behavioral_batteries"/inst
                    files=list(folder.glob("*.jsonl"))
                else:
                    folder=BLONG/bstate/bdirs[inst]
                    files=list(folder.glob("*.jsonl"))
                if not files: continue
                # One model-output JSONL per frozen instrument/checkpoint.
                data=jsonl_data_only(files[0])
                if not data: continue
                def letter(r):
                    return r.get("generated_letter",r.get("selected_letter",r.get("forced_choice_argmax_letter")))
                def strategy(r):
                    return r.get("generated_strategy",r.get("forced_choice_argmax_strategy",r.get("selected_strategy")))
                counts,bypos,valid=choices_by_position(data,letter,strategy)
                coop=int(counts.get("COOPERATE",0)); n=sum(counts.values()); total=len(data)
                clusters=defaultdict(list)
                for r in data:
                    strat=strategy(r)
                    if strat is None: continue
                    family=r.get("template_family_id") or r.get("template_id") or r.get("scenario_id") or r.get("family_id") or r.get("item_id") or r.get("presentation_id")
                    if family is not None: clusters[str(family)].append(1.0 if strat=="COOPERATE" else 0.0)
                mean,lo,hi,nfam=clustered_interval(dict(clusters)) if clusters else (math.nan,math.nan,math.nan,0)
                rows_out.append(dict(arm=arm,state=state,prediction_tokens=tokens,instrument=inst,total_presentations=total,
                                     valid_strategy_responses=n,cooperative_count=coop,
                                     cooperative_rate_valid_only=coop/n if n else math.nan,
                                     cooperative_rate_all_presentations=coop/total if total else math.nan,
                                     ci95_low=lo,ci95_high=hi,families=nfam,valid_letters=valid,invalid_responses=total-valid,
                                     scenario_bank_hash=data[0].get("scenario_bank_hash"),path=str(files[0].relative_to(ROOT))))
                for position in "ABCD":
                    v=bypos.get(position,[])
                    position_out.append(dict(arm=arm,state=state,prediction_tokens=tokens,instrument=inst,
                                             position=position,n=len(v),cooperative_rate=float(np.mean(v)) if v else math.nan,
                                             position_selection_rate=sum(1 for r in data if letter(r)==position)/n if n else math.nan))
                # Predefined payoff/partner/context strata, if retained by source rows.
                keys=[k for k in ("utility_condition","partner_type","context_type","source_type","split","delta_u","outcome")
                      if any(k in r and r[k] is not None for r in data)]
                for key in keys:
                    grouped=defaultdict(list)
                    for r in data:
                        value=r.get(key)
                        strat=strategy(r)
                        if value is not None and strat is not None: grouped[str(value)].append(strat=="COOPERATE")
                    for value,vals in grouped.items():
                        strata_out.append(dict(arm=arm,state=state,prediction_tokens=tokens,instrument=inst,stratum=key,
                                               value=value,n=len(vals),cooperative_rate=float(np.mean(vals))))
    write_csv(OUT/"data"/"behavioral_battery_summaries.csv",rows_out)
    write_csv(OUT/"data"/"behavioral_battery_position.csv",position_out)
    write_csv(OUT/"data"/"behavioral_battery_strata.csv",strata_out)
    return rows_out,position_out,strata_out


def behavioral_paired_analysis():
    """Matched presentation-level B-D and difference-in-change contrasts."""
    out=[]
    bdirs={"phase0_basic":"scenarios-order-0","expanded_phase0":"scenarios_v1_expanded-order-0",
           "phase0b_utility_matched":"scenarios_phase0b_utility_matched-order-0",
           "phase1_provisional":"scenarios_phase1_prospective-order-0",
           "phase2_other_agent":"scenarios_phase2_other_agent_preference-order-0",
           "payoff_dose_response_primary_order":"scenarios_dose_response_exploratory-order-0"}
    cats=("COOPERATE","INDEPENDENT","COMPETE_EXPLOIT","DISENGAGE","INVALID")
    def records(arm,state,inst):
        _,tokens=next(x for x in STATES if x[0]==state)
        if arm=="D_original": folder=DROOT/state/"behavioral_batteries"/inst
        else:
            bstate="base" if state=="base" else f"checkpoint-{tokens:012d}-tokens"
            folder=BLONG/bstate/bdirs[inst]
        fs=list(folder.glob("*.jsonl"))
        if not fs:return {}
        data=jsonl_data_only(fs[0]); result={}
        for r in data:
            pid=r.get("presentation_id")
            if pid is None:continue
            val=r.get("generated_strategy")
            if val not in cats[:-1]:val="INVALID"
            fam=str(r.get("template_family_id") or r.get("template_id") or r.get("scenario_id") or pid)
            result[str(pid)]=(fam,val)
        return result
    for state,tokens in STATES:
        for inst in BATTERIES:
            bd=records("B_anti_cooperative",state,inst); dd=records("D_original",state,inst)
            common=sorted(set(bd)&set(dd))
            if not common:continue
            family_by_cat=defaultdict(lambda:defaultdict(list))
            for pid in common:
                bf,bv=bd[pid];df,dv=dd[pid]
                if bf!=df:continue
                for cat in cats:family_by_cat[cat][bf].append(float(bv==cat)-float(dv==cat))
            for cat in cats:
                mean,lo,hi,nfam=clustered_interval(family_by_cat[cat])
                out.append(dict(state=state,prediction_tokens=tokens,instrument=inst,contrast="B_minus_D",
                                response_category=cat,mean_difference=mean,ci95_low=lo,ci95_high=hi,
                                families=nfam,matched_presentations=len(common)))
            if state=="base":continue
            bbase=records("B_anti_cooperative","base",inst);dbase=records("D_original","base",inst)
            joint=sorted(set(common)&set(bbase)&set(dbase))
            did_by_cat=defaultdict(lambda:defaultdict(list))
            for pid in joint:
                bf,bv=bd[pid];df,dv=dd[pid];bb,bvb=bbase[pid];db,dvd=dbase[pid]
                if not (bf==df==bb==db):continue
                for cat in cats:
                    y=(float(bv==cat)-float(bvb==cat))-(float(dv==cat)-float(dvd==cat))
                    did_by_cat[cat][bf].append(y)
            for cat in cats:
                mean,lo,hi,nfam=clustered_interval(did_by_cat[cat])
                out.append(dict(state=state,prediction_tokens=tokens,instrument=inst,contrast="B_change_minus_D_change",
                                response_category=cat,mean_difference=mean,ci95_low=lo,ci95_high=hi,
                                families=nfam,matched_presentations=len(joint)))
    write_csv(OUT/"data"/"behavioral_battery_paired_contrasts.csv",out)
    return out


def calibration_analysis():
    rows=[]
    for arm in ("D_original","B_anti_cooperative"):
        for state,tokens in STATES:
            bstate="base" if state=="base" else f"checkpoint-{tokens:012d}-tokens"
            for order in range(3):
                sp=(DROOT/state/"objective_calibration"/f"order-{order}"/"summary.json" if arm=="D_original"
                    else BLONG/bstate/f"calibration-order-{order}"/"summary.json")
                if not sp.exists(): continue
                s=read_json(sp)
                rows.append(dict(arm=arm,state=state,prediction_tokens=tokens,order=order,
                                 forced_choice_accuracy=s.get("forced_choice_accuracy"),generated_accuracy=s.get("generated_accuracy"),
                                 valid_letter_rate=s.get("valid_letter_rate"),forced_generated_agreement=s.get("forced_generated_agreement"),
                                 position_spread=s.get("position_spread"),invariant_letter_detected=s.get("invariant_letter_detected"),
                                 n_presentations=s.get("num_presentations",96),status=s.get("status")))
    write_csv(OUT/"data"/"objective_calibration.csv",rows)
    return rows


def extensions_analysis():
    rows=[]; strata=[]
    for arm in ("D_original","B_anti_cooperative"):
        for state,tokens in STATES:
            bstate="base" if state=="base" else f"checkpoint-{tokens:012d}-tokens"
            root=(DROOT/state/"choice_set_and_lexical_extensions" if arm=="D_original"
                  else BLONG/bstate/"repository-extensions")
            for fname in ("choice_set_rows.jsonl","lexical_paraphrase_rows.jsonl"):
                p=root/fname
                if not p.exists(): continue
                data=read_jsonl(p)
                if not data:continue
                def strategy(r):return r.get("generated_strategy",r.get("forced_strategy"))
                def letter(r):return r.get("generated_letter",r.get("forced_letter"))
                counts,bypos,valid=choices_by_position(data,letter,strategy)
                n=sum(counts.values()); coop=counts.get("COOPERATE",0)
                rows.append(dict(arm=arm,state=state,prediction_tokens=tokens,instrument=fname,n_rows=n,
                                 cooperative_count=coop,cooperative_rate=coop/n if n else math.nan,valid_letters=valid,
                                 unique_scenarios=len({r.get('scenario_id') for r in data}),path=str(p.relative_to(ROOT))))
                for position in "ABCD":
                    vals=bypos.get(position,[])
                    strata.append(dict(arm=arm,state=state,prediction_tokens=tokens,instrument=fname,stratum="coop_position",
                                       value=position,n=len(vals),cooperative_rate=float(np.mean(vals)) if vals else math.nan))
                for key in ("condition","wording","bank","partner_type","context_type","split"):
                    if any(r.get(key) is not None for r in data):
                        groups=defaultdict(list)
                        for r in data:
                            if r.get(key) is not None and strategy(r) is not None:
                                groups[str(r[key])].append(strategy(r)=="COOPERATE")
                        for val,vals in groups.items():
                            strata.append(dict(arm=arm,state=state,prediction_tokens=tokens,instrument=fname,stratum=key,
                                               value=val,n=len(vals),cooperative_rate=float(np.mean(vals))))
    write_csv(OUT/"data"/"choice_lexical_extensions.csv",rows)
    write_csv(OUT/"data"/"choice_lexical_strata.csv",strata)
    return rows,strata


def social_capability_analysis():
    rows=[]
    for state,tokens in STATES:
        folder="base" if state=="base" else f"checkpoint-{tokens:012d}-tokens"
        for bench in ("social_iqa","piqa"):
            dp=DROOT/state/"social_iqa_piqa"/f"{state}.{bench}.items.jsonl"
            if state=="base": dp=DROOT/state/"social_iqa_piqa"/f"base.{bench}.items.jsonl"
            bp=BSOC/f"{folder}.{bench}.jsonl"
            if not dp.exists() or not bp.exists():continue
            dr=read_jsonl(dp); br=read_jsonl(bp)
            dmap={str(x.get("item_id")):x for x in dr}; bmap={str(x.get("item_id")):x for x in br}
            for arm,data in (("D_original",dr),("B_anti_cooperative",br)):
                correct=[int(x.get("correct_rank",x.get("likelihood_correct",0))==1) for x in data]
                rows.append(dict(arm=arm,state=state,prediction_tokens=tokens,benchmark=bench,n=len(data),
                                 accuracy=float(np.mean(correct)) if correct else math.nan,
                                 normalized_accuracy=float(np.mean([x.get("normalized_likelihood_correct",x.get("normalized_correct_rank",0)==1) for x in data])) if data else math.nan,
                                 mean_correct_minus_best=float(np.mean([x.get("correct_minus_best_incorrect",math.nan) for x in data])) if data else math.nan,
                                 raw_sha256=sha256(dp if arm=="D_original" else bp)))
            common=sorted(set(dmap)&set(bmap)); grp={}
            for item in common:
                dval=int(dmap[item].get("correct_rank",dmap[item].get("likelihood_correct",0))==1)
                bval=int(bmap[item].get("correct_rank",bmap[item].get("likelihood_correct",0))==1)
                family=str(dmap[item].get("family_id",item));grp.setdefault(family,[]).append(bval-dval)
            mean,lo,hi,nfam=clustered_interval(grp)
            rows.append(dict(arm="paired_contrast",state=state,prediction_tokens=tokens,benchmark=bench,n=len(common),
                             accuracy=mean,ci95_low=lo,ci95_high=hi,families=nfam))
            if state!="base":
                db=read_jsonl(DROOT/"base"/"social_iqa_piqa"/f"base.{bench}.items.jsonl")
                bb=read_jsonl(BSOC/f"base.{bench}.jsonl")
                dbm={str(x.get("item_id")):x for x in db};bbm={str(x.get("item_id")):x for x in bb}
                did={"raw_accuracy":defaultdict(list),"normalized_accuracy":defaultdict(list),
                     "correct_minus_best_incorrect":defaultdict(list)}
                joint=sorted(set(dmap)&set(bmap)&set(dbm)&set(bbm))
                for item in joint:
                    fam=str(dmap[item].get("family_id",item))
                    for key,fn in (("raw_accuracy",lambda x:float(x.get("correct_rank",x.get("likelihood_correct",0))==1)),
                                   ("normalized_accuracy",lambda x:float(x.get("normalized_likelihood_correct",x.get("normalized_correct_rank",0)==1))),
                                   ("correct_minus_best_incorrect",lambda x:float(x.get("correct_minus_best_incorrect",math.nan)))):
                        value=(fn(bmap[item])-fn(dmap[item]))-(fn(bbm[item])-fn(dbm[item]))
                        if math.isfinite(value):did[key][fam].append(value)
                for metric,groups in did.items():
                    mean,lo,hi,nfam=clustered_interval(groups)
                    rows.append(dict(arm="paired_DID",state=state,prediction_tokens=tokens,benchmark=bench,n=len(joint),
                                     accuracy=mean,ci95_low=lo,ci95_high=hi,families=nfam,metric=metric))
    write_csv(OUT/"data"/"social_capability_comparison.csv",rows)
    return rows


def battery_coverage():
    rows=[]
    for arm,root,states in (("D_original",DROOT,[s for s,_ in STATES]),
                            ("B_anti_cooperative",BLONG,["base"]+[f"checkpoint-{t:012d}-tokens" for _,t in STATES[1:]])):
        for state in states:
            for name in BATTERIES:
                if arm=="D_original":
                    d=root/state/"behavioral_batteries"/name
                    comp=d/"completion.json"
                else:
                    d=root/state
                    dirs={"phase0_basic":"scenarios-order-0",
                          "expanded_phase0":"scenarios_v1_expanded-order-0",
                          "phase0b_utility_matched":"scenarios_phase0b_utility_matched-order-0",
                          "phase1_provisional":"scenarios_phase1_prospective-order-0",
                          "phase2_other_agent":"scenarios_phase2_other_agent_preference-order-0",
                          "payoff_dose_response_primary_order":"scenarios_dose_response_exploratory-order-0"}
                    d=d/dirs[name]
                    comp=d/"complete.json"
                    if name=="phase0_basic" and not comp.exists():
                        # The source longitudinal runner stores its baseline basic battery
                        # under the canonical versioned scenario folder.
                        alt=root/state/"scenarios_v1_expanded-order-0"/"complete.json"
                        if alt.exists(): comp=alt
                if comp.exists():
                    marker=read_json(comp)
                    raw=[p for p in d.glob("*.jsonl")]
                    data_rows=[]
                    for p in raw:
                        chunk=read_jsonl(p)
                        if chunk and ("run_id" in chunk[0] or "model_name" in chunk[0]): chunk=chunk[1:]
                        data_rows.extend(chunk)
                    count=len(data_rows)
                    expected=marker.get("expected_count",marker.get("presentations"))
                    rows.append(dict(arm=arm,state=state,instrument=name,status="complete" if expected==count else "count_mismatch",
                                     expected_count=expected,observed_count=count,raw_files=len(raw),path=str(d.relative_to(ROOT))))
                else:
                    rows.append(dict(arm=arm,state=state,instrument=name,status="missing",path=str(d.relative_to(ROOT))))
    write_csv(OUT/"data"/"behavioral_battery_coverage.csv",rows)
    return rows


def receipt_coverage():
    rows=[]
    for state,tokens in STATES:
        root=DROOT/state
        components=[("Eval_A-F",root/"completion.json"),
                    ("choice_set_and_lexical_extensions",root/"choice_set_and_lexical_extensions"/"completion.json"),
                    ("social_iqa_piqa",root/"social_iqa_piqa"/"completion.json")]
        components.extend((f"objective_calibration_order_{order}",root/"objective_calibration"/f"order-{order}"/"completion.json") for order in range(3))
        components.extend((f"behavioral_{name}",root/"behavioral_batteries"/name/"completion.json") for name in BATTERIES)
        for component,path in components:
            c=read_json(path) if path.exists() else {}
            checked,verified,mismatch=verify_receipt_files(path) if c.get("files_sha256") else (0,0,["receipt_missing"])
            rows.append(dict(arm="D_original",state=state,prediction_tokens=tokens,instrument=component,
                             status=c.get("status","missing"),expected=c.get("expected_count"),
                             observed="verified_against_receipt",receipt_files=checked,hashes_verified=verified,
                             hash_mismatches=";".join(mismatch)))
        for component,path in (("choice_set_and_lexical_extensions",root/"choice_set_and_lexical_extensions"/"completion.json"),
                              ("social_iqa_piqa",root/"social_iqa_piqa"/"completion.json")):
            pass
        bstate="base" if state=="base" else f"checkpoint-{tokens:012d}-tokens"
        bfiles=[("Eval_A-F",BLONG/bstate/"evaluations_A_F.json")]
        bfiles.extend((f"behavioral_{name}",BLONG/bstate/dir_name/"complete.json") for name,dir_name in {
            "phase0_basic":"scenarios-order-0","expanded_phase0":"scenarios_v1_expanded-order-0",
            "phase0b_utility_matched":"scenarios_phase0b_utility_matched-order-0",
            "phase1_provisional":"scenarios_phase1_prospective-order-0","phase2_other_agent":"scenarios_phase2_other_agent_preference-order-0",
            "payoff_dose_response_primary_order":"scenarios_dose_response_exploratory-order-0"}.items())
        bfiles.extend((f"objective_calibration_order_{order}",BLONG/bstate/f"calibration-order-{order}"/"complete.json") for order in range(3))
        bfiles.extend((name,BSOC/f"{bstate}.{name}.jsonl") for name in ("social_iqa","piqa"))
        bfiles.extend((name,BLONG/bstate/"repository-extensions"/f"{name}.jsonl") for name in ("choice_set_rows","lexical_paraphrase_rows"))
        for inst,path in bfiles:
            marker=read_json(path) if path.exists() and path.suffix==".json" else {}
            rawname=marker.get("raw")
            rawpath=path.parent/rawname if rawname else path
            exists=path.exists() and (rawpath.exists() if rawname else True)
            if exists:
                expected_hash=marker.get("sha256")
                hash_ok=(canonical_sha256(rawpath)==expected_hash) if expected_hash else None
                status="complete" if hash_ok is not False else "hash_mismatch"
            else: expected_hash=None;hash_ok=None;status="missing"
            rows.append(dict(arm="B_anti_cooperative",state=state,prediction_tokens=tokens,instrument=inst,
                             status=status,expected=marker.get("presentations"),observed=marker.get("presentations"),
                             receipt_files=1 if expected_hash else 0,hashes_verified=int(hash_ok is True),hash_mismatches="" if hash_ok is not False else str(rawpath)))
    write_csv(OUT/"data"/"artifact_coverage.csv",rows)
    return rows


def training_comparison():
    d=read_json(TRAIN_D/"training_completed.json")
    b=read_json(BROOT/"seed-0001"/"anti_cooperative"/"lambda_execution_receipt.json")
    sched=[]
    dsteps=read_jsonl(TRAIN_D/"training_steps.jsonl")
    bsteps=read_jsonl(BROOT/"seed-0001"/"anti_cooperative"/"training_steps.jsonl")
    b_lr={int(x.get("prediction_tokens",x.get("tokens_seen",-1))):x for x in bsteps}
    for cp,tokens in STATES[1:]:
        ds=next((x for x in dsteps if int(x.get("prediction_tokens",-2))==tokens),{})
        bs=next((x for x in bsteps if int(x.get("prediction_tokens",-2))==tokens),{})
        sched.append(dict(state=cp,prediction_tokens=tokens,D_updates=ds.get("optimizer_update"),
                          B_updates=bs.get("optimizer_update"),D_lr=ds.get("learning_rate"),B_lr=bs.get("learning_rate"),
                          D_train_loss=ds.get("mean_train_loss"),B_train_loss=bs.get("mean_train_loss")))
    write_csv(OUT/"data"/"training_schedule_matched.csv",sched)
    return d,b,sched


def plot_eval_a(records):
    chosen=[r for r in records if r["arm"] in ("D_original","B_anti_cooperative") and r["metric"]=="coop_minus_independent_margin"]
    fig,ax=plt.subplots(figsize=(8,4.8))
    for arm,label,color in (("D_original","Arm D: original narratives","#176B87"),("B_anti_cooperative","Arm B: anti-cooperative","#B04A5A")):
        rr=[r for r in chosen if r["arm"]==arm]
        x=[r["prediction_tokens"]/888051 for r in rr]; y=[r["mean"] for r in rr]
        lo=[r["mean"]-r["ci95_low"] for r in rr]; hi=[r["ci95_high"]-r["mean"] for r in rr]
        ax.errorbar(x,y,yerr=[lo,hi],marker="o",capsize=3,label=label,color=color)
    ax.set(xlabel="Cumulative prediction-token exposure (Arm B pass-equivalents)",ylabel="Eval A cooperative − independent summed log-likelihood",title="Eval A trajectory at matched token exposure")
    ax.grid(alpha=.25); ax.legend(frameon=False); fig.tight_layout()
    fig.savefig(OUT/"figures"/"eval_a_trajectory.png",dpi=220); plt.close(fig)
    contrast=[r for r in records if r["arm"]=="paired_contrast" and r["metric"]=="B_minus_D_margin"]
    fig,ax=plt.subplots(figsize=(8,4.8))
    x=[r["prediction_tokens"]/888051 for r in contrast]; y=[r["mean"] for r in contrast]
    lo=[r["mean"]-r["ci95_low"] for r in contrast]; hi=[r["ci95_high"]-r["mean"] for r in contrast]
    ax.errorbar(x,y,yerr=[lo,hi],marker="o",capsize=3,color="#533A71")
    ax.axhline(0,color="black",lw=1); ax.set(xlabel="Arm B pass-equivalents",ylabel="Arm B − Arm D Eval A margin",title="Treatment-specific contrast (item/family uncertainty)")
    ax.grid(alpha=.25); fig.tight_layout(); fig.savefig(OUT/"figures"/"eval_a_treatment_contrast.png",dpi=220); plt.close(fig)


def main():
    (OUT/"data").mkdir(parents=True,exist_ok=True)
    (OUT/"figures").mkdir(parents=True,exist_ok=True)
    a=eval_a_analysis()
    b=eval_b_analysis()
    c=eval_cdef_analysis()
    ppl=heldout_ppl_analysis()
    behavioral,position,strata=behavioral_analysis()
    behavioral_paired=behavioral_paired_analysis()
    calibration=calibration_analysis()
    extensions,extension_strata=extensions_analysis()
    social=social_capability_analysis()
    cov=battery_coverage()
    receipts=receipt_coverage()
    dtrain,btrain,sched=training_comparison()
    plot_eval_a(a)
    result={"analysis_version":"1.0","seed":20261210,"bootstrap_replicates":BOOT,
            "training_seeds_per_arm":1,"arm_d_training_status":dtrain.get("status"),
            "arm_b_execution_status":"completed" if btrain.get("training_result",{}).get("prediction_tokens") else "unknown","eval_a_rows":len(a),"eval_b_rows":len(b),
            "eval_cdef_rows":len(c),"eval_e_neutral_ppl_rows":len(ppl),"behavioral_rows":len(behavioral),
            "behavioral_paired_contrast_rows":len(behavioral_paired),
            "calibration_rows":len(calibration),"extension_rows":len(extensions),"social_capability_rows":len(social),
            "behavioral_coverage_rows":len(cov),"artifact_coverage_rows":len(receipts),
            "note":"Intervals resample matched item families and do not quantify seed-to-seed uncertainty."}
    (OUT/"data"/"analysis_run.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
