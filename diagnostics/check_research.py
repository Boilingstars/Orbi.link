"""Non-destructive Exp6 integration probes. Run from repo root. No full-size trials."""
from pathlib import Path
from dataclasses import replace
from tempfile import TemporaryDirectory
import sys, traceback
sys.path.insert(0,str(Path("src").resolve()))
import optuna
import orbilink.experiments as e

def campaign(root):
    return e.Campaign("exp6","research",root,None,None,None,None,None,None,False,8)

def real(root):
    c=campaign(root)
    h=e.HyperparameterSearch(c)
    advance=h._advance_search
    def brief(spec, seconds):
        short=replace(spec,timing=replace(spec.timing,warmup_s=0.5,measure_s=4.,drain_s=0.5))
        row,handle=advance(short,2.)
        o=handle['sim'].observer
        print(spec.scenario.id,spec.scenario.n,"partial constraint:",row[h.constraint],
              "observed stretch samples:",len(o.stretch_finite)+o.stretch_inf,
              "control bits:",dict(o.control_bits_phase),flush=True)
        return row,handle
    h._advance_search=brief
    def stop_after_first(fam,method,scored):
        original(fam,method,scored)
        raise SystemExit("First study.tell succeeded; further simulations intentionally omitted")
    original=h._tell_search
    h._tell_search=stop_after_first
    try:
        h.run()
    except Exception:
        traceback.print_exc()
        print("manifest exists:",(c.dir/'manifest.json').exists())
        print("progress exists:",(root/'progress.jsonl').exists())
        print("trials:",[(t.state.name,t.value) for t in h._studies['O1'].trials])
        raise

if __name__=="__main__":
    with TemporaryDirectory() as d:
        real(Path(d))
