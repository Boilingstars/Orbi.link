"""Estimate only, using CPU-time correction factors of previous c0c1528 measurements."""
from pathlib import Path
from dataclasses import replace
from collections import defaultdict
import orbilink.experiments as e
import tempfile
factors={16:(.083,.083),48:(.102,.222),96:(.1605,.5385),256:(.727,1.0565),512:(1.759,1.759)}
def cpus(c,s):
    sc=s.scenario
    hi=(sc.rho or 0.)>.5 or sc.burst_multiplier>=2
    return c._estimate(s)[0]*factors[sc.n][int(hi)]/3600
with tempfile.TemporaryDirectory() as d:
    costs={}
    for name in ['exp1','exp6','exp0','exp3','exp2','exp4']:
        c=e.Campaign(name,'research',Path(d),None,None,None,None,None,None,False,8)
        specs=e.HyperparameterSearch(c).planned_specs() if name=='exp6' else c.plan()
        costs[name]=sum(cpus(c,s) for s in specs)
        print(name,len(specs),round(costs[name],2),'CPU-h')
        if name=='exp6':
            full=sum(cpus(c,s) for s in specs if s.phase=='search')
            part=sum(cpus(c,replace(s,timing=replace(s.timing,measure_s=150.))) for s in specs if s.phase=='search')
            starter=[s for s in specs if s.phase=='search' and s.method.method_id.startswith(('O1#','B3_threshold#')) and int(s.method.method_id.split('#')[1])<4]
            sf=sum(cpus(c,s) for s in starter)
            sp=sum(cpus(c,replace(s,timing=replace(s.timing,measure_s=150.))) for s in starter)
            d1=sum(cpus(c,s) for s in specs if s.phase=='diagnostic' and s.scenario.id.startswith('DIAG1_'))
    tot=sum(costs.values())
    print('full estimated CPU hours',round(tot,2),'at 8x80%',round(tot/6.4,2))
    print('search full',round(full,2),'150s partial',round(part,2),'starter full',round(sf,2),'starter partial',round(sp,2),'diagnostic1',round(d1,2))
    print('as coded 3 concurrent partial workers at 80%, followed by individual sequential full recomputations; assumes half to all survive')
    for keep in [.5,1.]:
        print('surviving share',keep,'first report',round(sp/2.4+sf*keep+d1/6.4,2),'whole',round(part/2.4+full*keep+(tot-full)/6.4,2))
