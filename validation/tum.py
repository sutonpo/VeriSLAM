"""Evaluate recorded frame times and controlled perturbations separately."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from pilot.candidates import match_linear, match_sorted, rigid_horn, rigid_svd
from verislam.core import match, fit, read_tum


def micros(token):
    """Parse the nonnegative epoch timestamps as integer microseconds."""
    sec, _, fraction = token.partition('.')
    if not sec.isdigit() or len(fraction)>6 or (fraction and not fraction.isdigit()):
        raise ValueError('expected TUM timestamp with up to six decimal places')
    return int(sec)*1000000 + int(fraction.ljust(6,'0'))


def decimal_time(t):
    return f'{t//1000000}.{t%1000000:06d}'


def oracle(ref, est, limit_us):
    # Exhaustive scan in integer ticks, independent of the production search.
    # argmin returns the first (earlier) minimum in the sorted input.
    r = np.array([micros(t) for t in ref],dtype=np.int64)
    used = np.zeros(len(r),dtype=bool)
    pairs = []
    for j,stamp in enumerate(est):
        gaps = np.abs(r-micros(stamp))
        gaps[used] = np.iinfo(np.int64).max
        k = int(np.argmin(gaps))
        if gaps[k] <= limit_us:
            used[k] = True
            pairs.append((k,j))
    return pairs


def scan(ref, est, limit_us):
    truth = {j:i for i,j in oracle(ref,est,limit_us)}
    results = {'queries':len(est),'tolerance_us':limit_us,'reference_matches':len(truth)}
    for fn in (match_linear,match_sorted,match):
        if fn is match:
            pairs = fn(ref,est,decimal_time(limit_us))
        else:
            pairs = fn(list(map(float,ref)),list(map(float,est)),limit_us/1000000)
        got = {j:i for i,j in pairs}
        missing = len(truth.keys()-got.keys())
        added = len(got.keys()-truth.keys())
        changed = sum(got[j]!=truth[j] for j in got.keys() & truth.keys())
        results[fn.__name__] = dict(matches=len(got),missing=missing,extra=added,
                                   different_index=changed,disagreements=missing+added+changed)
    return results


def read_inputs(folder):
    streams, hashes = {}, {}
    for key in ['groundtruth','rgb','depth']:
        f = folder/(key+'.txt')
        rows = [s.split() for s in f.read_text(encoding='utf-8-sig').splitlines()
                if s.strip() and not s.lstrip().startswith('#')]
        streams[key] = [r[0] for r in rows]
        values = [micros(t) for t in streams[key]]
        if not values or values != sorted(set(values)):
            raise ValueError('timestamps must be strictly increasing')
        # Hash the numeric tokens used, ignoring comments, whitespace and image paths.
        payload = '\n'.join(' '.join(r if key=='groundtruth' else r[:1]) for r in rows)
        hashes[key] = hashlib.sha256(payload.encode('ascii')).hexdigest()
    return streams, hashes


def run(folder):
    ts, hashes = read_inputs(folder)
    gt, xyz = read_tum(folder/'groundtruth.txt')
    report = {'input_sha256':hashes, 'rows':{k:len(v) for k,v in ts.items()},'native':{}}
    for r,e in [('groundtruth','rgb'),('groundtruth','depth'),('depth','rgb')]:
        report['native'][r+'_'+e] = [scan(ts[r],ts[e],tol)
            for tol in [1000,2000,5000,10000,20000]]
    # Keep only well-separated samples so rejection cannot be hidden by a neighbor.
    ref = gt[::10]
    shifted = [decimal_time(micros(t)+10000) for t in ref]
    report['controlled_shift'] = scan(ref,shifted,10000)
    # A 10% scaling of actual positions is an injected error, never a SLAM estimate.
    scaled = xyz*1.1
    expected = 0.1*np.sqrt(np.mean(np.sum((xyz-xyz.mean(axis=0))**2,axis=1)))
    vals = {'analytic_rigid':expected, 'svd':rigid_svd(scaled,xyz),
            'horn':rigid_horn(scaled,xyz),'fixed':fit(scaled,xyz)[0],
            'scale_fitted':fit(scaled,xyz,'sim3')[0]}
    report['controlled_scale_rmse_m'] = {k:round(float(v),9) for k,v in vals.items()}
    return report


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--output',type=Path)
    p.add_argument('--verify', action='store_true')
    a=p.parse_args()
    report=run(a.folder)
    if a.output:
        a.output.write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    if a.verify:
        archived = Path(__file__).resolve().parents[1]/'results'/'tum_desk.json'
        if report != json.loads(archived.read_text(encoding='utf8')):
            raise SystemExit('Data or measurements differ from archived fr1_desk results')
        print('All input hashes and measurements agree.')
    for name,rows in report['native'].items():
        print(name, '(tolerance in us, reference pairs, linear / sorted / exact disagreements)')
        for row in rows:
            print(row['tolerance_us'],row['reference_matches'],
                  *(row[k]['disagreements'] for k in ['match_linear','match_sorted','match']))
    print(report['controlled_shift'])
    print(report['controlled_scale_rmse_m'])
