"""Secondary check on already filtered RGB and depth streams, not full sequences."""
import argparse
import hashlib
import json
from pathlib import Path
from .tum import scan, micros


def run(root):
    results = {}
    for path in sorted(root.glob('fr*.txt')):
        rows = [line.split() for line in path.read_text().splitlines()
                if line.strip() and not line.startswith('#')]
        rgb = sorted({r[0] for r in rows},key=micros)
        depth = sorted({r[2] for r in rows},key=micros)
        if len(rgb)!=len(rows) or len(depth)!=len(rows):
            raise ValueError('duplicate stamps in '+path.name)
        test = scan(depth,rgb,20000)
        test['timestamps_sha256'] = hashlib.sha256(
            (' '.join(rgb)+'\n'+' '.join(depth)).encode('ascii')).hexdigest()
        results[path.stem]=test
        print(path.stem,len(rgb),test['reference_matches'],
              *(test[k]['disagreements'] for k in ('match_linear','match_sorted','match')),flush=True)
    if not results:
        raise ValueError('no fr*.txt files')
    return results


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--verify',action='store_true')
    args = parser.parse_args()
    data = run(args.directory)
    print('Query count',sum(row['queries'] for row in data.values()))
    if args.output:
        args.output.write_text(json.dumps(data,indent=2)+'\n',encoding='utf8')
    if args.verify:
        archive = Path(__file__).resolve().parents[1]/'results'/'tum_subsets.json'
        if json.loads(archive.read_text())!=data:
            raise SystemExit('Subset hashes or results differ.')
        print('All subsets agree with the archived record.')
