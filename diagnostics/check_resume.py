"""Test one real 150 -> 300 second trajectory with reduced traffic and size."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from dataclasses import replace
sys.path.insert(0,str(Path("src").resolve()))
import orbilink.experiments as e
with TemporaryDirectory() as tmp:
    c=e.Campaign("exp6","research",Path(tmp),None,None,None,None,None,None,False,1)
    h=e.HyperparameterSearch(c)
    spec=next(s for s in c.plan() if s.method.method_id=="O1" and s.scenario.level=="moderate")
    spec=replace(spec,scenario=replace(spec.scenario,n=16,id="micro",rho=.01))
    row,handle=h._advance_search(spec,150.)
    obs=handle["sim"].observer
    print("first 150 s",row)
    print("phase bits",dict(obs.control_bits_phase),"measured per node",sum(obs.tx_bits.values())/150/16)
    print("stretch samples",len(obs.stretch_finite)+obs.stretch_inf)
    result=h._finish_search(spec,handle)
    resumed=e._load_rows(c.dir,[result["run_id"]])[0]
    single=e.run_single(c.ctx,spec)["row"]
    for k in ["generated","delivered","events_processed","pdr",h.objective,h.constraint,"conservation_ok"]:
        print(k,resumed[k],single[k])
        assert resumed[k]==single[k]
    print("Matches independent 300s run")
