"""Measure the actual new worker implementation on 15 simulated seconds."""
from pathlib import Path
from tempfile import TemporaryDirectory
from dataclasses import replace
from concurrent.futures import ProcessPoolExecutor
import time,resource
import orbilink.experiments as e

def wrapped(paths,spec,seconds,series_dir):
    start=time.perf_counter()
    before=time.process_time()
    row=e._advance_search_worker(paths,spec,seconds,series_dir)
    return spec.scenario.id, time.perf_counter()-start,time.process_time()-before,resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,row

if __name__=="__main__":
    with TemporaryDirectory() as d:
        c=e.Campaign("exp6","research",Path(d),None,None,None,None,None,None,False,4)
        c.filters["sizes"]=[96]
        # Real seed 100, correct full horizon and warmup. Stop at 15 model seconds
        # including a scaled 3s warmup, exclusively for benchmarking.
        c.timing=replace(c.timing,warmup_s=3.,measure_s=30.,drain_s=1.)
        s=c.plan([c.ctx.protocols.method("O1")],seeds=[100],phase="search")
        start=time.perf_counter()
        with ProcessPoolExecutor(max_workers=8) as pool:
            jobs=[pool.submit(wrapped,c.ctx.paths(),spec,12.,str(c.dir)) for spec in s]
            for f in jobs:
                print(f.result(),flush=True)
        print("elapsed wall",time.perf_counter()-start,flush=True)
