"""Structural checks with no network simulation and temporary output."""
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import defaultdict
import optuna
import orbilink.experiments as e
optuna.logging.set_verbosity(optuna.logging.ERROR)
with TemporaryDirectory() as root:
    c=e.Campaign("exp6","research",Path(root),None,None,None,None,None,None,False,4)
    h=e.HyperparameterSearch(c)
    fam=next(f for f in h.families if f["id"]=="O1")
    h._research_candidates(fam,{})
    ids=defaultdict(set)
    for count in (4,12):
        # _search_family recreates this set each time.
        seen=set()
        for i in range(count):
            m=h._ask_candidate(fam,seen)
            assert m is not None
            ids[m.method_id].add(str(m.params))
            h._tell_search(fam,m,dict(family="O1",objective_mean=100.+i,feasible=True,worst_violation=0.01,per_scenario={"known":{"violation":0.01}}))
    print("O1 points=16 unique IDs=",len(ids),"conflicting IDs:",{k:len(v) for k,v in ids.items() if len(v)>1})
    c.filters["sizes"]=[96] # actual state at the freeze call
    print("freeze with internal filters:",h._grid_complete())
    print("OOD rows",len(h._ood_scenarios()))
    print("All checks above inspect actual configuration/scheduler, not scientific results.")
