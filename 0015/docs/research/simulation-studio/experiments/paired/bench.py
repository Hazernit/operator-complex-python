"""Single-host study. Use isolate.sh in a private Linux namespace."""
import argparse, json, os, psutil, shutil, signal, subprocess as sp, time, uuid
from pathlib import Path
from stage import write

here=Path(__file__).parent.resolve()
parser=argparse.ArgumentParser()
parser.add_argument('out',type=Path)
parser.add_argument('--pairs',type=int,default=10)
parser.add_argument('--frames',type=int,default=110)
parser.add_argument('--only',choices=['webots','gazebo'])
parser.add_argument('--zero-contact',action='store_true')
parser.add_argument('--unshadowed',action='store_true')
parser.add_argument('--video',action='store_true')
parser.add_argument('--egl',action='store_true')
args=parser.parse_args()
out=args.out.resolve()
out.mkdir(parents=True)
webots=Path(os.environ['WEBOTS_HOME'])/'webots'
if args.egl and args.only!='gazebo': parser.error('EGL is for the separate Gazebo control only')

sp.run(['gcc','-fPIC','-shared','-O2',str(here/'view.c'),'-lX11','-o',str(out/'view.so')],check=True)
sp.run([str(webots),'--sysinfo'],stdout=(out/'webots-system.txt').open('w'),stderr=sp.STDOUT,timeout=20)
def trial(index,mode):
    d=out/f'{index:02}-{mode}';d.mkdir()
    sha=write(d)
    env=dict(os.environ,OC_MODE=mode,OC_VIEW=str(out/'view.so'),OC_OUT=str(d),OC_N=str(args.frames),
             OC_VIDEO=str(int(args.video)),OC_SCENE=sha,GZ_PARTITION='oc-b-'+uuid.uuid4().hex)
    if args.unshadowed:
        sdf=d/'drop.sdf'
        sdf.write_text(sdf.read_text().replace('<shadows>true', '<shadows>false').replace('<cast_shadows>true','<cast_shadows>false'))
        wbt=d/'worlds/drop.wbt'
        wbt.write_text(wbt.read_text().replace('castShadows TRUE','castShadows FALSE'))
    if args.zero_contact:
        sdf=d/'drop.sdf'
        sdf.write_text(sdf.read_text().replace('<physics name="step"', '<physics name="time_step"').replace(
            '</geometry></collision>', '</geometry><surface><bounce><restitution_coefficient>0</restitution_coefficient><threshold>0.01</threshold></bounce></surface></collision>'))
        wbt=d/'worlds/drop.wbt'
        wbt.write_text(wbt.read_text().replace('basicTimeStep 10', 'basicTimeStep 10 contactProperties [ ContactProperties { bounce 0 bounceVelocity 0.01 bumpSound "" rollSound "" slideSound "" } ]'))
    if args.egl:env['OC_EGL']='1'
    if mode=='gazebo':
        cmd=['bash','-ec','source /opt/ros/jazzy/setup.bash; exec /usr/bin/python3 "$1"','test',str(here/'observe.py')]
    else:
        flags= ['--no-rendering','--minimize']
        cmd=[str(webots),'--batch','--mode=realtime','--stdout','--stderr',*flags,str(d/'worlds/drop.wbt')]
    samples=[];timeout=False
    with (d/'run.log').open('w') as log, (d/'gpu.csv').open('w') as gpu:
        nm=shutil.which('nvidia-smi')
        probe=sp.Popen([nm,'--query-gpu=timestamp,utilization.gpu,memory.used,power.draw','--format=csv','-lms','300'],stdout=gpu,stderr=sp.STDOUT) if nm else None
        try:
            t0=time.monotonic_ns();env['OC_T0']=str(t0)
            p=sp.Popen(cmd,cwd=d,env=env,stdout=log,stderr=sp.STDOUT,start_new_session=True)
            root=psutil.Process(p.pid)
            while p.poll() is None:
                elapsed=(time.monotonic_ns()-t0)/1e9
                try:
                    group=[root]+root.children(recursive=True)
                    cpu=[j.cpu_times() for j in group]
                    samples.append([elapsed,sum(z.user+z.system for z in cpu),sum(j.memory_info().rss for j in group)/2**20])
                except psutil.Error:pass
                if elapsed>40:
                    timeout=True
                    os.killpg(p.pid,signal.SIGTERM)
                    try:p.wait(4)
                    except sp.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
                    break
                time.sleep(.05)
        finally:
            if probe:probe.terminate();probe.wait()
    dur=(time.monotonic_ns()-t0)/1e9
    (d/'process.json').write_text(json.dumps(dict(samples=samples,exit=p.returncode,timeout=timeout,duration=dur)))
    if mode=='gazebo':
        logs=list(Path.home().rglob('ogre2.log'))
        if logs:
            lines=max(logs,key=lambda f:f.stat().st_mtime).read_text(errors='replace').splitlines()
            (d/'renderer.txt').write_text('\n'.join(x for x in lines if any(v in x for v in ['GL_RENDERER','GL_VERSION','GL_VENDOR'])))
    print(d.name,p.returncode,round(dur,3),flush=True)
    if p.returncode or not (d/'observations.jsonl').exists():raise RuntimeError('Inspect run.log')
for k in range(1,args.pairs+1):
    for engine in ([args.only] if args.only else (['webots','gazebo'] if k%2 else ['gazebo','webots'])):
        trial(k,engine)
