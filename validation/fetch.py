"""Download only three text files into a new directory, then verify numeric rows."""
import sys
import json
import urllib.request
from pathlib import Path
from .tum import read_inputs

BASE = 'https://huggingface.co/datasets/voviktyl/TUM_RGBD-SLAM/resolve/main/rgbd_dataset_freiburg1_desk/'

def main(folder):
    folder.mkdir(parents=True,exist_ok=False)
    for name in ('groundtruth.txt','rgb.txt','depth.txt'):
        with urllib.request.urlopen(BASE+name,timeout=60) as r:
            data=r.read(500001)
        if len(data)>500000:
            raise ValueError('unexpected file size')
        (folder/name).write_bytes(data)
    _, hashes = read_inputs(folder)
    archive = Path(__file__).resolve().parents[1]/'results'/'tum_desk.json'
    if hashes != json.loads(archive.read_text())['input_sha256']:
        raise ValueError('numeric rows do not match archive, check the source')
    print('All three numeric input hashes agree.')


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('Usage: python -m validation.fetch NEW_DIRECTORY')
    main(Path(sys.argv[1]))
