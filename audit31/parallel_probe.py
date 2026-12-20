"""Small real-network test of Exp6's multi-process path and candidate identity."""
from pathlib import Path
from tempfile import TemporaryDirectory
from dataclasses import replace
from collections import defaultdict
import time, optuna
import orbilink.experiments as e
optuna.logging.set_verbosity(optuna.logging.ERROR)
with TemporaryDirectory() as root:
    c=e.Campaign("exp6","research",Path(root),None,None,None,None,None,None,False,4)
    h=e.HyperparameterSearch(c)
    h.started=time.perf_counter()
    c.filters["sizes"]=[96]
    # Exercise actual workers with the normal three 96-KA tapes, short horizons.
    c.timing=replace(c.timing,warmup_s=0.5,measure_s=4.,drain_s=0.5)
    fam=next(f for f in h.families if f["id"]=="O1")
    h._research_candidates(fam,{})
    method=h._ask_candidate(fam,set())
    specs=c.plan([method],seeds=h.calibration_seeds,phase="search")
    live={}
    start=time.perf_counter()
    rows=h._advance_many(specs,live)
    print("Parallel 3 scenario wall",time.perf_counter()-start,flush=True)
    scored=h._score(fam,[method],rows)[0]
    h._family_ref={fam["id"]:max(scored["objective_mean"],1e-9)}
    h._tell_search(fam,method,scored)
    print("First real Optuna trial",h._studies["O1"].trials[0].state,h._studies["O1"].trials[0].value,scored["worst_violation"],flush=True)
    print("Handles retained",sum(x is not None for x in live.values()),"out of",len(live),flush=True)
    # A worker-completed full horizon should reproduce a same-tape single run.
    spec=specs[0]
    result=h._finish_search(spec,live[spec.run_id(c.ctx,c.source)])
    completed=e._load_rows(c.dir,[result["run_id"]])[0]
    single=e.run_single(c.ctx,spec)["row"]
    for k in ("generated","delivered","events_processed","pdr",h.objective,h.constraint):
        assert completed[k]==single[k],(k,completed[k],single[k])
    print("Parallel final recomputation matches independent simulation",flush=True)
    print("Search partial evaluation",rows[0][h.objective],rows[0][h.constraint],flush=True)

    # Reproduce the two calls in _run_research with the study preserved,
    # but a fresh seen set for each batch.
    seen1=set()
    seen2=set()
    h2=e.HyperparameterSearch(c)
    h2._research_candidates(fam,{})
    ids=defaultdict(set)
    for seen,count in ((seen1,4),(seen2,12)):
        for i in range(count):
            m=h2._ask_candidate(fam,seen)
            assert m is not None
            ids[m.method_id].add(str(m.params))
            h2._tell_search(fam,m,dict(family="O1",objective_mean=100.+i,feasible=True,worst_violation=0.01,per_scenario={"known":{"violation":0.01}}))
    print("CANDIDATE identity: ",len(ids),"distinct names for 16 requested points",flush=True)
    dup={k:len(v) for k,v in ids.items() if len(v)>1}
    print("IDs shared by different parameter sets",dup,flush=True)
    assert not dup, "different parameter sets share method IDs and _score groups by method ID"
