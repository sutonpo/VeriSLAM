"""Command line for trusted local checks and data-only trajectory comparisons."""
import argparse
import json
import sys
from pathlib import Path
import numpy as np
from .core import compare
from .checks import audit


def main():
    parser = argparse.ArgumentParser(prog='python -m verislam')
    sub = parser.add_subparsers(dest='command',required=True)
    c = sub.add_parser('compare',help='compare TUM exports under a shared protocol')
    for name in ['reference','baseline','candidate']:
        c.add_argument(name,type=Path)
    c.add_argument('--mode',choices=['se3','sim3'],default='se3')
    c.add_argument('--tolerance',default='0.01',help='seconds, inclusive')
    c.add_argument('--max-increase',type=float,help='fail if RMSE increase exceeds this many metres')
    a = sub.add_parser('audit',help='execute a trusted Python module:function against known answers')
    a.add_argument('task',choices=['rigid','center','match','error'])
    a.add_argument('target',help='importable module:function (this runs Python code)')
    args = parser.parse_args()
    try:
        if args.command == 'audit':
            from importlib import import_module
            mod, attr = args.target.split(':')
            fn = getattr(import_module(mod),attr)
            if not callable(fn):
                raise ValueError('expected callable')
            rows = audit(args.task, fn)
            states = {r['status'] for r in rows}
            status = 'inconclusive' if 'inconclusive' in states else (
                'mismatch' if 'mismatch' in states else 'pass')
            data = dict(status=status,task=args.task,target=args.target,probes=rows)
        else:
            limit = args.max_increase
            if limit is not None and (limit < 0 or not np.isfinite(limit)):
                raise ValueError('need a finite nonnegative limit')
            data = compare(args.reference,args.baseline,args.candidate,args.tolerance,args.mode)
            data['max_increase_m'] = limit
            if limit is not None and data['delta_m'] is not None and data['delta_m'] > limit + 1e-12:
                data['status'] = 'regression'
        print(json.dumps(data,indent=2,allow_nan=False))
        return {'pass':0,'comparable':0,'inconclusive':2}.get(data['status'],1)
    except (ValueError, OSError, ImportError, AttributeError, np.linalg.LinAlgError) as exc:
        print(json.dumps({'status':'inconclusive','reason':str(exc)}))
        return 2


if __name__ == '__main__':
    sys.exit(main())
