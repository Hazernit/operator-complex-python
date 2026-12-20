"""Recompute paired results offline using only the Python 3 standard library."""
from pathlib import Path
from statistics import median
import csv, json, math, sys, hashlib

def require(test, label):
    if not test: raise ValueError(label)

def percentile(seq):
    return sorted(seq)[math.ceil(.95*len(seq))-1]

def read_frames(path, mode, digest, count=110):
    rows=[json.loads(line) for line in path.read_text().splitlines()]
    require(len(rows)==count, 'incomplete')
    for n,r in enumerate(rows):
        require((r['schema'],r['engine'],r['source'])==('oc.study.rgb/1',mode,'simulation'),'source')
        require(r['scene_sha256']==digest and r['rgb']==[640,360], 'scene')
        require(r['seq']==n and len(r['centre'])==3 and all(type(c) is int and 0<=c<=255 for c in r['centre']), 'payload')
        require(all(type(r[k]) is int and r[k]>0 for k in ('sim_ns','rx_ns','x11_ns')), 'clock')
        require(r['rx_ns']<=r['x11_ns'] and (not n or
            (rows[n-1]['rx_ns'] < r['rx_ns'] and rows[n-1]['sim_ns'] < r['sim_ns'])), 'order')
    return rows

def trial(d, expected, count):
    run,mode=d.name.split('-')
    blob=(d/'scene.json').read_bytes()
    require(hashlib.sha256(blob).hexdigest()==expected,'geometry')
    obs=read_frames(d/'observations.jsonl',mode,expected,count)
    proc=json.loads((d/'process.json').read_text())
    require(not proc['timeout'] and proc['exit']==0,'process')
    series=obs[10:]
    a,b=series[0],series[-1]
    wall=(b['rx_ns']-a['rx_ns'])/1e9
    gaps=[(v['rx_ns']-u['rx_ns'])/1e6 for u,v in zip(series,series[1:])]
    delays=[(r['x11_ns']-r['rx_ns'])/1e6 for r in series]
    samples=[r for r in proc['samples'] if a['rx_ns']<r[0]*1e9<b['rx_ns']]
    require(len(samples)>=5 and not any(y[1]<x[1] for x,y in zip(samples,samples[1:])), 'CPU series')
    cpu=(samples[-1][1]-samples[0][1])*100/(samples[-1][0]-samples[0][0])
    gpu=list(csv.reader((d/'gpu.csv').read_text().splitlines()))[1:]
    return dict(pair=int(run),engine=mode,frames=len(obs),first_s=obs[0]['rx_ns']/1e9,
        fps=(len(series)-1)/wall,rtf=(b['sim_ns']-a['sim_ns'])/1e9/wall,
        cpu_pct=cpu,peak_rss_mib=max(r[2] for r in proc['samples']),
        x11_ms=median(delays),p95_x11_ms=percentile(delays),p95_gap_ms=percentile(gaps),
        gaps100=sum(v>100 for v in gaps),gpu_board_pct=median(int(t[1].split()[0]) for t in gpu) if gpu else None,
        vram_board_mib=max(int(t[2].split()[0]) for t in gpu) if gpu else None,
        exit=proc['exit'],sim_long=sum(v['sim_ns']-u['sim_ns']>40000000 for u,v in zip(series,series[1:])))
def main(path,count=110):
    digest=hashlib.sha256(next(path.glob('??-*/scene.json')).read_bytes()).hexdigest()
    rows=[trial(d,digest,count) for d in sorted(path.glob('??-*')) if d.is_dir()]
    with (path/'summary.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=rows[0].keys());writer.writeheader();writer.writerows(rows)
    result={}
    for mode in sorted(set(r['engine'] for r in rows)):
        group=[r for r in rows if r['engine']==mode]
        result[mode]={}
        for field in group[0]:
            if field in ('pair','engine') or group[0][field] is None:continue
            v=[r[field] for r in group]
            result[mode][field]={'min':min(v),'median':median(v),'max':max(v)}
        print(mode,len(group),{k:round(s['median'],4) for k,s in result[mode].items()})
    (path/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main(Path(sys.argv[1]),int(sys.argv[2]) if len(sys.argv)>2 else 110)
