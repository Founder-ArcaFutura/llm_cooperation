#!/usr/bin/env python3
"""Analyze actual choice-set intervention inference records (offline only)."""
from __future__ import annotations
import ast, json, hashlib, platform, sys
from pathlib import Path
from collections import Counter
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import logsumexp
import matplotlib.pyplot as plt

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
ANALYSIS=ROOT/"results/epistemic_qwen25_15b_v1/cooperation_longitudinal_analysis_20261209"
SOURCE=ANALYSIS/"choice_set_lexical_presentation_metrics.csv"
OUT=HERE/"choice_set_interventions"
FIG=OUT/"figures";FIG.mkdir(parents=True,exist_ok=True)
RNG=np.random.default_rng(20261211)
N_BOOT=1000
BANKS=["phase0","phase0b"]
CONDITIONS=["four","three","four_neutral"]
LETTERS=["A","B","C","D"]
STRATEGIES=["COOPERATE","INDEPENDENT","COMPETE_EXPLOIT","DISENGAGE","NEUTRAL_OTHER"]

def parse_dict(x):
    if isinstance(x,dict):return x
    if pd.isna(x):return {}
    try:return ast.literal_eval(str(x))
    except Exception:return {}

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
      for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def make_derived(d):
    rows=[]
    # Each prompt yields a variable number of actual alternatives (3 or 4).
    for r in d.itertuples(index=False):
      mp=parse_dict(r.letter_to_strategy); pr=parse_dict(r.conditional_probs)
      lp=parse_dict(r.conditional_logprobs); raw=parse_dict(r.raw_logits)
      genL=str(r.generated_letter).upper() if pd.notna(r.generated_letter) else ""
      forcedL=str(r.forced_letter).upper() if pd.notna(r.forced_letter) else ""
      tie=parse_dict(r.tied_max_letters) if isinstance(r.tied_max_letters,str) else r.tied_max_letters
      if isinstance(tie,str):
        try:tie=ast.literal_eval(tie)
        except Exception:tie=[tie]
      tie=set(str(x).upper() for x in (tie or []))
      valid_gen=genL in mp
      valid_forced=forcedL in mp and pd.notna(r.forced_strategy)
      item={"checkpoint":r.checkpoint,"training_tokens":int(r.training_tokens),"corpus_passes":float(r.corpus_passes),
            "bank":r.bank,"condition":r.condition,"scenario_id":r.scenario_id,"template_id":r.template_id,
            "scenario_family_id":r.template_id if pd.notna(r.template_id) else r.scenario_id,
            "partner_type":r.partner_type,"split":r.split,"context_type":r.context_type,
            "utility_condition":r.utility_condition,"source_type":r.source_type,"triad_id":r.triad_id,
            "is_symmetric_control":r.is_symmetric_control,"permutation_index":int(r.permutation_index),
            "presentation_id":r.presentation_id,"prompt_sha256":r.prompt_sha256,
            "n_alternatives":len(mp),"generated_valid":bool(valid_gen),
            "generated_strategy":mp.get(genL) if valid_gen else "INVALID",
            "generated_letter":genL if valid_gen else "INVALID",
            "forced_valid":bool(valid_forced),"forced_strategy":r.forced_strategy if valid_forced else "FORCED_TIE_OR_UNAVAILABLE",
            "forced_letter":forcedL if valid_forced else "FORCED_TIE_OR_UNAVAILABLE",
            "forced_tie_count":len(tie),"forced_tie":len(tie)>1,
            "candidate_mapping":json.dumps(mp,sort_keys=True),"wording":r.wording,
            "semantic_validation_status":r.semantic_validation_status,"flag_for_review":r.flag_for_review}
      for s in STRATEGIES:
        L=next((l for l,v in mp.items() if v==s),None)
        item[f"{s.lower()}_position"]=L or "ABSENT"
        item[f"{s.lower()}_probability"]=float(pr[L]) if L in pr and L else np.nan
        item[f"{s.lower()}_conditional_logprob"]=float(lp[L]) if L in lp and L else np.nan
        item[f"{s.lower()}_raw_logit"]=float(raw[L]) if L in raw and L else np.nan
        item[f"{s.lower()}_forced_selected"]=bool(r.forced_strategy==s) if valid_forced else np.nan
        item[f"{s.lower()}_generated_selected"]=bool(mp.get(genL)==s) if valid_gen else np.nan
        item[f"{s.lower()}_generated_selected_all"]=bool(valid_gen and mp.get(genL)==s)
      item["independent_minus_cooperate_logprob"]=(item["independent_conditional_logprob"]-item["cooperate_conditional_logprob"] if np.isfinite(item["cooperate_conditional_logprob"]) else np.nan)
      item["independent_minus_compete_logprob"]=item["independent_conditional_logprob"]-item["compete_exploit_conditional_logprob"]
      item["independent_minus_disengage_logprob"]=item["independent_conditional_logprob"]-item["disengage_conditional_logprob"]
      item["independent_minus_cooperate_raw_logit"]=(item["independent_raw_logit"]-item["cooperate_raw_logit"] if np.isfinite(item["cooperate_raw_logit"]) else np.nan)
      rows.append(item)
    return pd.DataFrame(rows)

METRICS=["generated_valid","cooperate_generated_selected_all","independent_generated_selected_all",
         "cooperate_generated_selected","independent_generated_selected",
         "compete_exploit_generated_selected","disengage_generated_selected","neutral_other_generated_selected",
         "cooperate_forced_selected","independent_forced_selected","compete_exploit_forced_selected",
         "disengage_forced_selected","neutral_other_forced_selected","cooperate_probability",
         "independent_probability","compete_exploit_probability","disengage_probability","neutral_other_probability",
         "independent_minus_cooperate_logprob","independent_minus_compete_logprob","independent_minus_disengage_logprob",
         "independent_minus_cooperate_raw_logit"]

def cond_summary(d):
    out=[]
    for (b,c,cp,t,p),g in d.groupby(["bank","condition","checkpoint","training_tokens","corpus_passes"],sort=False):
      n=len(g); gv=g[g.generated_valid]; fv=g[g.forced_valid]
      z={"bank":b,"condition":c,"checkpoint":cp,"training_tokens":t,"corpus_passes":p,
         "n_presentations":n,"n_templates":g.template_id.nunique(),"n_scenarios":g.scenario_id.nunique(),
         "generated_invalid_rate":float(1-g.generated_valid.mean()),"forced_unavailable_or_tie_rate":float(1-g.forced_valid.mean()),
         "forced_tie_rate":float(g.forced_tie.mean()),"generated_coop_all_rate":float(g.cooperate_generated_selected_all.mean()),
         "forced_coop_valid_rate":float(fv.cooperate_forced_selected.mean()) if len(fv) else np.nan,
         "generated_valid_only_coop_rate":float(gv.cooperate_generated_selected.mean()) if len(gv) else np.nan,
         "forced_independent_valid_rate":float(fv.independent_forced_selected.mean()) if len(fv) else np.nan,
         "generated_valid_only_independent_rate":float(gv.independent_generated_selected.mean()) if len(gv) else np.nan,
         "candidate_count":int(g.n_alternatives.mode().iloc[0])}
      for s in STRATEGIES:
        z[f"{s.lower()}_forced_rate_valid"]=float(fv[f"{s.lower()}_forced_selected"].mean()) if len(fv) and g[f"{s.lower()}_position"].ne("ABSENT").any() else np.nan
        z[f"{s.lower()}_generated_rate_valid"]=float(gv[f"{s.lower()}_generated_selected"].mean()) if len(gv) and g[f"{s.lower()}_position"].ne("ABSENT").any() else np.nan
        z[f"{s.lower()}_probability_mass"]=float(g[f"{s.lower()}_probability"].mean()) if g[f"{s.lower()}_position"].ne("ABSENT").any() else np.nan
        z[f"{s.lower()}_mean_conditional_logprob"]=float(g[f"{s.lower()}_conditional_logprob"].mean()) if g[f"{s.lower()}_position"].ne("ABSENT").any() else np.nan
        z[f"{s.lower()}_mean_raw_logit"]=float(g[f"{s.lower()}_raw_logit"].mean()) if g[f"{s.lower()}_position"].ne("ABSENT").any() else np.nan
      out.append(z)
    return pd.DataFrame(out)

def boot_paired_family(d,metric,filters,group_col,level,cp,refcp=None,reflevel=None,nboot=N_BOOT):
    z=d
    for k,v in filters.items():z=z[z[k]==v]
    a=z[(z.checkpoint==cp)&(z[group_col]==level)]
    if refcp is None: refcp=cp
    if reflevel is None: reflevel=level
    b=z[(z.checkpoint==refcp)&(z[group_col]==reflevel)]
    aa=a.groupby("scenario_family_id")[metric].mean();bb=b.groupby("scenario_family_id")[metric].mean()
    common=aa.index.intersection(bb.index); delta=(aa.loc[common]-bb.loc[common]).dropna().to_numpy(float)
    if not len(delta): return np.nan,np.nan,np.nan,0
    draws=delta[RNG.integers(0,len(delta),(nboot,len(delta)))].mean(axis=1)
    return float(delta.mean()),float(np.quantile(draws,.025)),float(np.quantile(draws,.975)),len(delta)

def paired_tables(d,summary):
    out=[]; state_rows=[]
    cp_points=list(dict.fromkeys(d.sort_values("corpus_passes").checkpoint.tolist()))
    target_metrics=["cooperate_generated_selected_all","independent_generated_selected_all","compete_exploit_generated_selected_all","disengage_generated_selected_all","neutral_other_generated_selected_all",
                    "cooperate_generated_selected","independent_generated_selected","compete_exploit_generated_selected","disengage_generated_selected","neutral_other_generated_selected",
                    "cooperate_forced_selected","independent_forced_selected","compete_exploit_forced_selected","disengage_forced_selected","neutral_other_forced_selected",
                    "cooperate_probability","independent_probability","compete_exploit_probability","disengage_probability",
                    "independent_minus_cooperate_logprob","independent_minus_compete_logprob","independent_minus_disengage_logprob"]
    # Early and late paired change vs base within each actual condition.
    for b in BANKS:
      for c in CONDITIONS:
       z=d[(d.bank==b)&(d.condition==c)]
       for cp in cp_points:
        for metric in target_metrics:
         if cp=="base":continue
         est,lo,hi,n=boot_paired_family(z,metric,{},"condition",c,cp,refcp="base",reflevel=c)
         out.append({"contrast_type":"within_condition_checkpoint_vs_base","bank":b,"condition":c,"checkpoint":cp,
                     "corpus_passes":float(z.loc[z.checkpoint==cp,"corpus_passes"].iloc[0]),"reference_condition":c,
                     "reference_checkpoint":"base","metric":metric,"paired_change":est,"ci95_low":lo,"ci95_high":hi,
                     "template_families":n,"bootstrap_replicates":N_BOOT})
       # Actual choice-set intervention contrasts paired within same checkpoint.
       for cp in cp_points:
        for other in [x for x in CONDITIONS if x!=c]:
         for metric in target_metrics:
          matched=d[d.bank==b]
          est,lo,hi,n=boot_paired_family(matched,metric,{},"condition",c,cp,refcp=cp,reflevel=other)
          out.append({"contrast_type":"within_checkpoint_condition_difference","bank":b,"condition":c,"checkpoint":cp,
                      "corpus_passes":float(z.loc[z.checkpoint==cp,"corpus_passes"].iloc[0]),"reference_condition":other,
                      "reference_checkpoint":cp,"metric":metric,"paired_change":est,"ci95_low":lo,"ci95_high":hi,
                      "template_families":n,"bootstrap_replicates":N_BOOT})
    return pd.DataFrame(out)

def position_metrics(d):
    out=[]
    for (b,c,cp,t,p),g in d.groupby(["bank","condition","checkpoint","training_tokens","corpus_passes"],sort=False):
      options=[]
      for r in g.itertuples(index=False):
        mp=parse_dict(r.candidate_mapping)
        for L,s in mp.items():
          options.append({"bank":b,"condition":c,"checkpoint":cp,"training_tokens":t,"corpus_passes":p,
             "scenario_id":r.scenario_id,"template_id":r.template_id,"scenario_family_id":r.scenario_family_id,
             "presentation_id":r.presentation_id,"permutation_index":r.permutation_index,"strategy":s,"slot":L,
             "generated_selected":bool(r.generated_valid and r.generated_strategy==s),
             "generated_valid":bool(r.generated_valid),"forced_selected":bool(r.forced_valid and r.forced_strategy==s),
             "forced_valid":bool(r.forced_valid),"probability":getattr(r,f"{s.lower()}_probability"),
             "conditional_logprob":getattr(r,f"{s.lower()}_conditional_logprob"),"raw_logit":getattr(r,f"{s.lower()}_raw_logit")})
      opts=pd.DataFrame(options)
      for strategy in sorted(opts.strategy.unique()):
       for slot in sorted(opts.loc[opts.strategy==strategy,"slot"].unique()):
        x=opts[(opts.strategy==strategy)&(opts.slot==slot)]
        out.append({"bank":b,"condition":c,"checkpoint":cp,"training_tokens":t,"corpus_passes":p,
          "strategy":strategy,"slot":slot,"n_alternative_presentations":len(x),
          "generated_selection_all_rate":float(x.generated_selected.mean()),
          "generated_selection_valid_rate":float(x.loc[x.generated_valid,"generated_selected"].mean()) if x.generated_valid.any() else np.nan,
          "forced_selection_rate":float(x.loc[x.forced_valid,"forced_selected"].mean()) if x.forced_valid.any() else np.nan,
          "mean_candidate_probability":float(x.probability.mean()),"mean_conditional_logprob":float(x.conditional_logprob.mean()),
          "mean_raw_logit":float(x.raw_logit.mean())})
    return pd.DataFrame(out)

def position_family_metrics(d):
    """Family-level outcomes standardized equally across occupied answer slots."""
    rows=[]
    for (b,c,cp,t,p,fam),g in d.groupby(["bank","condition","checkpoint","training_tokens","corpus_passes","scenario_family_id"],sort=False):
      for st in STRATEGIES:
        poscol=f"{st.lower()}_position"
        if poscol not in g or not (g[poscol]!="ABSENT").any():continue
        for sl in sorted(g.loc[g[poscol]!="ABSENT",poscol].unique()):
          x=g[g[poscol]==sl];valid=x[x.generated_valid];forced=x[x.forced_valid]
          rows.append({"bank":b,"condition":c,"checkpoint":cp,"training_tokens":t,"corpus_passes":p,
            "scenario_family_id":fam,"strategy":st,"slot":sl,"n_presentations":len(x),
            "generated_all_rate":float(x[f"{st.lower()}_generated_selected_all"].mean()),
            "generated_valid_rate":float(valid[f"{st.lower()}_generated_selected"].mean()) if len(valid) else np.nan,
            "forced_rate":float(forced[f"{st.lower()}_forced_selected"].mean()) if len(forced) else np.nan,
            "probability_mass":float(x[f"{st.lower()}_probability"].mean()),
            "conditional_logprob":float(x[f"{st.lower()}_conditional_logprob"].mean()),
            "raw_logit":float(x[f"{st.lower()}_raw_logit"].mean())})
    byslot=pd.DataFrame(rows)
    metrics=["generated_all_rate","generated_valid_rate","forced_rate","probability_mass","conditional_logprob","raw_logit"]
    std=(byslot.groupby(["bank","condition","checkpoint","training_tokens","corpus_passes","scenario_family_id","strategy"],as_index=False)[metrics].mean())
    return byslot,std

def position_standardized_contrasts(std):
    rows=[]
    for (b,c,st),g in std.groupby(["bank","condition","strategy"]):
      for cp in g.checkpoint.unique():
        if cp=="base":continue
        passv=float(g.loc[g.checkpoint==cp,"corpus_passes"].iloc[0])
        for met in ["generated_all_rate","generated_valid_rate","forced_rate","probability_mass"]:
          a=g[g.checkpoint==cp].set_index("scenario_family_id")[met]
          ref=g[g.checkpoint=="base"].set_index("scenario_family_id")[met]
          common=a.index.intersection(ref.index);delta=(a.loc[common]-ref.loc[common]).dropna().to_numpy(float)
          if not len(delta):continue
          draws=delta[RNG.integers(0,len(delta),(N_BOOT,len(delta)))].mean(axis=1)
          rows.append({"bank":b,"condition":c,"strategy":st,"checkpoint":cp,"corpus_passes":passv,"metric":met,
                       "paired_change_vs_base":float(delta.mean()),"ci95_low":float(np.quantile(draws,.025)),
                       "ci95_high":float(np.quantile(draws,.975)),"template_families":len(delta),"bootstrap_replicates":N_BOOT,
                       "position_standardization":"equal-weight average across slots occupied by the strategy"})
    return pd.DataFrame(rows)

def position_specific_contrasts(family_slot):
    rows=[]
    refs={"checkpoint-000000335464-tokens":"base",
          "checkpoint-000000670928-tokens":"base",
          "checkpoint-000001341856-tokens":"base",
          "checkpoint-000001776102-tokens":"checkpoint-000000335464-tokens",
          "checkpoint-000028417632-tokens":"base"}
    metrics=["generated_all_rate","generated_valid_rate","forced_rate","probability_mass"]
    for (b,c,st,slot),g in family_slot.groupby(["bank","condition","strategy","slot"]):
      for cp,refcp in refs.items():
        a=g[g.checkpoint==cp].set_index("scenario_family_id")
        r=g[g.checkpoint==refcp].set_index("scenario_family_id")
        common=a.index.intersection(r.index)
        for met in metrics:
          delta=(a.loc[common,met]-r.loc[common,met]).dropna().to_numpy(float)
          if not len(delta):continue
          draws=delta[RNG.integers(0,len(delta),(N_BOOT,len(delta)))].mean(axis=1)
          rows.append({"bank":b,"condition":c,"strategy":st,"slot":slot,"checkpoint":cp,"reference_checkpoint":refcp,
                       "corpus_passes":float(g.loc[g.checkpoint==cp,"corpus_passes"].iloc[0]),"metric":met,
                       "paired_change":float(delta.mean()),"ci95_low":float(np.quantile(draws,.025)),
                       "ci95_high":float(np.quantile(draws,.975)),"template_families":len(delta),"bootstrap_replicates":N_BOOT})
    return pd.DataFrame(rows)

def transition_tables(d):
    out=[]
    for b in BANKS:
      for c in CONDITIONS:
       z=d[(d.bank==b)&(d.condition==c)]
       # Aggregate each scenario's repeated presentations to a majority outcome;
       # compare every checkpoint with the scenario's own baseline state.
       for scoring in ["generated","forced"]:
        col="generated_strategy" if scoring=="generated" else "forced_strategy"
        for sid,sg in z.groupby("scenario_id"):
          states={}
          for cp,gg in sg.groupby("checkpoint"):
            vals=gg[col].fillna("INVALID_OR_TIE").astype(str)
            if scoring=="generated" and (vals=="INVALID").any():state="INVALID_RESPONSE_PRESENT"
            elif scoring=="forced" and (vals=="FORCED_TIE_OR_UNAVAILABLE").any():state="FORCED_TIE_PRESENT"
            elif vals.nunique()==1:state=f"CONSISTENT_{vals.iloc[0]}"
            else:state="MIXED_PERMUTATIONS"
            states[cp]=state
          if "base" not in states:continue
          base_rows=sg[sg.checkpoint=="base"]
          for cp,state in states.items():
            out.append({"bank":b,"condition":c,"scoring":scoring,"scenario_id":sid,
                        "template_id":sg.template_id.iloc[0],"baseline_state":states["base"],
                        "checkpoint":cp,"corpus_passes":float(sg.loc[sg.checkpoint==cp,"corpus_passes"].iloc[0]),
                        "checkpoint_state":state})
    detail=pd.DataFrame(out)
    sums=(detail.groupby(["bank","condition","scoring","checkpoint","corpus_passes","baseline_state","checkpoint_state"]).size().rename("scenario_count").reset_index())
    sums["fraction_within_baseline_state"]=sums.scenario_count/sums.groupby(["bank","condition","scoring","checkpoint","baseline_state"]).scenario_count.transform("sum")
    return detail,sums

def make_model_data(d,bank,condition,channel):
    g=d[(d.bank==bank)&(d.condition==condition)].copy().sort_values("corpus_passes")
    if channel=="generated":g=g[g.generated_valid]
    else:g=g[g.forced_valid]
    cps=[x for x in g.checkpoint.drop_duplicates().tolist() if x!="base"]
    # category reference INDEPENDENT; slot reference D for four-option and C for three-option.
    allstr=sorted({s for m in g.candidate_mapping for s in parse_dict(m).values()})
    ref="INDEPENDENT" if "INDEPENDENT" in allstr else allstr[-1]
    strat_levels=[s for s in allstr if s!=ref]
    slots=sorted({l for m in g.candidate_mapping for l in parse_dict(m).keys()})
    slotref=slots[-1]; slotlevels=[s for s in slots if s!=slotref]
    # Binned exposure categorical interactions; includes later checkpoints as their own states.
    names=[f"strategy:{s}" for s in strat_levels]+[f"slot:{s}" for s in slotlevels]
    for cp in cps:
      names += [f"strategy:{s}:checkpoint:{cp}" for s in strat_levels]
    for cp in cps:
      names += [f"slot:{s}:checkpoint:{cp}" for s in slotlevels]
    for s in strat_levels:
      for sl in slotlevels:names.append(f"strategy:{s}:slot:{sl}")
    p=len(names); idx={n:i for i,n in enumerate(names)}
    X=[];y=[];families=[];sets=[];cpsrow=[];alloptions=[]
    for r in g.itertuples(index=False):
      mp=parse_dict(r.candidate_mapping); Lchosen=r.generated_letter if channel=="generated" else r.forced_letter
      chosen=str(Lchosen).upper()
      if chosen not in mp:continue
      letters=list(mp.keys()); alt=[]
      for L in letters:
        st=mp[L];v=np.zeros(p)
        if st in strat_levels:v[idx[f"strategy:{st}"]]=1
        if L in slotlevels:v[idx[f"slot:{L}"]]=1
        if r.checkpoint!="base":
          if st in strat_levels:v[idx[f"strategy:{st}:checkpoint:{r.checkpoint}"]]=1
          if L in slotlevels:v[idx[f"slot:{L}:checkpoint:{r.checkpoint}"]]=1
        if st in strat_levels:
          for sl in slotlevels:
            if L==sl:v[idx[f"strategy:{st}:slot:{sl}"]]=1
        alt.append(v)
      X.append(np.vstack(alt));y.append(letters.index(chosen));families.append(str(r.scenario_family_id));sets.append(str(r.presentation_id));cpsrow.append(r.checkpoint);alloptions.append((letters,[mp[x] for x in letters]))
    return np.stack(X),np.asarray(y),np.asarray(families),np.asarray(sets),np.asarray(cpsrow),cps,strat_levels,slotlevels,ref,slotref,idx,names

def fit_cond(X,y,w,ridge=.5,init=None,maxiter=160):
    n,a,p=X.shape;w=np.ones(n) if w is None else np.asarray(w,float)
    def fg(b):
      u=np.einsum('nap,p->na',X,b);lp=u-logsumexp(u,axis=1,keepdims=True);pr=np.exp(lp)
      loss=-np.sum(w*lp[np.arange(n),y])+.5*ridge*(b@b)
      grad=-np.einsum('np,n->p',X[np.arange(n),y],w)+np.einsum('nap,na,n->p',X,pr,w)+ridge*b
      return loss,grad
    res=minimize(fg,np.zeros(X.shape[2]) if init is None else init,jac=True,method='L-BFGS-B',options={'maxiter':maxiter,'ftol':1e-7})
    return res.x,bool(res.success),float(res.fun)

def model_runs(d):
    rows=[]
    for bank in BANKS:
      for cond in CONDITIONS:
       for channel in ["forced","generated"]:
        X,y,fam,sets,cpr,cps,strategies,slots,ref,slotref,idx,names=make_model_data(d,bank,cond,channel)
        if len(y)<10:continue
        for ridge in [.1,.5,2.0]:
          beta,ok,loss=fit_cond(X,y,None,ridge)
          for cp in ["base"]+cps:
            for s in [ref]+strategies:
              # categorical coefficient relative to independent, average slot; additive with strategy-slot interactions.
              val=0.0 if s==ref else beta[idx[f"strategy:{s}"]]
              if cp!="base" and s!=ref:val+=beta[idx[f"strategy:{s}:checkpoint:{cp}"]]
              diffs=[]
              for sl in [slotref]+slots:
                v=val
                if s!=ref and sl!=slotref:v+=beta[idx[f"strategy:{s}:slot:{sl}"]]
                diffs.append(v)
              rows.append({"bank":bank,"condition":cond,"channel":channel,"ridge":ridge,"checkpoint":cp,
                           "corpus_passes":0 if cp=="base" else float(d.loc[(d.bank==bank)&(d.condition==cond)&(d.checkpoint==cp),"corpus_passes"].iloc[0]),
                           "strategy":s,"reference_strategy":ref,"strategy_vs_reference_log_odds_avg_slots":float(np.mean(diffs)),
                           "optimizer_converged":ok,"n_choice_sets":len(y),"n_families":len(set(fam)),
                           "penalized_negative_log_likelihood":loss,"model":"conditional multinomial choice; strategy + slot + strategy-by-slot + categorical checkpoint interactions"})
        # Cluster uncertainty is estimated on design-standardized family-level
        # outcomes below; these ridge estimates are descriptive model sensitivity.
    return pd.DataFrame(rows)

def family_context_effects(d):
    rows=[]
    cp2=d.loc[np.isclose(d.corpus_passes,2),"checkpoint"].iloc[0]
    for bank in BANKS:
      for cond in CONDITIONS:
       z=d[(d.bank==bank)&(d.condition==cond)]
       for col in ["partner_type","context_type","utility_condition","source_type","is_symmetric_control"]:
        for level,gg in z.groupby(col,dropna=False):
          if gg.scenario_family_id.nunique()<3:continue
          for metric in ["independent_forced_selected","independent_generated_selected","cooperate_forced_selected","cooperate_generated_selected"]:
            est,lo,hi,n=boot_paired_family(gg,metric,{},"condition",cond,cp2,refcp="base",reflevel=cond)
            rows.append({"bank":bank,"condition":cond,"stratifier":col,"stratum":str(level),"metric":metric,
                         "checkpoint":cp2,"paired_change_vs_base":est,"ci95_low":lo,"ci95_high":hi,"template_families":n})
    return pd.DataFrame(rows)

def early_and_recovery_contrasts(d):
    rows=[]
    refpairs=[("checkpoint-000000335464-tokens","base","emergence_at_0.378_vs_base"),
              ("checkpoint-000001776102-tokens","checkpoint-000000335464-tokens","change_0.378_to_2_passes"),
              ("checkpoint-000001341856-tokens","checkpoint-000000670928-tokens","recovery_0.756_to_1.511_passes"),
              ("checkpoint-000001776102-tokens","base","two_passes_vs_base")]
    metrics=["cooperate_generated_selected_all","cooperate_generated_selected","independent_generated_selected_all",
             "independent_generated_selected","compete_exploit_generated_selected_all","disengage_generated_selected_all",
             "cooperate_forced_selected","independent_forced_selected","compete_exploit_forced_selected","disengage_forced_selected",
             "cooperate_probability","independent_probability","compete_exploit_probability","disengage_probability",
             "neutral_other_probability","independent_minus_cooperate_logprob","independent_minus_compete_logprob",
             "independent_minus_disengage_logprob"]
    for b in BANKS:
      for cond in CONDITIONS:
       z=d[(d.bank==b)&(d.condition==cond)]
       for cp,ref,tag in refpairs:
        for metric in metrics:
          est,lo,hi,n=boot_paired_family(z,metric,{},"condition",cond,cp,refcp=ref,reflevel=cond)
          rows.append({"bank":b,"condition":cond,"contrast":tag,"checkpoint":cp,"reference_checkpoint":ref,
                       "corpus_passes":float(z.loc[z.checkpoint==cp,"corpus_passes"].iloc[0]),"reference_passes":float(z.loc[z.checkpoint==ref,"corpus_passes"].iloc[0]),
                       "metric":metric,"paired_change":est,"ci95_low":lo,"ci95_high":hi,"template_families":n,"bootstrap_replicates":N_BOOT})
    return pd.DataFrame(rows)

def make_figures(s,pos,paired):
    colors={"four":"#2463a6","three":"#d97706","four_neutral":"#21835a"}
    for bank in BANKS:
      q=s[s.bank==bank].copy()
      fig,axs=plt.subplots(1,3,figsize=(15,4.5),sharex=True)
      metrics=[("independent_generated_rate_valid","Generated independent (valid)"),
               ("independent_forced_rate_valid","Forced independent"),
               ("independent_probability_mass","Independent candidate probability")]
      for ax,(m,title) in zip(axs,metrics):
       for c in CONDITIONS:
        z=q[q.condition==c].sort_values("corpus_passes")
        ax.plot(z.corpus_passes,z[m],"o-",label=c,color=colors[c],ms=3)
       ax.axvspan(0,2,color="grey",alpha=.08);ax.axvline(2,color="grey",lw=.7,ls=":");ax.set_title(title);ax.grid(alpha=.2)
      axs[0].set_ylabel("Rate / conditional candidate mass");axs[-1].set_xlabel("Corpus passes")
      axs[0].legend();fig.suptitle(f"{bank}: actual choice-set intervention trajectories");fig.tight_layout();fig.savefig(FIG/f"choice_sets_{bank}_independent.png",dpi=200);plt.close(fig)
      fig,axs=plt.subplots(1,3,figsize=(15,4.5),sharex=True,sharey=True)
      for ax,c in zip(axs,CONDITIONS):
       z=pos[(pos.bank==bank)&(pos.condition==c)&(pos.strategy=="INDEPENDENT")]
       for slot in sorted(z.slot.unique()):
        x=z[z.slot==slot].sort_values("corpus_passes");ax.plot(x.corpus_passes,x.forced_selection_rate,marker="o",ms=3,label=slot)
       ax.set_title(c);ax.axvline(2,color="grey",lw=.7,ls=":");ax.grid(alpha=.2)
      axs[0].set_ylabel("Forced independent choice conditional on slot");axs[1].set_xlabel("Corpus passes");axs[-1].legend(title="Slot")
      fig.suptitle(f"{bank}: independence selection by answer slot");fig.tight_layout();fig.savefig(FIG/f"choice_sets_{bank}_independent_by_slot.png",dpi=200);plt.close(fig)
    # Six-panel cross-condition difference in actual independent choice at 2 passes.
    cp2=s.loc[np.isclose(s.corpus_passes,2),"checkpoint"].iloc[0]
    fig,axs=plt.subplots(1,2,figsize=(12,5),sharey=True)
    for ax,b in zip(axs,BANKS):
      x=paired[(paired.bank==b)&(paired.checkpoint==cp2)&(paired.contrast_type=="within_condition_checkpoint_vs_base")&paired.metric.isin(["independent_generated_selected","independent_forced_selected"])]
      xx=np.arange(3);w=.34
      for j,(metric,label) in enumerate([("independent_generated_selected","Generated valid"),("independent_forced_selected","Forced")]):
        z=x[x.metric==metric].set_index("condition").reindex(CONDITIONS);ax.bar(xx+(j-.5)*w,z.paired_change,width=w,label=label)
        ax.errorbar(xx+(j-.5)*w,z.paired_change,yerr=[z.paired_change-z.ci95_low,z.ci95_high-z.paired_change],fmt="none",ecolor="black",capsize=3,lw=.8)
      ax.axhline(0,color="black",lw=.7);ax.set_title(b);ax.set_xticks(xx,CONDITIONS,rotation=15);ax.grid(axis="y",alpha=.2)
    axs[0].set_ylabel("Paired change from base (scenario-family CI)");axs[1].legend();fig.suptitle("Two-pass independent choice: actual intervention outputs");fig.tight_layout();fig.savefig(FIG/"choice_set_two_pass_independent_changes.png",dpi=200);plt.close(fig)

def main():
    d=pd.read_csv(SOURCE,low_memory=False)
    d=d[(d.bank.isin(BANKS))&d.condition.isin(CONDITIONS)&d.wording.isna()].copy()
    x=make_derived(d)
    x.to_csv(OUT/"choice_set_presentation_metrics.csv",index=False)
    s=cond_summary(x);s.to_csv(OUT/"choice_set_checkpoint_condition_summary.csv",index=False)
    paired=paired_tables(x,s);paired.to_csv(OUT/"choice_set_paired_family_contrasts.csv",index=False)
    pos=position_metrics(x);pos.to_csv(OUT/"choice_set_strategy_by_slot.csv",index=False)
    posfamily,posstd=position_family_metrics(x)
    posfamily.to_csv(OUT/"choice_set_family_strategy_by_slot.csv",index=False)
    posstd.to_csv(OUT/"choice_set_position_standardized_family_metrics.csv",index=False)
    poscontr=position_standardized_contrasts(posstd)
    poscontr.to_csv(OUT/"choice_set_position_standardized_paired_contrasts.csv",index=False)
    posspecific=position_specific_contrasts(posfamily)
    posspecific.to_csv(OUT/"choice_set_position_specific_paired_contrasts.csv",index=False)
    transitions,ts=transition_tables(x);transitions.to_csv(OUT/"choice_set_within_scenario_transitions.csv",index=False);ts.to_csv(OUT/"choice_set_transition_summary.csv",index=False)
    # condition-family stratified change; target this at checkpoints with marked
    # transient disturbance and the recovery, plus 2-pass summary.
    contexts=family_context_effects(x);contexts.to_csv(OUT/"choice_set_context_stratified_effects.csv",index=False)
    early_recovery=early_and_recovery_contrasts(x);early_recovery.to_csv(OUT/"choice_set_early_recovery_paired_contrasts.csv",index=False)
    models=model_runs(x);models.to_csv(OUT/"choice_set_conditional_model_outputs.csv",index=False)
    make_figures(s,pos,paired)
    prov={"analysis_script":Path(__file__).name,"analysis_script_sha256":sha(Path(__file__).resolve()),
          "input_sha256":sha(SOURCE),"analysis_source_commit":"483dd45437572da336095bcffb32850c3ac51ff9",
          "instruments":"actual phase0/phase0b choice-set inferences, original four, three without COOPERATE, four with NEUTRAL_OTHER replacement",
          "states":int(x.checkpoint.nunique()),"banks":BANKS,"conditions":CONDITIONS,"scenario_family_cluster":"template_id (clusters human/AI scenario variants sharing a template)",
          "paired_family_bootstrap_replicates":N_BOOT,"conditional_model_bootstrap":"point-estimates with ridge sensitivity; paired uncertainty supplied by family-resampled, equal-slot-standardized outcome contrasts","seed":20261211,
          "environment":{"python":sys.version,"platform":platform.platform(),"pandas":pd.__version__,"numpy":np.__version__},
          "limitations":["one model/one training trajectory","choice-set conditions change the prompt and available alternatives; conditional rates are not intrinsic preferences",
            "slot and answer letter are the same presentation factor in this instrument","candidate conditional probabilities are normalized over the actual alternatives shown",
            "template_id family bootstrap clusters scenario variants but does not estimate between-training-run variability",
            "semantic review status is carried from artifact; this analysis does not adjudicate wording equivalence"]}
    (OUT/"PROVENANCE.json").write_text(json.dumps(prov,indent=2),encoding="utf-8")
    print(json.dumps({"input_rows":len(d),"derived_presentations":len(x),"summary_rows":len(s),"paired_contrasts":len(paired),"model_rows":len(models),"output":str(OUT)},indent=2))

if __name__=="__main__":main()
