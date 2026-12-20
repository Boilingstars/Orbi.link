"""Structural test only. Simulations replaced by synthetic rows in a temporary directory.
Scalar constraints let execution get past the first real Optuna error. No simulations or science."""
import sys
from pathlib import Path
from collections import Counter
from tempfile import TemporaryDirectory
from unittest.mock import patch
import optuna,yaml
sys.path.insert(0,str(Path("src").resolve()))
import orbilink.experiments as e

def check(root):
    c=e.Campaign("exp6","research",root,None,None,None,None,None,None,False,8)
    h=e.HyperparameterSearch(c)
    plan=h.planned_specs()
    seen=[]
    rows={}
    snapshots=[]
    first=[]
    def record(s):
        uid=s.run_id(c.ctx,c.source)
        m=s.method.method_id
        value={"B3_threshold":100.,"O1":110.}.get(m,80. if m.startswith("B3_threshold") else 40.)
        if m=="O1#002": value=1.
        rows[uid]=dict(method=m,phase=s.phase,n=s.scenario.n,scenario=s.scenario.id,seed=s.seed,
                status="ok",pdr=1.,control_traffic_bps=value,**{h.constraint:0.01,h.objective:value/s.scenario.n})
        return uid
    def advance(s,seconds):
        seen.append(s)
        partial=rows[record(s)].copy()
        partial[h.constraint]=None
        return partial,{}
    def execute(ss):
        if ss and ss[0].phase=="diagnostic" and not first:
            first.extend(seen)
        seen.extend(ss)
        return [{"run_id":record(s),"status":"ok"} for s in ss]
    c.execute=execute
    h._advance_search=advance
    h._finish_search=lambda s,handle: {"status":"ok","run_id":s.run_id(c.ctx,c.source)}
    write=h._freeze
    def freeze(*args):
        write(*args)
        snapshots.append(yaml.safe_load((c.dir/"frozen_protocols.yaml").read_text()))
    h._freeze=freeze
    orig=optuna.trial.Trial.set_constraint
    def scalar(self,k,v):
        return orig(self,k,max(v) if isinstance(v,tuple) else v)
    with patch.object(optuna.trial.Trial,"set_constraint",scalar),patch.object(e,"_load_rows",lambda d,ids:[rows[k] for k in ids if k in rows]),patch.object(e,"summarize_series",lambda d:{"planned":len(plan),"ok":0,"failed":0}):
        h.run()
    print("SYNTHETIC structure only. Original scheduler, no production outputs.")
    for label,ss in (("planned",plan),("execution",seen),("before first diagnostic",first)):
        print(label,len(ss),Counter(s.phase for s in ss))
        print("O2 search sizes",Counter(s.scenario.n for s in ss if s.phase=="search" and s.method.method_id.startswith("O2#")))
        print("old CPU-hours",round(sum(c._estimate(s)[0] for s in ss)/3600,2))
    print("rank of feasible 1 vs 100:",[h._rank_score(dict(feasible=True,worst_violation=0.01,objective_mean=x)) for x in (1,100)])
    print("diagnostic input baseline saving=-10%, tuned=50%. CSV:",e.read_csv(c.dir/"early_results.csv")[0])
    for name,obj in [("before validation",snapshots[0]),("final",yaml.safe_load((c.dir/"frozen_protocols.yaml").read_text()))]:
        print(name,"w_ref_s metadata",obj["frozen_metadata"].get("w_ref_s"),"O1 period",obj["methods"]["O1"]["params"]["period_s"],"O3 period",obj["methods"]["O3"]["params"]["period_s"],"smoke",obj["frozen_metadata"]["untuned_smoke"])
    print("OOD non-default vs methods from configs:",sum(s.method.params!=c.ctx.protocols.method(s.method.method_id.split('#')[0]).params for s in seen if s.phase=='ood'))
    print("OOD factors: N / rho / k / traffic / satellite outages",sorted(set((s.scenario.n,s.scenario.rho,s.scenario.background_interference_ratio,s.scenario.traffic_profile,len(s.scenario.scheduled_sat_failures)) for s in seen if s.phase=='ood')))
    print("actual run IDs outside manifest:",len(set(rows)-{x["run_id"] for x in e.read_json(c.dir/"manifest.json")["runs"]}))
    print("final freeze metadata",yaml.safe_load((c.dir/"frozen_protocols.yaml").read_text())["frozen_metadata"])
    print("parsed smoke_only flag",e.load_protocols(c.dir/"frozen_protocols.yaml").smoke_only)
    print("duplicated candidate names across search",[(name,len({str(s.method.params) for s in seen if s.phase=="search" and s.method.method_id==name})) for name in sorted({s.method.method_id for s in seen if s.phase=="search" and s.method.method_id.startswith("O1#")})])
if __name__=="__main__":
    optuna.logging.set_verbosity(optuna.logging.ERROR)
    with TemporaryDirectory() as d:
        check(Path(d))
