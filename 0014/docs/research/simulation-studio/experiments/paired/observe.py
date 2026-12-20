"""Same PC, same monotonic clock. Writes only the compact observation stream and images."""
import os, json, ctypes as C, time, signal, subprocess as sp
from pathlib import Path
from PIL import Image

out=Path(os.environ['OC_OUT'])
mode=os.environ['OC_MODE']
start=int(os.environ['OC_T0'])
count=int(os.environ['OC_N'])
view=C.CDLL(os.environ['OC_VIEW'])
if view.start_view(): raise RuntimeError('X11 24-bit screen required')
view.present.argtypes=[C.c_char_p,C.c_int]
times=time.monotonic_ns
images=[]
data=[]
journal=(out/'observations.jsonl').open('w',buffering=1)
def emit(t,pixels,received):
    n=len(data)
    if n>=count: return
    if mode=='webots':
        rgb=Image.frombytes('RGB',(640,360),pixels,'raw','BGRX')
    else:
        rgb=Image.frombytes('RGB',(640,360),pixels)
    rendered=view.present(rgb.tobytes('raw','BGRX'),n)
    confirmed=times()
    if rendered!=1: raise RuntimeError('X11 marker absent')
    if n==0 or n==min(count-1,70) or (os.getenv('OC_VIDEO')=='1' and n<100):
        images.append((n,rgb))
    rec={'schema':'oc.study.rgb/1','source':'simulation','engine':mode,'scene_sha256':os.environ['OC_SCENE'],
         'seq':n,'sim_ns':round(t*1e9),'rx_ns':received-start,'x11_ns':confirmed-start,
         'rgb':[640,360],'centre':list(rgb.getpixel((320,180)))}
    journal.write(json.dumps(rec,separators=(',',':'))+'\n')
    data.append(rec)
def save():
    journal.close()
    for n,rgb in images:
        rgb.save(out/f'rgb-{n:03}.png')
    if len(data)!=count: raise RuntimeError('incomplete RGB series')
if mode=='webots':
    from controller import Supervisor
    ctl=Supervisor()
    cam=ctl.getDevice('rgb')
    cam.enable(40)
    while len(data)<count and ctl.step(40)!=-1:
        pixels=cam.getImage()
        rx=times()
        if pixels: emit(ctl.getTime(),pixels,rx)
    save()
    ctl.simulationQuit(0)
    ctl.step(10)
else:
    from gz.transport13 import Node
    from gz.msgs10.image_pb2 import Image as Message
    node=Node()
    def callback(msg):
        rx=times()
        if msg.width==640 and msg.height==360:
            emit(msg.header.stamp.sec+msg.header.stamp.nsec/1e9,msg.data,rx)
    if not node.subscribe(Message,'/oc/study/rgb',callback): raise RuntimeError('subscriber')
    flags=['--headless-rendering'] if os.getenv('OC_EGL') else []
    if flags:
        del os.environ['DISPLAY']
        os.environ['__EGL_VENDOR_LIBRARY_FILENAMES']='/usr/share/glvnd/egl_vendor.d/10_nvidia.json'
    p=sp.Popen(['gz','sim','-s','-r','-v','3','--seed','2026',*flags,str(out/'drop.sdf')])
    try:
        while p.poll() is None and len(data)<count and (times()-start)<30e9: time.sleep(.015)
    finally:
        if p.poll() is None: p.send_signal(signal.SIGINT)
        p.wait(8)
        node.unsubscribe('/oc/study/rgb')
    save()
    if p.returncode: raise RuntimeError(f'Gazebo exit {p.returncode}')
