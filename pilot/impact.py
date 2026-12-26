"""Hold poses and alignment fixed. Vary only association implementation."""
from pathlib import Path
from verislam.core import match, fit, read_tum
from .candidates import match_linear, match_sorted

EXAMPLES = Path(__file__).resolve().parents[1]/'examples'


def measure():
    rt, ref = read_tum(EXAMPLES/'reference.txt')
    et, est = read_tum(EXAMPLES/'candidate.txt')
    report = {}
    for fn in (match_linear,match_sorted,match):
        pairs = fn(list(map(float,rt)),list(map(float,et)),0.01)
        value, _ = fit(est[[j for _,j in pairs]],ref[[i for i,_ in pairs]])
        report[fn.__name__] = dict(pairs=pairs, rmse_m=round(value,9))
    return report


if __name__=='__main__':
    import json
    print(json.dumps(measure(),indent=2))
