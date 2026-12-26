"""Optional blind local Ollama adjudication. Never execute model-generated code."""
import argparse
import json
import random
import urllib.error
import urllib.request
from pathlib import Path
from .tum import read_inputs, micros, oracle

BASE = 'http://127.0.0.1:11434/api/'
SCHEMA = {'type':'object', 'properties':{'index':{'type':'integer','enum':[-1,0,1,2,3]}},
          'required':['index'],'additionalProperties':False}


def trials(folder):
    streams, hashes = read_inputs(folder)
    saved = json.loads((Path(__file__).resolve().parents[1]/'results'/'tum_desk.json').read_text())
    if hashes != saved['input_sha256']:
        raise ValueError('Use the recorded fr1_desk inputs')
    gt = streams['groundtruth']
    # Two diagnostic frames selected after round 2 plus ten fixed control frames.
    ids = [44,402,0,59,118,177,236,295,354,413,472,531]
    batch = []
    for pos,j in enumerate(ids):
        query = streams['depth'][j]
        limit = [1000,5000,2000,1000,5000,2000,1000,5000,1000,2000,5000,2000][pos]
        ref = sorted(sorted(gt,key=lambda t: abs(micros(t)-micros(query)))[:4])
        expected = oracle(ref,[query],limit)
        prompt = ('Apply this protocol to a single observation. Treat timestamps as exact decimal '
                  'seconds. Choose the closest reference within the inclusive time limit. '
                  'On ties use the earlier timestamp. Respond only with JSON containing index, '
                  'the zero-based position in the reference list or -1 for no match. '
                  'References: '+json.dumps(ref)+'. Query: '+query+
                  '. Limit in microseconds: '+str(limit)+'.')
        batch.append(dict(depth_row=j, prompt=prompt, expected=expected[0][0] if expected else -1))
    random.Random(719).shuffle(batch)
    return batch


def request(endpoint,payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(BASE+endpoint,data=data,headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=180) as r:
        return json.load(r)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--model',required=True,help='exact local Qwen tag, including version')
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if 'qwen' not in a.model.lower() or 'cloud' in a.model.lower():
        p.error('choose an installed local Qwen tag')
    cases = trials(a.folder)
    installed = {m['name']:m for m in request('tags')['models']}
    if a.model not in installed or installed[a.model].get('remote_host'):
        p.error('specified local model unavailable')
    a.output.parent.mkdir(exist_ok=True,parents=True)
    records = []
    with a.output.open('x',encoding='utf8') as f:
        for case in cases:
            payload = dict(model=a.model,stream=False,format=SCHEMA,
                           options=dict(temperature=0,seed=719),
                           messages=[dict(role='user',content=case['prompt'])])
            answer = request('chat',payload)['message']['content']
            try:
                pred = json.loads(answer)['index']
                if type(pred) is not int or pred not in (-1,0,1,2,3):
                    pred = None
            except (ValueError,KeyError,TypeError):
                pred = None
            row = dict(**case,model=a.model,digest=installed[a.model]['digest'],
                       raw=answer,prediction=pred,correct=pred==case['expected'])
            f.write(json.dumps(row)+'\n')
            f.flush()
            records.append(row)
    for label, diagnostic in [('targeted',True),('controls',False)]:
        subset = [r for r in records if (r['depth_row'] in (44,402))==diagnostic]
        print(label,sum(r['correct'] for r in subset),'/',len(subset))


if __name__=='__main__':
    try:
        main()
    except urllib.error.URLError as exc:
        raise SystemExit('Local Ollama request failed. No score for an incomplete run. '+str(exc.reason))
