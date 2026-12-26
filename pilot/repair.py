"""Re-test a separate corrected matcher. Leave frozen functions unchanged."""
from itertools import combinations
from verislam.checks import audit
from verislam.core import match
from .candidates import match_linear, match_sorted


def grid():
    # Independent oracle: exhaustive scan in integer tenths, no float subtraction.
    # Five possible ticks, 31 nonempty subsets on each side, three tolerances.
    subsets = [s for n in range(1,6) for s in combinations(range(5),n)]
    counts = {fn.__name__:0 for fn in (match_linear,match_sorted,match)}
    total = 0
    for a in subsets:
        for b in subsets:
            for tol in (0,1,2):
                total += 1
                used, expected = set(), []
                for j,t in enumerate(b):
                    opts = [(abs(t-x),i) for i,x in enumerate(a)
                            if i not in used and abs(t-x) <= tol]
                    if opts:
                        _,i = min(opts)
                        expected.append((i,j))
                        used.add(i)
                for fn in (match_linear,match_sorted,match):
                    got = fn([x/10 for x in a],[x/10 for x in b],tol/10)
                    counts[fn.__name__] += int(got != expected)
    return dict(cases=total, mismatched_cases=counts,
                repaired_match_probes=audit('match',match))


if __name__ == '__main__':
    import json
    print(json.dumps(grid(), indent=2))
