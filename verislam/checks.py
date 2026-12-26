"""Small, inspectable reference cases. Inputs are rebuilt on every audit."""
from math import sqrt
import numpy as np


def cases():
    unit = [[1,0,0],[0,1,0],[0,0,1],[-1,0,0],[0,-1,0],[0,0,-1]]
    def transform(f):
        return [list(f(*point)) for point in unit]
    return {
        'rigid': [
            ('scale', [transform(lambda x,y,z: (1.1*x,1.1*y,1.1*z)),unit], 0.1),
            ('quarter_turn', [transform(lambda x,y,z: (4-y,x-5,z+3)),unit], 0.0),
            # An improper rotation of an isotropic six-point set leaves
            # residual length 2 on one pair after any best proper fit.
            ('reflection', [transform(lambda x,y,z: (-x,y,z)),unit], sqrt(8/6)),
            ('one_axis', [transform(lambda x,y,z: (x,2*y,z)),unit], sqrt(2/6))],
        'center': [
            ('quarter_turn_z', [[0,0,1,1],[1,2,3]], [-2,1,-3]),
            ('negative_quaternion', [[0,0,-3,-3],[1,2,3]], [-2,1,-3]),
            ('half_turn_x', [[1,0,0,0],[1,2,3]], [-1,2,3]),
            ('cycle', [[1,1,1,1],[1,2,3]], [-2,-3,-1])],
        'match': [
            ('no_reuse', [[0.0,0.01],[0.0,0.001,0.01],0.005], [[0,0],[1,2]]),
            ('decimal_boundary', [[1.0],[1.01],0.01], [[0,0]]),
            ('decimal_tie', [[0.1,0.3],[0.2],0.11], [[0,0]]),
            ('outside', [[1.0,2.0],[1.011,2.0],0.01], [[1,1]])],
        'error': [
            ('unequal', [[[0,0,0]]*2,[[0,0,0],[2,0,0]]], sqrt(2)),
            ('three_axes', [[[0,0,0]],[[1,2,2]]], 3.0),
            ('translation', [[[5,4,3],[3,2,1]],[[5,4,3],[3,2,1]]], 0.0),
            ('large_origin', [[[1000000.125,0,0]],[[1000000,0,0]]], 0.125)]}


def audit(task, fn):
    """Call a trusted, already imported function. Exceptions are inconclusive."""
    rows = []
    for name, args, expected in cases()[task]:
        row = dict(case=name, expected=expected)
        try:
            got = np.asarray(fn(*args))
            target = np.asarray(expected)
            if got.dtype.kind not in 'iuf' or not np.isfinite(got).all():
                raise ValueError('expected a finite numeric output')
            ok = got.shape == target.shape
            if task == 'match':
                ok = ok and np.array_equal(got, target)
            else:
                ok = ok and np.allclose(got, target, rtol=1e-9, atol=1e-9)
            value = got.tolist() if got.ndim else round(float(got), 10)
            row.update(status='pass' if ok else 'mismatch', observed=value)
        except Exception as exc:
            row.update(status='inconclusive', error=type(exc).__name__)
        rows.append(row)
    return rows
