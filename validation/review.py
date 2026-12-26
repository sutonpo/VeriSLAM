"""Run the frozen 12-item local Qwen review and package its first responses."""
import argparse
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import platform
import subprocess
from time import monotonic
import urllib.request
from zipfile import ZipFile, ZIP_DEFLATED

import numpy as np
from . import qwen, tum


ROOT = Path(__file__).resolve().parents[1]
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def ask(endpoint, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(qwen.BASE + endpoint, data=data,
                                 headers={'Content-Type': 'application/json'})
    with OPENER.open(req, timeout=900) as response:
        return json.load(response)


def select_model(requested):
    models = [m for m in ask('tags')['models'] if not m.get('remote_host')
              and not m.get('remote_model') and 'cloud' not in m['name'].lower()
              and 'qwen' in m['name'].lower() and m.get('digest')]
    for name in ([requested] if requested else ['qwen38-codex:latest', 'qwen3.8:27b-q4_K_M']):
        for model in models:
            if model['name'] == name:
                return model
    if not requested and len(models) == 1:
        return models[0]
    raise SystemExit('Specify --model with one exact installed local tag. Candidates: '
                     + str([m['name'] for m in models]))


def decimal_check(prompt):
    """Check the answer from just the question, without the oracle or matcher."""
    refs, suffix = prompt.split('References: ')[1].split('. Query: ')
    query, limit = suffix.split('. Limit in microseconds: ')
    times = [Decimal(token) for token in json.loads(refs)]
    nearest = min(range(len(times)), key=lambda i: (abs(times[i]-Decimal(query)), times[i]))
    return nearest if abs(times[nearest]-Decimal(query))*1000000 <= int(limit[:-1]) else -1


def prediction(raw):
    try:
        obj = json.loads(raw)
    except (TypeError, ValueError):
        return None
    if type(obj) is dict and set(obj) == {'index'}:
        n = obj['index']
        if type(n) is int and n in (-1, 0, 1, 2, 3):
            return n
    return None


def score(cases, rows):
    if len(cases) != 12 or len(rows) != 12 or len({c['depth_row'] for c in cases}) != 12:
        raise ValueError('Incomplete or duplicated review')
    groups = {k: dict(correct=0, total=0, invalid=0) for k in ('targeted','controls')}
    for case, row in zip(cases, rows):
        want = decimal_check(case['prompt'])
        got = prediction(row['raw'])
        if (any(row[k] != case[k] for k in case) or want != case['expected']
                or row['prediction'] != got or row['correct'] != (got == want)):
            raise ValueError('Reference, prompt or response mismatch')
        group = groups['targeted' if case['depth_row'] in (44,402) else 'controls']
        group['correct'] += int(got == want)
        group['total'] += 1
        group['invalid'] += int(got is None)
    if groups['targeted']['total'] != 2:
        raise ValueError('Unexpected case selection')
    return groups


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()


def utc():
    return datetime.now(timezone.utc).isoformat()


def main(folder, requested):
    if git('status', '--porcelain', '--untracked-files=normal'):
        raise SystemExit('Use an unmodified checkout. Keep inputs and outputs under local/.')
    commit = git('rev-parse', 'HEAD')
    model = select_model(requested)
    name, digest = model['name'], model['digest']
    print('Using', name, digest, flush=True)
    version = ask('version')['version']
    replay = tum.run(folder)
    if replay != json.loads((ROOT/'results'/'tum_desk.json').read_text()):
        raise ValueError('TUM replay differs from the archived report')
    cases = qwen.trials(folder)
    if any(decimal_check(c['prompt']) != c['expected'] for c in cases):
        raise ValueError('Inconsistent independent reference')
    work = ROOT/'local'/'qwen-review'
    work.mkdir(parents=True, exist_ok=False)
    rawfile = work/'responses.jsonl'
    started = utc()
    options = dict(seed=719, temperature=0)
    with rawfile.open('x', encoding='utf-8') as f:
        for i, case in enumerate(cases, 1):
            t0 = monotonic()
            reply = ask('chat', dict(model=name, stream=False, format=qwen.SCHEMA,
                                     options=options, messages=[dict(role='user',content=case['prompt'])]))
            if (reply.get('done') is not True or reply.get('model') != name
                    or reply.get('done_reason') not in (None,'stop')):
                raise ValueError('Incomplete response or unexpected model. No final report.')
            raw = reply['message']['content']
            pred = prediction(raw)
            row = dict(**case, raw=raw, prediction=pred, correct=pred == case['expected'],
                       model=name, digest=digest, seconds=round(monotonic()-t0,3))
            f.write(json.dumps(row)+'\n')
            f.flush()
            print(f'{i}/12 recorded', flush=True)
    if select_model(name)['digest'] != digest or git('rev-parse','HEAD') != commit or git('status','--porcelain'):
        raise ValueError('Model or checkout changed during review')
    rows = [json.loads(s) for s in rawfile.read_text(encoding='utf-8').splitlines()]
    report = dict(protocol='VeriSLAM single-observation review v1', git_commit=commit,
                  model=name, digest=digest, ollama=version, options=options,
                  started_utc=started, finished_utc=utc(), python=platform.python_version(),
                  os=platform.system(), numpy=np.__version__, groups=score(cases,rows),
                  decimal_crosscheck=True, tum_replay_verified=True, input_sha256=replay['input_sha256'],
                  responses_sha256=sha256(rawfile.read_bytes()).hexdigest(),
                  scope='Two selected timing cases and ten controls. No code generation or SLAM inference.')
    summary = work/'summary.json'
    summary.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    path = work/'VeriSLAM_Qwen.zip'
    with ZipFile(path,'x',compression=ZIP_DEFLATED) as z:
        z.write(summary,summary.name)
        z.write(rawfile,rawfile.name)
        z.writestr('tum_replay.json',json.dumps(replay,indent=2)+'\n')
    with ZipFile(path) as z:
        if z.testzip() is not None:
            raise ValueError('Invalid ZIP')
    print(json.dumps(report,indent=2))
    print('ZIP:', path)
    print('SHA256:',sha256(path.read_bytes()).hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--model',help='Exact local Qwen tag including version')
    args = parser.parse_args()
    main(args.folder,args.model)
