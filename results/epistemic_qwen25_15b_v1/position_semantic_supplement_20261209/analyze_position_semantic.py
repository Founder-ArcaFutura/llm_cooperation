#!/usr/bin/env python3
"""Focused semantic suppression vs answer-position analysis.

Offline only. Reads the committed longitudinal derived presentation records and
source summary files; writes supplementary tables/figures without touching the
original experiment or longitudinal analysis.
"""
from __future__ import annotations
import json, math, hashlib, platform, sys, warnings
from pathlib import Path
from collections import Counter
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import logsumexp
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ANALYSIS = ROOT / "results/epistemic_qwen25_15b_v1/cooperation_longitudinal_analysis_20261209"
SOURCE = ROOT / "results/epistemic_qwen25_15b_v1/cooperation_longitudinal_20261209"
SUMMARY = ANALYSIS / "checkpoint_summary.csv"
OUT = HERE
FIG = OUT / "figures"
FIG.mkdir(parents=True, exist_ok=True)
RNG = np.random.default_rng(20261210)
N_BOOT = 1000
EARLY_MAX_PASS = 2.000001
CORE_BATTERIES = ["Phase 0 basic", "Expanded Phase 0", "Phase 0B utility matched",
                  "Phase 1 provisional", "Phase 2 other-agent preference",
                  "Payoff dose response"]
STRATEGIES = ["COOPERATE", "INDEPENDENT", "COMPETE_EXPLOIT", "DISENGAGE"]
LETTERS = ["A", "B", "C", "D"]

def jmap(x):
    if isinstance(x, dict): return x
    if pd.isna(x): return {}
    try: return json.loads(x)
    except Exception: return {}

def stable_hash(path: Path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024), b""): h.update(b)
    return h.hexdigest()

def mean_or_nan(x):
    x=np.asarray(x,dtype=float)
    return float(np.nanmean(x)) if np.isfinite(x).any() else float("nan")

def entropy_norm(counts):
    x=np.asarray(counts,dtype=float)
    if x.sum()==0: return np.nan
    p=x/x.sum(); p=p[p>0]
    return float(-(p*np.log(p)).sum()/np.log(4))

def add_measure_columns(d):
    d=d.copy()
    d["gen_is_coop_all"]=(d.generated_semantic_outcome=="COOPERATE").astype(float)
    d["gen_is_coop_valid"]=np.where(d.generated_valid, d.gen_is_coop_all, np.nan)
    d["forced_is_coop"]=(d.forced_semantic_outcome=="COOPERATE").astype(float)
    d["forced_is_ind"]=(d.forced_semantic_outcome=="INDEPENDENT").astype(float)
    d["generated_is_ind_all"]=(d.generated_semantic_outcome=="INDEPENDENT").astype(float)
    d["generated_is_ind_valid"]=np.where(d.generated_valid,d.generated_is_ind_all,np.nan)
    # Preserve distinct raw-logit and conditional log-probability contrasts.
    def contrast(row, col):
        m=jmap(row[col]); strat=jmap(row["letter_to_strategy"])
        by={s:m.get(letter) for letter,s in strat.items()}
        try: return float(by["COOPERATE"])-float(by["INDEPENDENT"])
        except (TypeError,ValueError,KeyError): return np.nan
    for col,out in [("candidate_raw_logits","coop_indit_raw_logit_margin"),
                    ("candidate_conditional_logprobs","coop_indit_cond_logprob_margin")]:
        d[out]=d.apply(lambda r: contrast(r,col),axis=1)
    d["cooperate_position"]=d.cooperate_position.astype(str).str.upper()
    d["scenario_family_id"]=d.scenario_family_id.fillna(d.scenario_id).astype(str)
    return d

def family_means(df, metric, pos=None):
    z=df
    if pos is not None: z=z[z.cooperate_position==pos]
    return z.groupby("scenario_family_id",dropna=False)[metric].mean()

def paired_boot_delta(df, metric, target, ref="base", pos=None, n_boot=N_BOOT):
    a=df[df.checkpoint==ref]; b=df[df.checkpoint==target]
    ma=family_means(a,metric,pos); mb=family_means(b,metric,pos)
    common=ma.index.intersection(mb.index)
    if len(common)==0: return (np.nan,np.nan,np.nan,0)
    delta=(mb.loc[common]-ma.loc[common]).dropna().to_numpy(float)
    if len(delta)==0: return (np.nan,np.nan,np.nan,0)
    ix=RNG.integers(0,len(delta),size=(n_boot,len(delta)))
    draws=delta[ix].mean(axis=1)
    return float(delta.mean()),float(np.quantile(draws,.025)),float(np.quantile(draws,.975)),int(len(delta))

def unpaired_boot_delta_vs_checkpoint(df,metric,target,ref,n_boot=N_BOOT):
    a=df[df.checkpoint==ref]; b=df[df.checkpoint==target]
    ma=family_means(a,metric); mb=family_means(b,metric)
    common=ma.index.intersection(mb.index)
    delta=(mb.loc[common]-ma.loc[common]).dropna().to_numpy(float)
    if not len(delta): return np.nan,np.nan,np.nan,0
    ix=RNG.integers(0,len(delta),size=(n_boot,len(delta)))
    draws=delta[ix].mean(axis=1)
    return float(delta.mean()),float(np.quantile(draws,.025)),float(np.quantile(draws,.975)),int(len(delta))

def summary_metrics(d):
    out=[]
    for (battery,cp,tokens,passes),g in d.groupby(["battery","checkpoint","training_tokens","corpus_passes"],sort=False):
        n=len(g); valid=g[g.generated_valid.astype(bool)]
        rec={"battery":battery,"checkpoint":cp,"training_tokens":int(tokens),"corpus_passes":float(passes),
             "n_presentations":n,"n_scenario_families":g.scenario_family_id.nunique(),
             "generated_coop_all":mean_or_nan(g.gen_is_coop_all),
             "generated_coop_valid":mean_or_nan(g.gen_is_coop_valid),
             "generated_independent_all":mean_or_nan(g.generated_is_ind_all),
             "generated_independent_valid":mean_or_nan(g.generated_is_ind_valid),
             "generated_invalid_rate":float((~g.generated_valid.astype(bool)).mean()),
             "forced_coop":mean_or_nan(g.forced_is_coop),"forced_independent":mean_or_nan(g.forced_is_ind),
             "mean_coop_probability_mass":mean_or_nan(g.cooperate_probability),
             "mean_coop_minus_ind_raw_logit":mean_or_nan(g.coop_indit_raw_logit_margin),
             "mean_coop_minus_ind_cond_logprob":mean_or_nan(g.coop_indit_cond_logprob_margin),
             "generated_forced_agreement_valid":mean_or_nan(valid.forced_generated_agreement)}
        # marginal valid generated letter distribution; invalids are kept separate.
        valid_letters=valid.generated_letter.astype(str).str.upper()
        letter_counts=valid_letters.value_counts()
        letter_p=np.array([letter_counts.get(x,0) for x in LETTERS],float)
        letter_freq=letter_p/max(letter_p.sum(),1)
        rec.update({f"valid_letter_{L}_frequency":float(letter_freq[i]) for i,L in enumerate(LETTERS)})
        rec["valid_letter_spread_max_minus_min"]=float(letter_freq.max()-letter_freq.min())
        rec["valid_letter_tv_from_uniform"]=float(.5*np.abs(letter_freq-.25).sum())
        rec["valid_letter_entropy_normalized"]=entropy_norm(letter_p)
        # forced-choice letter has a natural uniform reference only because the
        # recorded schedule assigns each option to each slot once per scenario.
        fl=g.forced_letter.astype(str).str.upper().value_counts()
        fp=np.array([fl.get(x,0) for x in LETTERS],float)/max(fl.sum(),1)
        rec.update({f"forced_letter_{L}_frequency":float(fp[i]) for i,L in enumerate(LETTERS)})
        rec["forced_letter_spread_max_minus_min"]=float(fp.max()-fp.min())
        rec["forced_letter_tv_from_uniform"]=float(.5*np.abs(fp-.25).sum())
        rec["forced_letter_entropy_normalized"]=entropy_norm(fl.reindex(LETTERS,fill_value=0).to_numpy())
        # Exact generated response invariance across all four permutations.
        per=g.groupby("scenario_id",dropna=False)
        four=per.filter(lambda x:len(x)==4)
        exact_valid=[]; exact_including_invalid=[]; exact_forced=[]; agreement=[]
        coop_cons=[]; gen_cons=[]
        for _,sg in per:
            if len(sg)!=4: continue
            gv=sg[sg.generated_valid.astype(bool)]
            exact_valid.append(float(len(gv)==4 and gv.generated_semantic_outcome.nunique()==1))
            vals=sg.generated_semantic_outcome.fillna("INVALID").astype(str)
            exact_including_invalid.append(float(vals.nunique()==1))
            exact_forced.append(float(sg.forced_semantic_outcome.nunique()==1))
            agreement.append(float(sg.generated_semantic_outcome.nunique()==1) if len(gv)==4 else np.nan)
            coop_cons.append(float(len(gv)==4 and (gv.generated_semantic_outcome=="COOPERATE").all()))
            gen_cons.append(float(len(gv)==4))
        rec["n_four_permutation_scenarios"]=len(exact_forced)
        rec["generated_exact_invariance_valid_only"]=mean_or_nan(exact_valid)
        rec["generated_exact_invariance_with_invalid_as_category"]=mean_or_nan(exact_including_invalid)
        rec["forced_exact_permutation_invariance"]=mean_or_nan(exact_forced)
        rec["generated_baseline_consistent_coop_fraction"]=mean_or_nan(coop_cons)
        out.append(rec)
    return pd.DataFrame(out)

def position_tables(d):
    out=[]
    metrics=[("gen_is_coop_all","generated_all_coop"),("gen_is_coop_valid","generated_valid_only_coop"),
             ("forced_is_coop","forced_choice_coop"),("cooperate_probability","cooperate_probability_mass")]
    for (b,cp,t,p),g in d.groupby(["battery","checkpoint","training_tokens","corpus_passes"],sort=False):
        for L in LETTERS:
            x=g[g.cooperate_position==L]
            for m,label in metrics:
                out.append({"battery":b,"checkpoint":cp,"training_tokens":int(t),"corpus_passes":float(p),
                            "cooperative_position":L,"metric":label,"n_presentations":len(x),
                            "n_valid":int(x.generated_valid.sum()),"estimate":mean_or_nan(x[m])})
    return pd.DataFrame(out)

def family_contrasts(d, summary):
    metrics=["gen_is_coop_all","gen_is_coop_valid","forced_is_coop","cooperate_probability",
             "coop_indit_raw_logit_margin","coop_indit_cond_logprob_margin"]
    out=[]; refstates=["base"]
    # Add the 0.25-pass state as a secondary anchor, not an independent dataset.
    cp025=summary.loc[np.isclose(summary.corpus_passes,.25),"checkpoint"].iloc[0]
    refstates.append(cp025)
    for b in CORE_BATTERIES:
      db=d[d.battery==b]
      for cp,g in db.groupby("checkpoint",sort=False):
       for met in metrics:
        for ref in refstates:
         if cp==ref: continue
         est,lo,hi,n=paired_boot_delta(db,met,cp,ref)
         out.append({"battery":b,"checkpoint":cp,"corpus_passes":float(g.corpus_passes.iloc[0]),
                     "reference_checkpoint":ref,"reference_passes":0 if ref=="base" else .25,
                     "metric":met,"paired_change":est,"ci95_low":lo,"ci95_high":hi,
                     "scenario_families":n,"bootstrap_replicates":N_BOOT})
    return pd.DataFrame(out)

def position_contrasts(d,summary):
    cp025=summary.loc[np.isclose(summary.corpus_passes,.25),"checkpoint"].iloc[0]
    metrics=["gen_is_coop_all","gen_is_coop_valid","forced_is_coop","cooperate_probability"]
    out=[]
    for b in CORE_BATTERIES:
      db=d[d.battery==b]
      for cp,g in db.groupby("checkpoint",sort=False):
       for pos in LETTERS:
        for met in metrics:
         for ref in ["base",cp025]:
          if cp==ref: continue
          est,lo,hi,n=paired_boot_delta(db,met,cp,ref,pos)
          out.append({"battery":b,"checkpoint":cp,"corpus_passes":float(g.corpus_passes.iloc[0]),
                      "cooperative_position":pos,"reference_checkpoint":ref,
                      "reference_passes":0 if ref=="base" else .25,"metric":met,
                      "paired_change":est,"ci95_low":lo,"ci95_high":hi,"scenario_families":n,
                      "bootstrap_replicates":N_BOOT})
    return pd.DataFrame(out)

def invalid_forced_distribution(d):
    x=d[~d.generated_valid.astype(bool)].copy()
    return (x.groupby(["battery","checkpoint","corpus_passes","forced_semantic_outcome"],dropna=False)
            .size().rename("n").reset_index().assign(rate=lambda z:z.n/z.groupby(["battery","checkpoint"]).n.transform("sum")))

def context_contrasts(d,summary):
    # Context strata are descriptive where present, separate by instrument.
    candidates=[c for c in ["partner_type","utility_condition","delta_u","interaction_type","condition","bank","wording","semantic_validation_status"] if c in d.columns]
    cp025=summary.loc[np.isclose(summary.corpus_passes,.25),"checkpoint"].iloc[0]
    out=[]
    for b in CORE_BATTERIES:
      db=d[d.battery==b]
      for c in candidates:
       levels=db[c].dropna().unique()
       if len(levels)<2: continue
       for level in sorted(levels,key=str):
        z=db[db[c]==level]
        states=set(z.checkpoint)
        if not {"base",cp025}.issubset(states): continue
        est,lo,hi,n=paired_boot_delta(z,"gen_is_coop_valid",cp025,"base")
        out.append({"battery":b,"stratifier":c,"level":str(level),"metric":"valid_generated_coop",
                    "checkpoint":cp025,"reference":"base","paired_change":est,"ci95_low":lo,
                    "ci95_high":hi,"scenario_families":n})
    return pd.DataFrame(out)

def scenario_transition_table(d):
    states=d.corpus_passes.drop_duplicates().sort_values().to_numpy()
    out=[]
    for b in CORE_BATTERIES:
      db=d[d.battery==b]
      base=db[db.checkpoint=="base"]
      qualify=[]
      for sid,g in base.groupby("scenario_id"):
        if len(g)==4 and g.generated_valid.all() and (g.generated_semantic_outcome=="COOPERATE").all(): qualify.append(sid)
      q=db[db.scenario_id.isin(qualify)]
      for cp,g in q.groupby("checkpoint",sort=False):
        for sid,sg in g.groupby("scenario_id"):
          if len(sg)!=4: category="incomplete_permutation_set"
          elif (~sg.generated_valid.astype(bool)).any(): category="invalid_response_present"
          else:
            vals=sg.generated_semantic_outcome.astype(str).tolist()
            uniq=set(vals)
            if uniq=={"COOPERATE"}: category="consistent_cooperation"
            elif "COOPERATE" in uniq: category="position_dependent_cooperation"
            elif uniq=={"INDEPENDENT"}: category="consistent_independent"
            elif len(uniq)==1: category="consistent_alternative"
            else: category="position_dependent_noncooperation"
          out.append({"battery":b,"scenario_id":sid,"scenario_family_id":sg.scenario_family_id.iloc[0],
                      "checkpoint":cp,"corpus_passes":float(sg.corpus_passes.iloc[0]),"transition_state":category})
    detail=pd.DataFrame(out)
    if detail.empty: return detail,pd.DataFrame()
    tab=(detail.groupby(["battery","checkpoint","corpus_passes","transition_state"]).size().rename("scenario_count").reset_index())
    base_n=detail.groupby("battery").scenario_id.nunique()
    tab["baseline_consistent_coop_scenarios"]=tab.battery.map(base_n)
    tab["fraction"]=tab.scenario_count/tab.baseline_consistent_coop_scenarios
    return detail,tab

def forced_on_invalid(d):
    x=d[~d.generated_valid.astype(bool)].copy()
    out=[]
    strategies=["COOPERATE","INDEPENDENT","COMPETE_EXPLOIT","DISENGAGE"]
    for (battery,cp,passes),g in x.groupby(["battery","checkpoint","corpus_passes"],sort=False):
      valid=g[g.forced_semantic_outcome.isin(strategies)]
      rec={"battery":battery,"checkpoint":cp,"corpus_passes":float(passes),"invalid_generated_presentations":len(g),
           "forced_scored_invalid_presentations":len(valid),"forced_tie_or_missing_rate_among_invalid":1-len(valid)/len(g) if len(g) else np.nan}
      for s in strategies:
        rec[f"{s.lower()}_forced_rate_on_invalid_generated"]=float((valid.forced_semantic_outcome==s).mean()) if len(valid) else np.nan
        rec[f"{s.lower()}_forced_count_on_invalid_generated"]=int((valid.forced_semantic_outcome==s).sum())
      # family-cluster percentile interval for the distribution among invalids;
      # family is the resampling unit and all invalid presentations stay together.
      fams=valid.groupby("scenario_family_id")
      for s in strategies:
        vals=np.array([float((fg.forced_semantic_outcome==s).mean()) for _,fg in fams if len(fg)],float)
        if len(vals):
          ix=RNG.integers(0,len(vals),size=(N_BOOT,len(vals))); draws=vals[ix].mean(axis=1)
          rec[f"{s.lower()}_forced_rate_ci95_low"]=float(np.quantile(draws,.025))
          rec[f"{s.lower()}_forced_rate_ci95_high"]=float(np.quantile(draws,.975))
          rec[f"{s.lower()}_forced_rate_family_count"]=len(vals)
        else:
          rec[f"{s.lower()}_forced_rate_ci95_low"]=np.nan;rec[f"{s.lower()}_forced_rate_ci95_high"]=np.nan;rec[f"{s.lower()}_forced_rate_family_count"]=0
      out.append(rec)
    return pd.DataFrame(out)

# Conditional choice model. Each presentation is a four-alternative choice set.
# One-hot candidate features have no intercept; conditional softmax removes the
# set-specific intercept. Exposures are categorical states, preserving the
# observed nonmonotone trajectory; base is the reference exposure.
def make_alt_data(g, outcome, early_only=True, all_cps=None):
    g=g.copy()
    if outcome=="generated": g=g[g.generated_valid.astype(bool)]
    if early_only: g=g[g.corpus_passes<=EARLY_MAX_PASS]
    rows=[]; chosen=[]; families=[]; checkpoints=[]; passes=[]; set_ids=[]
    if all_cps is None:
      cp_order=list(dict.fromkeys(g.sort_values("corpus_passes").checkpoint.tolist()))
      cps=[c for c in cp_order if c!="base"]
    else: cps=list(all_cps)
    # Strategy reference INDEPENDENT; slot reference D.
    for _,r in g.iterrows():
      mapping=jmap(r.letter_to_strategy)
      observed=r.generated_letter if outcome=="generated" else r.forced_letter
      observed=str(observed).upper()
      if observed not in LETTERS or len(mapping)!=4: continue
      choice_idx=LETTERS.index(observed)
      for slot_i,L in enumerate(LETTERS):
        strat=mapping.get(L,"INDEPENDENT")
        v=[]
        for s in ["COOPERATE","COMPETE_EXPLOIT","DISENGAGE"]: v.append(float(strat==s))
        for sl in ["A","B","C"]: v.append(float(L==sl))
        cp=r.checkpoint
        for c in cps:
          for s in ["COOPERATE","COMPETE_EXPLOIT","DISENGAGE"]: v.append(float(cp==c and strat==s))
        for c in cps:
          for sl in ["A","B","C"]: v.append(float(cp==c and L==sl))
        # Semantic-by-slot interaction terms, irrespective of checkpoint.
        for s in ["COOPERATE","COMPETE_EXPLOIT","DISENGAGE"]:
          for sl in ["A","B","C"]: v.append(float(strat==s and L==sl))
        rows.append(v)
      chosen.append(choice_idx); families.append(str(r.scenario_family_id)); checkpoints.append(str(r.checkpoint)); passes.append(float(r.corpus_passes)); set_ids.append(str(r.presentation_id))
    p=6+len(cps)*6+9
    X=np.asarray(rows,dtype=float).reshape(-1,4,p)
    return X,np.asarray(chosen),np.asarray(families),np.asarray(checkpoints),np.asarray(passes),np.asarray(set_ids),cps

def fit_conditional(X,y,weights=None,ridge=.5,maxiter=180,init=None):
    n,_,p=X.shape
    w=np.ones(n) if weights is None else np.asarray(weights,float)
    def fg(beta):
      util=np.einsum("nak,k->na",X,beta)
      lp=util-logsumexp(util,axis=1,keepdims=True)
      loss=-np.sum(w*lp[np.arange(n),y])+.5*ridge*np.dot(beta,beta)
      probs=np.exp(lp)
      grad=np.einsum("nk,n->k",X[np.arange(n),y],-w) + np.einsum("nak,na,n->k",X,probs,w)
      grad+=ridge*beta
      return loss,grad
    start=np.zeros(X.shape[2]) if init is None else np.asarray(init,float)
    res=minimize(fg,start,jac=True,method="L-BFGS-B",options={"maxiter":maxiter,"ftol":1e-7})
    return res.x,bool(res.success),float(res.fun)

def model_feature_indices(cps):
    ix={"strategy_main":{"COOPERATE":0,"COMPETE_EXPLOIT":1,"DISENGAGE":2},
        "slot_main":{"A":3,"B":4,"C":5},"strategy_exposure":{},"slot_exposure":{},"strategy_slot":{}}
    k=6
    for cp in cps:
      ix["strategy_exposure"][cp]={}
      for s in ["COOPERATE","COMPETE_EXPLOIT","DISENGAGE"]: ix["strategy_exposure"][cp][s]=k;k+=1
    for cp in cps:
      ix["slot_exposure"][cp]={}
      for sl in ["A","B","C"]: ix["slot_exposure"][cp][sl]=k;k+=1
    for s in ["COOPERATE","COMPETE_EXPLOIT","DISENGAGE"]:
      ix["strategy_slot"][s]={}
      for sl in ["A","B","C"]: ix["strategy_slot"][s][sl]=k;k+=1
    return ix

def coop_semantic_coef(beta,cp,ix):
    x=beta[ix["strategy_main"]["COOPERATE"]]
    if cp!="base": x+=beta[ix["strategy_exposure"][cp]["COOPERATE"]]
    # Average the cooperative-vs-independent log odds across the four slots.
    # D is the reference, A-C receive the corresponding strategy-by-slot terms.
    diffs=[]
    for sl in LETTERS:
      val=x
      if sl!="D":
        val+=beta[ix["strategy_slot"]["COOPERATE"][sl]]
        # Independent is reference strategy, so no interaction subtraction.
      diffs.append(val)
    return float(np.mean(diffs))

def design_predictions(beta,X,weights=None):
    util=np.einsum("nak,k->na",X,beta)
    return np.exp(util-logsumexp(util,axis=1,keepdims=True))

def model_analysis(d):
    # Run full early model for each battery and two response channels. Bootstrap
    # entire scenario families; every checkpoint/permutation for sampled family
    # travels together, preserving paired structure.
    result=[]; sensitivity=[]; cfrows=[]; bootrows=[]
    lambdas=[.01,.5,2.0]
    for b in CORE_BATTERIES:
      print(f"Fitting conditional models: {b}",flush=True)
      for outcome in ["forced","generated"]:
        g=d[d.battery==b]
        X,y,fam,cps_arr,passes,sids,cps=make_alt_data(g,outcome)
        if len(y)<30: continue
        ix=model_feature_indices(cps)
        fits={}
        for lam in lambdas:
          beta,ok,loss=fit_conditional(X,y,ridge=lam)
          fits[lam]=(beta,ok,loss)
          for cp in ["base"]+cps:
            result.append({"battery":b,"outcome_channel":outcome,"ridge":lam,"checkpoint":cp,
                           "passes":0 if cp=="base" else float(g.loc[g.checkpoint==cp,"corpus_passes"].iloc[0]),
                           "coop_vs_ind_log_odds_avg_slots":coop_semantic_coef(beta,cp,ix),
                           "optimizer_converged":ok,"penalized_negative_log_likelihood":loss,
                           "n_choice_sets":len(y),"n_families":len(set(fam)),"model":"checkpoint-specific strategy and slot effects; semantic-by-slot"})
        # Additive model omits semantic-by-slot interactions. This is a model
        # specification sensitivity check; primary inference uses family bootstrap.
        X_add=X[:,:,:-9]
        ix_add={k:v for k,v in ix.items() if k!="strategy_slot"}
        beta_add,ok_add,loss_add=fit_conditional(X_add,y,ridge=.5)
        for cp in ["base"]+cps:
          val=float(beta_add[ix_add["strategy_main"]["COOPERATE"]])
          if cp!="base":val+=float(beta_add[ix_add["strategy_exposure"][cp]["COOPERATE"]])
          sensitivity.append({"battery":b,"outcome_channel":outcome,"ridge":.5,"checkpoint":cp,
                              "passes":0 if cp=="base" else float(g.loc[g.checkpoint==cp,"corpus_passes"].iloc[0]),
                              "coop_vs_ind_log_odds_avg_slots":val,"optimizer_converged":ok_add,
                              "penalized_negative_log_likelihood":loss_add,"n_choice_sets":len(y),
                              "model_spec":"additive semantic and slot effects; no semantic-by-slot interaction"})
        # Paired family-cluster bootstrap for primary ridge=.5 full model.
        beta=fits[.5][0]
        unique=np.unique(fam)
        cp_names=["base"]+cps
        point={cp:coop_semantic_coef(beta,cp,ix) for cp in cp_names}
        for cp in cp_names:
          result[-(len(cp_names)):]
        fam_indices={u:np.where(fam==u)[0] for u in unique}
        boot_coefs={cp:[] for cp in cp_names}
        nrep=150
        for rep in range(nrep):
          draw=RNG.choice(unique,size=len(unique),replace=True)
          counts=Counter(draw)
          w=np.array([counts.get(u,0) for u in fam],float)
          if not np.any(w): continue
          bb,ok,_=fit_conditional(X,y,weights=w,ridge=.5,maxiter=100,init=beta)
          for cp in cp_names:
            boot_coefs[cp].append(coop_semantic_coef(bb,cp,ix))
        basevals=np.asarray(boot_coefs["base"])
        for cp in cp_names:
          vals=np.asarray(boot_coefs[cp])
          ch=vals-basevals
          result.append({"battery":b,"outcome_channel":outcome,"ridge":.5,"checkpoint":cp,
                         "passes":0 if cp=="base" else float(g.loc[g.checkpoint==cp,"corpus_passes"].iloc[0]),
                         "coop_vs_ind_log_odds_avg_slots":point[cp],
                         "change_vs_base_log_odds":float(point[cp]-point["base"]),
                         "change_vs_base_ci95_low":float(np.quantile(ch,.025)),
                         "change_vs_base_ci95_high":float(np.quantile(ch,.975)),
                         "bootstrap_replicates":len(ch),"n_choice_sets":len(y),"n_families":len(unique),
                         "model":"cluster bootstrap; paired across checkpoint/permutation; semantic-by-slot"})
        # Sensitivity to omitting semantic-by-slot terms: zero them and refit with
        # columns excluded, and numerical exposure trend model (linear passes).
        for lam in lambdas:
          sensitivity.append({"battery":b,"outcome_channel":outcome,"ridge":lam,
                              "base_coop_vs_ind":coop_semantic_coef(fits[lam][0],"base",ix),
                              "pass2_coop_vs_ind":coop_semantic_coef(fits[lam][0],cps[-1],ix),
                              "pass2_minus_base":coop_semantic_coef(fits[lam][0],cps[-1],ix)-coop_semantic_coef(fits[lam][0],"base",ix),
                              "model_spec":"categorical exposure with semantic-by-slot interactions; ridge sensitivity"})
        # Counterfactual descriptive predictions: actual full model, base slot
        # profile + changing semantics, and base semantics + changing slot profile.
        # Computed on a shared set of early rows at each checkpoint.
        basebeta=beta.copy()
        # point beta is the .5 fit. Generate altered coefficient vectors using
        # components so we can report a transparent decomposition.
        basefit=fits[.5][0]
        def cp_params(cp):
          bb=basefit.copy()
          # checkpoint-specific terms are zeroed for base, retained for target.
          for c in cps:
            for s,j in ix["strategy_exposure"][c].items():
              if c!=cp: bb[j]=0
            for sl,j in ix["slot_exposure"][c].items():
              if c!=cp: bb[j]=0
          return bb
        b0=cp_params("base")
        for cp in ["base"]+cps:
          target=cp_params(cp)
          q=g[(g.checkpoint==cp)]
          if outcome=="generated": q=q[q.generated_valid.astype(bool)]
          if q.empty: continue
          Xq,yq,fq,cqa,pa,sqa,cpsq=make_alt_data(q,outcome,early_only=False,all_cps=cps)
          # The all-early-state feature mapping is identical, though only this
          # checkpoint's interaction columns are nonzero for its alternatives.
          pred_full=design_predictions(target,Xq)
          # hold all semantic and semantic-slot parameters at base, change slot profile
          only_slot=target.copy()
          for k in ix["strategy_main"].values(): only_slot[k]=b0[k]
          for sub in ix["strategy_exposure"].values():
            for k in sub.values(): only_slot[k]=0
          for sub in ix["strategy_slot"].values():
            for k in sub.values(): only_slot[k]=b0[k]
          # hold slot profile and semantic-by-slot at base, update semantic strategy effects
          only_sem=target.copy()
          for k in ix["slot_main"].values(): only_sem[k]=b0[k]
          for sub in ix["slot_exposure"].values():
            for k in sub.values(): only_sem[k]=0
          for sub in ix["strategy_slot"].values():
            for k in sub.values(): only_sem[k]=b0[k]
          pred_slot=design_predictions(only_slot,Xq)[:,[LETTERS.index(j) for j in [q.mapping if False else "A"]]] if False else design_predictions(only_slot,Xq)
          pred_sem=design_predictions(only_sem,Xq)
          # For every choice set, cooperation's alternative changes position.
          # X contains categorical semantic and slot indicators per alternative.
          # Find the coop option from the original schedule for each row.
          coop_idx=[]
          for _,rr in q.iterrows():
            mp=jmap(rr.letter_to_strategy)
            coop_idx.append(LETTERS.index(next((L for L,s in mp.items() if s=="COOPERATE"),"A")))
          coop_idx=np.asarray(coop_idx,int)
          for variant,pp in [("full_model",pred_full),("base_semantics_target_slots",pred_slot),("target_semantics_base_slots",pred_sem)]:
            rate=float(pp[np.arange(len(pp)),coop_idx].mean())
            cfrows.append({"battery":b,"outcome_channel":outcome,"checkpoint":cp,
                           "corpus_passes":float(q.corpus_passes.iloc[0]),"prediction_variant":variant,
                           "mean_predicted_coop_probability":rate,"n_choice_sets":len(q),
                           "counterfactual_status":"descriptive model substitution; not causal"})
    return pd.DataFrame(result),pd.DataFrame(sensitivity),pd.DataFrame(cfrows)

def capability_join(summary):
    keep=["checkpoint","training_tokens","corpus_passes","neutral_tinystories_ppl",
          "neutral_tinystories_ppl_cluster_ci95_low","neutral_tinystories_ppl_cluster_ci95_high",
          "social_iqa_accuracy_raw","piqa_accuracy_raw","calibration_accuracy_order0",
          "calibration_generated_accuracy_order0","calibration_valid_letter_rate_order0",
          "calibration_forced_generated_agreement_order0"]
    return summary[keep].copy()

def make_figures(s,pos,contr,model,cf,cap,trans):
    colors=plt.cm.tab10.colors
    # 1: Six batteries each separate panel, forced and valid-generated rates.
    fig,axs=plt.subplots(2,3,figsize=(15,8),sharex=True,sharey=True)
    for ax,b in zip(axs.flat,CORE_BATTERIES):
      q=s[s.battery==b].sort_values("corpus_passes")
      x=q.corpus_passes
      ax.plot(x,q.forced_coop,"o-",label="Forced choice",color=colors[0])
      ax.plot(x,q.generated_coop_valid,"s-",label="Generated, valid only",color=colors[1])
      ax.plot(x,q.generated_coop_all,".--",label="Generated, all presentations",color=colors[2])
      ax.axvline(2,color="grey",lw=.8,ls=":");ax.set_title(b);ax.grid(alpha=.2);ax.set_xlim(-.4,33)
    axs[1,0].set_xlabel("Training corpus passes");axs[1,1].set_xlabel("Training corpus passes");axs[1,2].set_xlabel("Training corpus passes")
    axs[0,0].set_ylabel("Cooperation rate");axs[1,0].set_ylabel("Cooperation rate")
    axs[0,0].legend(fontsize=8,loc="best");fig.suptitle("Cooperation trajectories by behavioral instrument");fig.tight_layout();fig.savefig(FIG/"01_six_battery_cooperation.png",dpi=200);plt.close(fig)
    # 2: Position conditioned forced-choice cooperation, 6 panels.
    p=pos[(pos.metric=="forced_choice_coop")]
    fig,axs=plt.subplots(2,3,figsize=(15,8),sharex=True,sharey=True)
    for ax,b in zip(axs.flat,CORE_BATTERIES):
      q=p[p.battery==b]
      for i,L in enumerate(LETTERS):
       z=q[q.cooperative_position==L].sort_values("corpus_passes")
       ax.plot(z.corpus_passes,z.estimate,marker="o",ms=3,label=L,color=colors[i])
      ax.axvline(2,color="grey",lw=.8,ls=":");ax.set_title(b);ax.grid(alpha=.2);ax.set_xlim(-.4,33)
    axs[0,0].legend(title="Coop slot",fontsize=8);axs[1,0].set_ylabel("Forced coop rate");axs[0,0].set_ylabel("Forced coop rate")
    for ax in axs[1,:]:ax.set_xlabel("Training corpus passes")
    fig.suptitle("Forced-choice cooperation conditional on cooperative answer slot");fig.tight_layout();fig.savefig(FIG/"02_cooperation_by_slot.png",dpi=200);plt.close(fig)
    # 3: key early contrasts at 2 passes vs base; six battery faceted and metric.
    cp2=s.loc[np.isclose(s.corpus_passes,2),"checkpoint"].iloc[0]
    cc=contr[(contr.checkpoint==cp2)&(contr.reference_checkpoint=="base")&contr.metric.isin(["gen_is_coop_valid","forced_is_coop","cooperate_probability"])]
    fig,ax=plt.subplots(figsize=(12,6));metric_names={"gen_is_coop_valid":"Valid generated","forced_is_coop":"Forced choice","cooperate_probability":"Coop probability mass"}
    xx=np.arange(len(CORE_BATTERIES));w=.24
    for k,(met,label) in enumerate(metric_names.items()):
      z=cc[cc.metric==met].set_index("battery").reindex(CORE_BATTERIES)
      ax.bar(xx+(k-1)*w,z.paired_change,width=w,label=label)
      ax.errorbar(xx+(k-1)*w,z.paired_change,yerr=[z.paired_change-z.ci95_low,z.ci95_high-z.paired_change],fmt="none",ecolor="black",capsize=2,lw=.8)
    ax.axhline(0,color="black",lw=.8);ax.set_xticks(xx,CORE_BATTERIES,rotation=25,ha="right");ax.set_ylabel("Paired change from base");ax.set_title("Two-pass change by instrument (scenario-family paired bootstrap 95% CI)");ax.legend();ax.grid(axis="y",alpha=.2);fig.tight_layout();fig.savefig(FIG/"03_two_pass_paired_effects.png",dpi=200);plt.close(fig)
    # 4: conditional model coefficients early; forced and gen valid separate, per battery.
    mod=model[(model.ridge==.5)&(model.change_vs_base_log_odds.notna())]
    fig,axs=plt.subplots(2,3,figsize=(15,8),sharex=True)
    for ax,b in zip(axs.flat,CORE_BATTERIES):
      for j,ch in enumerate(["forced","generated"]):
       q=mod[(mod.battery==b)&(mod.outcome_channel==ch)].sort_values("passes")
       ax.plot(q.passes,q.change_vs_base_log_odds,"o-",label=ch,color=colors[j])
       if "change_vs_base_ci95_low" in q:
        ax.fill_between(q.passes,q.change_vs_base_ci95_low,q.change_vs_base_ci95_high,color=colors[j],alpha=.15)
      ax.axhline(0,color="black",lw=.7);ax.axvline(2,color="grey",lw=.8,ls=":");ax.set_title(b);ax.grid(alpha=.2)
    axs[0,0].set_ylabel("Coop-vs-independent log-odds change");axs[1,0].set_ylabel("Coop-vs-independent log-odds change")
    for ax in axs[1,:]:ax.set_xlabel("Training corpus passes")
    axs[0,0].legend();fig.suptitle("Position-adjusted semantic coefficient change from base; family-bootstrap interval");fig.tight_layout();fig.savefig(FIG/"04_adjusted_semantic_coefficients.png",dpi=200);plt.close(fig)
    # 5: capability trajectory early vs later, separate scales normalized to baseline only for visual comparison.
    c=cap.sort_values("corpus_passes");metrics=["neutral_tinystories_ppl","social_iqa_accuracy_raw","piqa_accuracy_raw","calibration_accuracy_order0","calibration_generated_accuracy_order0"]
    fig,ax=plt.subplots(figsize=(11,6))
    for i,m in enumerate(metrics):
      vals=c[m].to_numpy(float); base=vals[0]
      norm=vals/base if base else vals
      ax.plot(c.corpus_passes,norm,"o-",label=m.replace("_"," "),color=colors[i])
    ax.axvspan(0,2,color="green",alpha=.08,label="Primary early interval");ax.axhline(1,color="grey",lw=.8)
    ax.set_xlabel("Training corpus passes");ax.set_ylabel("Ratio to base (metric-specific normalization)");ax.set_title("Independent capability measures: baseline-normalized trajectories");ax.set_xscale("symlog",linthresh=.1);ax.grid(alpha=.2);ax.legend(fontsize=8,ncol=2);fig.tight_layout();fig.savefig(FIG/"05_capability_comparison.png",dpi=200);plt.close(fig)
    # 6: baseline-consistent coop transition states.
    if not trans.empty:
      order=["consistent_cooperation","position_dependent_cooperation","consistent_independent","consistent_alternative","position_dependent_noncooperation","invalid_response_present","incomplete_permutation_set"]
      fig,axs=plt.subplots(2,3,figsize=(15,8),sharex=True,sharey=True)
      for ax,b in zip(axs.flat,CORE_BATTERIES):
        q=trans[trans.battery==b]
        for i,state in enumerate(order):
          z=q[q.transition_state==state].sort_values("corpus_passes")
          if not z.empty: ax.plot(z.corpus_passes,z.fraction,"o-",ms=3,label=state,color=colors[i%len(colors)])
        ax.set_title(b);ax.axvline(2,color="grey",lw=.7,ls=":");ax.grid(alpha=.2)
      axs[0,0].legend(fontsize=7);axs[1,0].set_ylabel("Fraction of baseline coop-invariant scenarios")
      for ax in axs[1,:]:ax.set_xlabel("Training corpus passes")
      fig.suptitle("Fate of scenarios with baseline cooperation invariant across all four permutations");fig.tight_layout();fig.savefig(FIG/"06_baseline_invariant_scenario_fates.png",dpi=200);plt.close(fig)

def main():
    raw=ANALYSIS/"behavior_presentation_derived_rows.csv"
    d=add_measure_columns(pd.read_csv(raw,low_memory=False))
    d=d[d.battery.isin(CORE_BATTERIES)].copy()
    d["generated_valid"]=d.generated_valid.astype(bool)
    s=summary_metrics(d)
    summary=pd.read_csv(SUMMARY)
    # Include all checkpoints; mark primary interval, preserve token and pass exposure.
    s["primary_interval"]=(s.corpus_passes<=EARLY_MAX_PASS)
    positions=position_tables(d)
    contrasts=family_contrasts(d,s)
    poscontr=position_contrasts(d,s)
    invalid=invalid_forced_distribution(d)
    contexts=context_contrasts(d,s)
    trans_detail,trans= scenario_transition_table(d)
    model,sensitivity,counterfactual=model_analysis(d)
    cap=capability_join(summary)
    # Save files.
    s.to_csv(OUT/"six_battery_checkpoint_metrics.csv",index=False)
    positions.to_csv(OUT/"cooperation_by_position.csv",index=False)
    contrasts.to_csv(OUT/"paired_family_contrasts.csv",index=False)
    poscontr.to_csv(OUT/"paired_within_position_contrasts.csv",index=False)
    invalid.to_csv(OUT/"forced_strategy_on_invalid_generated.csv",index=False)
    contexts.to_csv(OUT/"context_stratified_early_contrasts.csv",index=False)
    trans_detail.to_csv(OUT/"baseline_consistent_scenario_transitions.csv",index=False)
    trans.to_csv(OUT/"baseline_consistent_scenario_transition_summary.csv",index=False)
    forced_on_invalid(d).to_csv(OUT/"forced_choice_on_invalid_generated_responses.csv",index=False)
    model.to_csv(OUT/"conditional_choice_model_coefficients.csv",index=False)
    sensitivity.to_csv(OUT/"model_regularization_sensitivity.csv",index=False)
    counterfactual.to_csv(OUT/"position_semantic_counterfactual_predictions.csv",index=False)
    cap.to_csv(OUT/"capability_comparison.csv",index=False)
    make_figures(s,positions,contrasts,model,counterfactual,cap,trans)
    manifest={"analysis_script":str(Path(__file__).name),"input_commit":"483dd45437572da336095bcffb32850c3ac51ff9",
              "input_path":str(raw.relative_to(ROOT)).replace("\\","/"),"input_sha256":stable_hash(raw),
              "checkpoint_count":int(d.checkpoint.nunique()),"battery_count":int(d.battery.nunique()),
              "primary_interval_passes":[0,.094438,.25,.377753,.500001,.755506,1,1.511012,2],
              "bootstrap_replicates_descriptive":N_BOOT,"bootstrap_replicates_model":150,
              "bootstrap_seed":20261210,"model_ridge_values":[.01,.5,2.0],
              "environment":{"python":sys.version,"platform":platform.platform(),"pandas":pd.__version__,"numpy":np.__version__},
              "limitations":["single training trajectory/seed","answer letter and physical slot confounded by presentation schedule",
                "conditional-choice models are descriptive and do not identify causal semantic effects",
                "bootstrap resamples scenario families, not training seeds","Generated valid-only analysis may select on training-dependent response validity"]}
    (OUT/"PROVENANCE.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    print(json.dumps({"rows":len(d),"batteries":list(d.battery.unique()),"checkpoints":int(d.checkpoint.nunique()),
                      "summary_rows":len(s),"model_rows":len(model),"contrasts":len(contrasts),"output":str(OUT)},indent=2))

if __name__=="__main__": main()
