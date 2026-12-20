"""Two deterministic O3 checks. Run from Orbi.link root with Python."""
from pathlib import Path
import sys
sys.path[:0]=[str(Path("src").resolve()), str(Path("tests").resolve())]
from fakes import FakeView, FLOODING, PotentialGraph, capture_originations
from orbilink.routing.orbilink import OrbiLinkProtocol, TIMER_WEIGHT
from orbilink.config import load_protocols

m=load_protocols(Path("configs/protocols.yaml")).method("O3")
w=m.params["threshold"]["w_ref_s"]
v=FakeView(PotentialGraph(2,[(0,1)], physical=False),0)
v.forecast.weights[0]=v.w[0]=w
p=OrbiLinkProtocol(v,m,FLOODING)
sent=capture_originations(p)
p.on_init()
v.t=0.5
v.w[0]=w+0.0008
p.on_local_observation([0],"periodic")
actual=v.timers[(TIMER_WEIGHT,0)]
expected=p._own[0].t_weight+p.threshold.period_of(0)
print("After 0.8 ms change, last announcement at",p._own[0].t_weight,"s, current deadline",expected,"scheduled",actual)
v.t=0.7
v.up[0]=False
p.on_local_observation([0],"failure")
v.t=0.9
v.up[0]=True
v.w[0]=w
p.on_local_observation([0],"recovery")
print("Residual speed after recovery",p.threshold.speed[0],"expected 0.0. Period",p.threshold.period_of(0))
assert abs(expected-actual)<1e-8 and p.threshold.speed[0]==0, "O3 deadline or recovery history"
