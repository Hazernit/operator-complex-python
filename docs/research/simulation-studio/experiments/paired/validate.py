"""Read trusted local trial files offline and check the cross-engine fixture."""
import hashlib
import json
import sys
import tempfile
from pathlib import Path
from analyse import read_frames, require

def main(folder):
    ids=set()
    seen=set()
    log=[]
    for run in sorted(folder.glob('??-*')):
        engine=run.name.split('-',1)[1]
        spec=hashlib.sha256((run/'scene.json').read_bytes()).hexdigest()
        kind='drop.sdf' if engine=='gazebo' else 'worlds/drop.wbt'
        model=hashlib.sha256((run/kind).read_bytes()).hexdigest()
        rows=read_frames(run/'observations.jsonl',engine,spec)
        state=json.loads((run/'process.json').read_text())
        require(state['exit']==0 and not state['timeout'],'exit')
        ids.add(spec)
        seen.add(engine)
        log.append(dict(attempt=run.name,source='simulation',engine=engine,geometry=spec,
                        world=model,events=len(rows),outcome='complete',
                        journal=hashlib.sha256((run/'observations.jsonl').read_bytes()).hexdigest()))
    require(len(ids)==1 and seen=={'gazebo','webots'},'need two engines and one geometry')
    # Negative cases must fail even when the expected count alone looks plausible.
    errors=[]
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'copy.jsonl'
        for label,key,value in [('source','source','mock'),('geometry','scene_sha256','bad'),
            ('sequence','seq',19),('clock','sim_ns',rows[4]['sim_ns']),('cut',None,None)]:
            copy=[r.copy() for r in rows]
            if key:copy[5][key]=value
            else:copy.pop()
            path.write_text(''.join(json.dumps(r)+'\n' for r in copy))
            try:read_frames(path,engine,spec)
            except ValueError:errors.append(label)
            else:raise AssertionError(label)
    print(json.dumps(dict(records=log,rejected=errors),indent=2))
if __name__=='__main__':main(Path(sys.argv[1]))
