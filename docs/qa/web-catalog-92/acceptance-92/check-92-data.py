"""Recompute #92 medians and p95 from both browser runs."""
import json
from statistics import median
import math
import sys
import hashlib
from pathlib import Path


def digest(path):
    hash_ = hashlib.sha256()
    for name in sorted([path/'index.html', *list((path/'assets').iterdir())]):
        hash_.update(('/'+name.relative_to(path).as_posix()).encode())
        hash_.update(name.read_bytes())
    return hash_.hexdigest()


def check_stats(group, rows):
    for key in ('catalogReadyMs','firstReportMs','selectMs','chartMs'):
        values = sorted(r[key] for r in rows)
        assert all(math.isfinite(x) and x >= 0 for x in values)
        assert median(values) == group['stats'][key]['median']
        assert values[math.ceil(.95*len(rows))-1] == group['stats'][key]['p95']


hashes = [digest(Path(dir_)/'dist') for dir_ in sys.argv[1:3]]
deltas = []
for arg in sys.argv[3:]:
    doc = json.loads(Path(arg).read_text())
    assert doc['distHashes']==hashes
    assert (doc['warmups'],doc['measurements'],doc['seriesCount']) == (2,15,6)
    assert len(doc['summary'])==4 and len(doc['series'])==24
    print(Path(arg).name, 'identical dist hashes, 24 series')
    for series in doc['series']:
        assert len(series['samples'])==15
        check_stats(series,series['samples'])
    for summary in doc['summary']:
        groups = [s for s in doc['series'] if (s['size'],s['index']) == (summary['size'],summary['index'])]
        assert [s['round'] for s in groups] == list(range(6))
        rows = [r for s in groups for r in s['samples']]
        assert len(rows)==90
        check_stats(summary, rows)
        print(summary['size'],summary['index'],{k: (round(v['median'],2),round(v['p95'],2)) for k,v in summary['stats'].items()})
    for i in range(6):
        group = [s for s in doc['series'] if s['size']==1000 and s['round']==i]
        assert [s['index'] for s in group]==([1,0] if i%2 else [0,1])
        before,after = sorted(group,key=lambda s:s['index'])
        deltas.append(round(after['stats']['catalogReadyMs']['median']-before['stats']['catalogReadyMs']['median'],2))
print('paired 1000-record median deltas (ms):', deltas)
print('faster after:',sum(d<0 for d in deltas),'of',len(deltas))
