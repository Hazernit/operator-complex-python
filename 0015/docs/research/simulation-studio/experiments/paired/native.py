"""Capture the native windows on the private Xvfb from isolate.sh, outside timed trials."""
import gi,os,re,sys,time,signal,subprocess as sp
from pathlib import Path
from stage import write
gi.require_version("Gdk","3.0")
gi.require_version("GdkX11","3.0")
from gi.repository import Gdk,GdkX11

out=Path(sys.argv[1]).resolve();out.mkdir()
write(out)
# GUI-only camera and passive reader, no separate X11 observer window.
world=out/'worlds/drop.wbt'
(out/'controllers/observe/observe.py').write_text("""from controller import Robot
observer=Robot()
observer.getDevice("rgb").enable(40)
while observer.step(40)!=-1:
    pass
""")
(out/'worlds/.drop.wbproj').write_text('Webots Project File version R2027a\nrenderingDevicePerspectives: observer:rgb;0;0.35;0;0\n')
cfg=out/'gui.config'
cfg.write_text('''<window><width>1180</width><height>760</height><dialog_on_exit>false</dialog_on_exit></window>
<plugin filename="MinimalScene" name="3D View"><gz-gui><title>3D View</title><property type="bool" key="showTitleBar">false</property><property type="string" key="state">docked</property></gz-gui><engine>ogre2</engine><scene>scene</scene><camera_pose>-5.5 0 1.65 0 0.06 0</camera_pose></plugin>
<plugin filename="GzSceneManager" name="GzSceneManager"/>
<plugin filename="InteractiveViewControl" name="InteractiveViewControl"/>
<plugin filename="WorldStats" name="World stats"><gz-gui><property type="string" key="state">floating</property><property type="double" key="width">270</property><property type="double" key="height">132</property><anchors target="3D View"><line own="right" target="right"/><line own="bottom" target="bottom"/></anchors></gz-gui></plugin>''')
for name,cmd in [('webots',[os.environ['WEBOTS_HOME']+'/webots','--batch','--mode=realtime',str(world)]),
 ('gazebo',['bash','-ec','source /opt/ros/jazzy/setup.bash;exec gz sim -r --gui-config "$1" "$2"','test',str(cfg),str(out/'drop.sdf')])]:
    with (out/(name+'.log')).open('w') as log:
        proc=sp.Popen(cmd,cwd=out,stdout=log,stderr=sp.STDOUT,start_new_session=True)
        try:
            time.sleep(8)
            tree=sp.check_output(['xwininfo','-root','-tree'],text=True)
            (out/(name+'.txt')).write_text(tree)
            found=[]
            for line in tree.splitlines():
                m=re.search(r'^\s*(0x[0-9a-f]+) "([^"]+)".*?\s(\d+)x(\d+)\+',line)
                if m and name in line.lower() and int(m[3])>400:
                    found.append((int(m[3])*int(m[4]),int(m[1],16)))
            print(name,found,flush=True)
            if not found:continue
            win=GdkX11.X11Window.foreign_new_for_display(Gdk.Display.get_default(),max(found)[1])
            pix=Gdk.pixbuf_get_from_window(win,0,0,win.get_width(),win.get_height())
            pix.savev(str(out/(name+'.png')),'png',[],[])
        finally:
            if proc.poll() is None:os.killpg(proc.pid,signal.SIGINT)
            try:proc.wait(4)
            except sp.TimeoutExpired:os.killpg(proc.pid,signal.SIGTERM);proc.wait(5)
