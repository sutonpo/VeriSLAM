"""Recreate README figures with python -m validation.figures PATH (matplotlib 3.8+)."""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import FancyBboxPatch
import numpy as np
from .tum import read_inputs, micros, oracle, read_tum

NAVY, INK, MUTED = '#122841', '#0e2541', '#4b6378'
TEAL, GREEN, CORAL = '#047b72', '#9de8d3', '#c34320'
PALE, SKY = '#eef4f7', '#c8d6df'
plt.rcParams.update({'font.family':'DejaVu Sans', 'text.color':INK, 'font.size':11})


def label(f, x, y, s, size=11, color=INK, bold=False, align='left'):
    f.text(x, y, s, ha=align, va='center', fontsize=size, color=color,
           weight='bold' if bold else 'normal')


def block(f, x, y, w, h, color, rounding=.009):
    f.add_artist(FancyBboxPatch((x,y), w,h, boxstyle=f'round,pad=0,rounding_size={rounding}',
                 facecolor=color, edgecolor='none', transform=f.transFigure, zorder=-1))


def heading(title, note, num):
    f = plt.figure(figsize=(12,5.85), facecolor='white')
    label(f,.045,.926,'VeriSLAM    /    TUM RGB-D     •     freiburg1_desk',11,TEAL,True)
    label(f,.956,.926,num,11,MUTED,True,'right')
    label(f,.043,.815,title,23,INK,True)
    label(f,.045,.73,note,12,MUTED)
    return f


def path_view(out, folder, ts):
    gt, xyz = read_tum(folder/'groundtruth.txt')
    f = heading('Two depth frames expose a timing error',
                'The camera path is measured ground truth. Markers show the reference poses required by the protocol.', '01 / 02')
    ax = f.add_axes([.085,.165,.477,.455])
    xy = xyz[:,:2]
    use = np.diff([micros(t) for t in gt]) < 30000
    segments = np.stack([xy[:-1],xy[1:]],axis=1)[use]
    cmap = LinearSegmentedColormap.from_list('time',['#19365c','#3361b1','#1a91b3','#008778','#79c5a4'])
    lines = LineCollection(segments,cmap=cmap,linewidths=2.7,capstyle='round')
    lines.set_array(np.array([micros(t)-micros(gt[0]) for t in gt[:-1]])[use]/1e6)
    ax.add_collection(lines)
    ax.set(xlim=(-.85,1.91),ylim=(-.53,1.02),aspect='equal',xlabel='X (m)',ylabel='Y (m)')
    ax.set_axisbelow(True)
    ax.grid(color=PALE,linewidth=1.4)
    ax.tick_params(length=0, pad=6, colors=MUTED, labelsize=9)
    for s in ax.spines.values():
        s.set_visible(False)
    cb = f.colorbar(lines,cax=f.add_axes([.09,.062,.234,.014]),orientation='horizontal',ticks=[0,5,10,15,20])
    cb.outline.set_visible(False)
    cb.ax.tick_params(length=0, labelsize=8, colors=MUTED)
    label(f,.342,.069,'Elapsed time (s)',10,MUTED)
    for row,lim,ref,code in [(44,1000,503,'A'),(402,5000,1697,'B')]:
        q = ts['depth'][row]
        assert oracle(gt,[q],lim)==[(ref,0)] and micros(q)-micros(gt[ref])==lim
        if row == 402:
            assert micros(gt[ref+1])-micros(q)==lim
        x,y = xy[ref]
        ax.text(x,y,code,ha='center',va='center',weight='bold',color='white',fontsize=10,
                bbox=dict(boxstyle='circle,pad=.47',fc=CORAL,ec='white',lw=1.8))
    for y,tag,title,line1,line2 in [
        (.38,'A    /    DEPTH ROW 44','At the 1 ms limit','Both matchers rejected a valid pair.','The exact match is pose 503.'),
        (.081,'B    /    DEPTH ROW 402','Two poses, each 5 ms away','Both matchers picked the later pose.','The tie rule selects 1697 over 1698.')]:
        block(f,.595,y,.36,.253,PALE)
        label(f,.618,y+.201,tag,10,CORAL,True)
        label(f,.618,y+.142,title,14,INK,True)
        label(f,.618,y+.087,line1,11,MUTED)
        label(f,.618,y+.041,line2,11,MUTED)
    f.savefig(out/'timing.png',dpi=170)
    plt.close(f)


def counts(out, report):
    trials=report['native']
    cases=[r for group in trials.values() for r in group]
    assert all(r['match_linear']==r['match_sorted'] and not r['match']['disagreements'] for r in cases)
    n=sum(r['queries'] for r in cases)
    err=sum(r['match_linear']['disagreements'] for r in cases)
    f=heading(f'{err} disagreements in {n:,} decisions per original matcher',
              'Each cell counts differences from the integer reference. Both original matchers produced the same counts.', '02 / 02')
    xs=np.linspace(.386,.90,5)
    label(f,.045,.621,'Query → Reference',11,MUTED,True)
    for x,r in zip(xs,trials['groundtruth_rgb']):
        label(f,x,.621,f"{r['tolerance_us']//1000} ms",11,MUTED,True,'center')
    for y,key,title in [(.52,'groundtruth_rgb','RGB → Ground truth'),(.405,'groundtruth_depth','Depth → Ground truth'),(.29,'depth_rgb','RGB → Depth')]:
        label(f,.045,y,title,12,INK,True)
        for x,r in zip(xs,trials[key]):
            v=r['match_linear']['disagreements']
            block(f,x-.057,y-.047,.114,.094,CORAL if v else PALE)
            label(f,x,y,str(v),15,'white' if v else MUTED,True,'center')
    block(f,.044,.045,.913,.14,NAVY)
    label(f,.065,.115,f"Exact matcher     0 / {n:,} disagreements",13,GREEN,True)
    label(f,.932,.115,'One tie recurred at 5, 10 and 20 ms.',11,'white',False,'right')
    f.savefig(out/'decisions.png',dpi=170)
    plt.close(f)


if __name__ == '__main__':
    folder=Path(sys.argv[1])
    root=Path(__file__).resolve().parents[1]
    report=json.loads((root/'results'/'tum_desk.json').read_text())
    streams, hashes=read_inputs(folder)
    if hashes!=report['input_sha256']:
        raise ValueError('Unrecognized TUM inputs')
    out=root/'figures'
    out.mkdir(exist_ok=True)
    path_view(out,folder,streams)
    counts(out,report)
