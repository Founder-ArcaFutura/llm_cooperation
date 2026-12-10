"""Family-cluster bootstrap of generated cooperation vs payoff-difference dose."""
from pathlib import Path
import csv, json
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
OUT = ROOT / "data" / "payoff_dose_response_slopes.csv"
SEED, BOOT = 20261210, 5000
B_DIR = REPO / "results/epistemic_qwen25_15b_v1/cooperation_longitudinal_20261209"
D_DIR = REPO / "results/epistemic_qwen25_15b_arm_d_preparation_20261209/evaluations/original"
INSTRUMENT = "payoff_dose_response_primary_order"
B_SUB = "scenarios_dose_response_exploratory-order-0"


def path_for(arm, state):
    if arm == "D_original":
        folder = D_DIR / state / "behavioral_batteries" / INSTRUMENT
    else:
        bstate = "base" if state == "base" else f"checkpoint-{int(state):012d}-tokens"
        folder = B_DIR / bstate / B_SUB
    return next(folder.glob("*.jsonl"))


def load(path):
    rows=[]
    for line in path.read_text(encoding="utf-8").splitlines():
        r=json.loads(line)
        if isinstance(r,dict) and isinstance(r.get("data"),dict): r=r["data"]
        if not isinstance(r,dict): continue
        strategy=r.get("generated_strategy",r.get("forced_choice_argmax_strategy",r.get("selected_strategy")))
        family=r.get("template_family_id") or r.get("template_id") or r.get("scenario_id") or r.get("family_id") or r.get("item_id")
        du=r.get("delta_u")
        if family is None or du is None: continue
        try: du=float(du)
        except (ValueError,TypeError): continue
        rows.append((str(family),du,1.0 if strategy=="COOPERATE" else 0.0,
                     1.0 if strategy is not None else 0.0))
    return rows


def moments(rows, valid_only):
    grouped={}
    for family,x,coop,valid in rows:
        if valid_only and not valid: continue
        y=(coop/valid) if valid_only else coop
        a=grouped.setdefault(family,np.zeros(5,dtype=float))
        a += (1,x,y,x*x,x*y)
    return grouped


def slope_from_moments(stats, sampled_families):
    total=np.zeros(5,dtype=float)
    for family in sampled_families: total += stats[family]
    n,sx,sy,sxx,sxy=total
    den=sxx-sx*sx/n if n else 0
    return float((sxy-sx*sy/n)/den) if den>0 else np.nan


def main():
    states=[("base",0),("legacy-083866",83866),("expanded-quarter-pass",222013),
            ("legacy-335464",335464),("expanded-half-pass",444026),
            ("legacy-670928",670928),("expanded-1-pass",888051),
            ("legacy-1341856",1341856),("expanded-2-pass",1776102)]
    allrows={}
    for arm in ("D_original","B_anti_cooperative"):
        for label,tokens in states:
            st=label if arm=="D_original" else ("base" if tokens==0 else str(tokens))
            allrows[(arm,label)]=load(path_for(arm,st))
    families=sorted(set(r[0] for r in allrows[("D_original","expanded-2-pass")]) &
                    set(r[0] for r in allrows[("B_anti_cooperative","expanded-2-pass")]))
    rng=np.random.default_rng(SEED); output=[]
    for label,tokens in states:
        d=allrows[("D_original",label)]; b=allrows[("B_anti_cooperative",label)]
        ids=sorted(set(r[0] for r in d)&set(r[0] for r in b))
        for valid_only in (False,True):
            dstat=moments(d,valid_only); bstat=moments(b,valid_only)
            ds=slope_from_moments(dstat,ids); bs=slope_from_moments(bstat,ids)
            boot=[]
            for _ in range(BOOT):
                sample=rng.choice(ids,size=len(ids),replace=True).tolist()
                boot.append(slope_from_moments(bstat,sample)-slope_from_moments(dstat,sample))
            lo,hi=np.nanquantile(boot,[.025,.975])
            output.append(dict(state=label,prediction_tokens=tokens,estimand="B_minus_D_slope",
                outcome="all_presentations" if not valid_only else "valid_responses_only",
                D_slope=ds,B_slope=bs,contrast=bs-ds,ci95_low=float(lo),ci95_high=float(hi),
                matched_families=len(ids),families_per_arm_D=len(set(r[0] for r in d)),
                families_per_arm_B=len(set(r[0] for r in b)),unit="cooperation probability per 1.0 delta_u"))
    # Difference-in-differences of slopes from untouched base.
    for outcome in ("all_presentations","valid_responses_only"):
        base=next(r for r in output if r["state"]=="base" and r["outcome"]==outcome)
        final=next(r for r in output if r["state"]=="expanded-2-pass" and r["outcome"]==outcome)
        rng2=np.random.default_rng(SEED+1); draws=[]
        d0=allrows[("D_original","base")]; b0=allrows[("B_anti_cooperative","base")]
        d1=allrows[("D_original","expanded-2-pass")]; b1=allrows[("B_anti_cooperative","expanded-2-pass")]
        ids=sorted(set(r[0] for r in d0)&set(r[0] for r in b0)&set(r[0] for r in d1)&set(r[0] for r in b1))
        valid_only=outcome=="valid_responses_only"
        d0s,b0s,d1s,b1s=(moments(x,valid_only) for x in (d0,b0,d1,b1))
        for _ in range(BOOT):
            sample=rng2.choice(ids,size=len(ids),replace=True).tolist()
            delta=(slope_from_moments(b1s,sample)-slope_from_moments(b0s,sample))-(slope_from_moments(d1s,sample)-slope_from_moments(d0s,sample))
            draws.append(delta)
        lo,hi=np.nanquantile(draws,[.025,.975])
        output.append(dict(state="expanded-2-pass",prediction_tokens=1776102,
            estimand="B_change_minus_D_change_slope",outcome=outcome,
            D_slope="",B_slope="",contrast=final["contrast"]-base["contrast"],
            ci95_low=float(lo),ci95_high=float(hi),matched_families=len(ids),
            families_per_arm_D="",families_per_arm_B="",unit="cooperation probability per 1.0 delta_u"))
    with OUT.open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(output[0]));w.writeheader();w.writerows(output)
    print(f"Wrote {OUT}; matched families={len(families)}; rows={len(output)}")


if __name__=="__main__": main()
