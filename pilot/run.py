"""Replay the frozen development sample. Run from the repository root."""
import hashlib
import json
from pathlib import Path
from verislam.checks import audit

HERE = Path(__file__).parent
ROOT = HERE.parent


def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def experiment():
    snapshot = json.loads((HERE/'snapshot.json').read_text(encoding='utf8'))
    for name in ('candidates.py', 'TASKS.md'):
        if digest(HERE/name) != snapshot[name]:
            raise RuntimeError('Frozen file differs from snapshot: ' + name)
    from . import candidates as c
    methods = {'rigid': (c.rigid_svd, c.rigid_horn),
               'center': (c.center_matrix, c.center_vector),
               'match': (c.match_linear, c.match_sorted),
               'error': (c.error_vectorized, c.error_stream)}
    runs = []
    for task, functions in methods.items():
        for fn in functions:
            try:
                c.companion(fn)
                baseline = 'pass'
            except AssertionError:
                baseline = 'mismatch'
            except Exception:
                baseline = 'inconclusive'
            checks = audit(task, fn)
            runs.append(dict(task=task, function=fn.__name__, companion=baseline,
                             probes=checks))
    probes = [p for r in runs for p in r['probes']]
    counts = {k: sum(p['status'] == k for p in probes)
              for k in ('pass','mismatch','inconclusive')}
    return dict(snapshot=snapshot, checks_sha256=digest(ROOT/'verislam'/'checks.py'),
                functions=len(runs), companion_pass=sum(r['companion']=='pass' for r in runs),
                probe_counts=counts, flagged=[r['function'] for r in runs if any(
                    p['status']=='mismatch' for p in r['probes'])], runs=runs)


def main():
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, help='write a JSON record')
    p.add_argument('--verify', action='store_true', help='compare outcomes with archived results')
    args = p.parse_args()
    report = experiment()
    for r in report['runs']:
        errors = [p['case'] for p in r['probes'] if p['status'] != 'pass']
        print(r['function'], 'companion', r['companion'], 'exceptions', errors)
    print(report['companion_pass'], 'companion checks passed.', report['probe_counts'])
    if args.verify:
        expected = json.loads((ROOT/'results'/'pilot.json').read_text(encoding='utf8'))
        if expected != report:
            raise SystemExit('Replay differs from the archive. Inspect --output for details.')
        print('Replay matches the archived record, including expected mismatches.')
    if args.output:
        args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+'\n',encoding='utf8')


if __name__ == '__main__':
    main()
