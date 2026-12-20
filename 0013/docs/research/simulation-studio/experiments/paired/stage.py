"""Produce two self-contained views of the same SI / ENU exercise. No remote assets."""
from pathlib import Path
import shutil
import hashlib
import json

# name, centre, side lengths, base colour
boxes = [
    ('floor', (0,0,-.05), (12,9,.1), (.56,.61,.65)),
    ('back', (2.65,0,1.8), (.10,10,3.6), (.77,.8,.82)),
    ('red', (0,1.75,.65), (.7,.76,1.3), (.83,.09,.04)),
    ('blue', (0,-1.75,.48), (.7,.76,.96), (.05,.22,.85)),
    ('yellow', (.75,.92,.3), (.60,.5,.60), (.9,.58,.04)),
    ('step', (.5,-.88,.18), (.85,.54,.36), (.1,.47,.45)),
]
for i in range(-4,5):
    boxes.append((f'mark{i+4}', (2.579,i*.78,1.91), (.035,.38,.38),
                  (.055,.055,.055) if i%2 else (.95,.95,.95)))
ball = ('ball', (0,0,2.4), (.13,), (.04,.85,.07))
def s(x): return ' '.join(map(str,x))
def write(path):
    spec=dict(id='oc-drop-1', boxes=boxes, ball=ball, kg=.10, gravity=9.81, camera=[-5,0,1.35], fov=1.12, width=640, height=360, step_ms=10, hz=25)
    config=json.dumps(spec,sort_keys=True).encode()
    (path/'scene.json').write_bytes(config)
    w=['''#VRML_SIM R2027a utf8
WorldInfo { basicTimeStep 10 randomSeed 2026 coordinateSystem "ENU" }
Viewpoint { position -5 0 1.35 fieldOfView 1.12 }
Background { skyColor [ 0.62 0.71 0.83 ] }
DirectionalLight { direction 0.4 -0.5 -1 ambientIntensity 0.45 intensity 0.85 castShadows TRUE }
Robot { name "observer" translation -5 0 1.35 supervisor TRUE controller "observe"
 children [ Camera { name "rgb" width 640 height 360 fieldOfView 1.12 near 0.05 far 30 } ] }''']
    g=['''<?xml version="1.0"?>
<sdf version="1.10"><world name="drop">
<gravity>0 0 -9.81</gravity><physics name="step" type="ignored"><max_step_size>0.01</max_step_size><real_time_factor>1</real_time_factor></physics>
<plugin filename="gz-sim-physics-system" name="gz::sim::systems::Physics"/>
<plugin filename="gz-sim-scene-broadcaster-system" name="gz::sim::systems::SceneBroadcaster"/>
<plugin filename="gz-sim-sensors-system" name="gz::sim::systems::Sensors"><render_engine>ogre2</render_engine></plugin>
<scene><ambient>.45 .45 .45 1</ambient><background>.62 .71 .83 1</background><shadows>true</shadows></scene>
<light name="sun" type="directional"><pose>0 0 10 0 0 0</pose><cast_shadows>true</cast_shadows><diffuse>.85 .85 .85 1</diffuse><direction>.4 -.5 -1</direction></light>
<model name="observer"><static>true</static><pose>-5 0 1.35 0 0 0</pose><link name="optical">
<sensor name="study" type="camera"><always_on>true</always_on><update_rate>25</update_rate><topic>/oc/study/rgb</topic>
<camera><horizontal_fov>1.12</horizontal_fov><image><width>640</width><height>360</height><format>R8G8B8</format></image><clip><near>0.05</near><far>30</far></clip></camera></sensor></link></model>''']
    for name,p,d,c in boxes+[ball]:
        b=name=='ball'
        shape='Sphere { radius 0.13 subdivision 3 }' if b else 'Box { size '+s(d)+' }'
        geo='<sphere><radius>.13</radius></sphere>' if b else '<box><size>'+s(d)+'</size></box>'
        physics='physics Physics { density -1 mass 0.1 }' if b else ''
        w.append('Solid { name "'+name+'" translation '+s(p)+' children [ Shape { appearance PBRAppearance { baseColor '+s(c)+' metalness 0 roughness 0.85 } geometry '+shape+' } ] boundingObject '+shape+' '+physics+' }')
        inertial='<inertial><mass>.10</mass><inertia><ixx>.000676</ixx><iyy>.000676</iyy><izz>.000676</izz></inertia></inertial>' if b else ''
        g.append(f'<model name="{name}"><static>{str(not b).lower()}</static><pose>{s(p)} 0 0 0</pose><link name="link">{inertial}<collision name="surface"><geometry>{geo}</geometry></collision><visual name="view"><geometry>{geo}</geometry><material><ambient>{s(c)} 1</ambient><diffuse>{s(c)} 1</diffuse></material></visual></link></model>')
    g.append('</world></sdf>')
    (path/'worlds').mkdir()
    (path/'worlds/drop.wbt').write_text('\n'.join(w)+'\n')
    (path/'drop.sdf').write_text('\n'.join(g)+'\n')
    controller=path/'controllers/observe'
    controller.mkdir(parents=True)
    shutil.copyfile(Path(__file__).with_name('observe.py'),controller/'observe.py')
    return hashlib.sha256(config).hexdigest()
