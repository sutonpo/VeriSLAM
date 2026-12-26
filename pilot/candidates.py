"""First-pass implementations and accompanying checks. See TASKS.md."""
from bisect import bisect_left
from math import dist, sqrt, fsum

import numpy as np


def rigid_svd(x, y):
    a = np.asarray(x, dtype=float)
    b = np.asarray(y, dtype=float)
    a = a - a.mean(axis=0)
    b = b - b.mean(axis=0)
    u, _, vt = np.linalg.svd(a.T @ b)
    if np.linalg.det(u @ vt) < 0:
        u[:, -1] *= -1
    residual = a @ (u @ vt) - b
    return np.sqrt(np.mean(np.sum(residual ** 2, axis=1)))


def rigid_horn(x, y):
    a = np.asarray(x, dtype=float) - np.mean(x, axis=0)
    b = np.asarray(y, dtype=float) - np.mean(y, axis=0)
    s = a.T @ b
    delta = [s[1, 2] - s[2, 1], s[2, 0] - s[0, 2], s[0, 1] - s[1, 0]]
    n = np.zeros((4, 4))
    n[0, 0] = t = np.trace(s)
    n[0, 1:] = n[1:, 0] = delta
    n[1:, 1:] = s + s.T - np.eye(3) * t
    w, i, j, k = np.linalg.eigh(n)[1][:, -1]
    v = np.array([i, j, k])
    turned = a + 2 * np.cross(v, np.cross(v, a) + w * a)
    return np.linalg.norm(turned - b) / sqrt(len(a))


def center_matrix(q, translation):
    x, y, z, w = np.asarray(q, dtype=float) / np.linalg.norm(q)
    r = np.array([
        [1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
        [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
        [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])
    return -r.T @ np.asarray(translation)


def center_vector(q, translation):
    v = np.asarray(q[:3], dtype=float)
    w = float(q[3])
    t = -np.asarray(translation, dtype=float)
    return t + 2 * np.cross(v, np.cross(v, t) - w*t) / (v @ v + w*w)


def match_linear(ref, est, tol):
    unused = set(range(len(ref)))
    result = []
    for j, stamp in enumerate(est):
        if not unused:
            break
        i = min(unused, key=lambda k: (abs(ref[k] - stamp), k))
        if abs(ref[i] - stamp) <= tol:
            unused.remove(i)
            result.append((i, j))
    return result


def match_sorted(ref, est, tol):
    remaining = [(t, i) for i, t in enumerate(ref)]
    result = []
    for j, t in enumerate(est):
        pos = bisect_left(remaining, (t, -1))
        options = [i for i in (pos-1, pos) if 0 <= i < len(remaining)]
        if options:
            k = min(options, key=lambda idx: abs(remaining[idx][0]-t))
            if abs(remaining[k][0] - t) <= tol:
                _, i = remaining.pop(k)
                result.append((i, j))
    return result


def error_vectorized(x, y):
    delta = np.asarray(x, dtype=float) - np.asarray(y, dtype=float)
    return np.sqrt(np.mean(np.sum(delta * delta, axis=1)))


def error_stream(x, y):
    return sqrt(fsum(dist(p, q)**2 for p, q in zip(x, y)) / len(x))


def companion(fn):
    """One small example per implementation, shared by methods on the same task."""
    if fn in (rigid_svd, rigid_horn):
        a = np.array([[0., 0, 0], [1., 0, 0], [0., 1, 0], [0., 0, 1]])
        b = a[:, [1, 2, 0]] + [2, 3, 4]
        np.testing.assert_allclose(fn(a, b), 0, atol=1e-9)
    elif fn in (center_matrix, center_vector):
        np.testing.assert_allclose(fn([0, 0, 0, 2], [1, 2, 3]), [-1, -2, -3])
    elif fn in (match_linear, match_sorted):
        got = fn([0., 1.], [0.01, 0.02, 0.99], 0.05)
        if got != [(0, 0), (1, 2)]:
            raise AssertionError(got)
    elif fn in (error_vectorized, error_stream):
        np.testing.assert_allclose(fn([[0, 0, 0]]*2, [[3, 4, 0], [0, 0, 0]]), sqrt(12.5))
    else:
        raise ValueError(fn)
