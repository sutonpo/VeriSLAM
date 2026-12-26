"""Trajectory review conventions and deterministic reference routines."""
from bisect import bisect_left
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path
import numpy as np


def _time(t):
    # A file token stays decimal all the way through pairing. For a Python
    # float use its round-trip spelling. Lost input digits cannot be recovered.
    try:
        value = Decimal(str(t))
        if not value.is_finite() or abs(value.as_tuple().exponent) > 100:
            raise ValueError('unsupported time precision')
        return Fraction(value)
    except InvalidOperation as exc:
        raise ValueError('invalid timestamp') from exc


def match(ref, est, tolerance):
    """Estimate-order, one-to-one nearest neighbor. Ties favor earlier time."""
    limit = _time(tolerance)
    if limit < 0:
        raise ValueError('negative tolerance')
    ref, est = ([_time(v) for v in a] for a in (ref, est))
    for seq in (ref, est):
        if any(b <= a for a, b in zip(seq, seq[1:])):
            raise ValueError('timestamps must be strictly increasing')
    available = list(range(len(ref)))
    out = []
    for j, t in enumerate(est):
        if not available:
            break
        k = bisect_left(available, t, key=ref.__getitem__)
        slots = range(max(0,k-1), min(k+1,len(available)))
        pos = min(slots, key=lambda p: (abs(ref[available[p]]-t), available[p]))
        if abs(ref[available[pos]]-t) <= limit:
            out.append((available.pop(pos),j))
    return out


def read_tum(path):
    """Read TUM text: seconds tx ty tz qx qy qz qw. Only positions are scored."""
    times, points = [], []
    for line, raw in enumerate(Path(path).read_text(encoding='utf-8-sig').splitlines(), 1):
        fields = raw.partition('#')[0].split()
        if not fields:
            continue
        if len(fields) != 8:
            raise ValueError(f'{path} line {line} needs eight fields')
        a = np.array(fields[1:],dtype=float)
        if not np.isfinite(a).all() or not np.any(a[3:]):
            raise ValueError(f'invalid pose at line {line}')
        times.append(fields[0])
        points.append(a[:3])
    if not times:
        raise ValueError('empty trajectory')
    return times, np.asarray(points)


def fit(estimate, reference, mode='se3'):
    """Return translation RMSE and scale after a least-squares fit."""
    x, y = (np.asarray(a, dtype=float) for a in (estimate,reference))
    if mode not in ('se3','sim3'):
        raise ValueError('alignment must be se3 or sim3')
    if x.ndim != 2 or x.shape != y.shape or x.shape[1] != 3 or len(x) < 3:
        raise ValueError('need at least three matched 3D positions')
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError('invalid position')
    a, b = x - x.mean(axis=0), y - y.mean(axis=0)
    cross = a.T @ b
    if np.linalg.matrix_rank(cross) < 2:
        raise ValueError('degenerate geometry for alignment')
    u, _, vt = np.linalg.svd(cross)
    sign = -1 if np.linalg.det(u @ vt) < 0 else 1
    rot = u @ np.diag([1,1,sign]) @ vt
    moved = a @ rot
    scale = float(np.sum(moved*b)/np.sum(a*a)) if mode=='sim3' else 1.0
    value = float(np.linalg.norm(scale*moved-b) / np.sqrt(len(a)))
    if not np.isfinite([scale,value]).all() or scale <= 0:
        raise ValueError('invalid fit')
    return value,scale


def compare(reference, baseline, candidate, tolerance='0.01', mode='se3'):
    """Compare two exported trajectories against one fixed reference protocol."""
    rt, rp = read_tum(reference)
    def score(path):
        t, p = read_tum(path)
        pairs = match(rt,t,tolerance)
        ids = [i for i,_ in pairs]
        xs, ys = p[[j for _,j in pairs]], rp[ids]
        err, scale = fit(xs,ys,mode)
        other = 'sim3' if mode=='se3' else 'se3'
        alt, alt_scale = fit(xs,ys,other)
        return {'matches':len(pairs),'estimates':len(t),'reference_count':len(rt),
                'matched_times':[[rt[i],t[j]] for i,j in pairs],
                'rmse_m':err, 'scale':scale,
                'sensitivity_only':{'mode':other,'rmse_m':alt,'scale':alt_scale}}
    a, b = score(baseline), score(candidate)
    def normalized(row):
        return [(_time(t),_time(s)) for t,s in row['matched_times']]
    same = normalized(a) == normalized(b)
    return {'status':'comparable' if same else 'review_pairing',
            'protocol':{'mode':mode,'tolerance_seconds':str(tolerance)},
            'baseline':a,'candidate':b,
            'delta_m':b['rmse_m'] - a['rmse_m'] if same else None}
