"""Image measurements only. No claims of physical truth or calibration."""
from pathlib import Path
import math, json, statistics, sys
from PIL import Image

def inspect(directory):
    frames={}
    rows=[json.loads(r) for r in (directory/'observations.jsonl').read_text().splitlines()]
    for path in sorted(directory.glob('rgb-*.png')):
        i=int(path.stem.split('-')[1])
        sec=rows[i]['sim_ns']//1000000
        with Image.open(path) as im:
            assert im.mode=='RGB' and im.size==(640,360)
            pixels=im.load()
            # Narrow centre strip excludes all four coloured blocks.
            ball=[y+.5 for y in range(360) for x in range(299,341)
                  if (lambda r,g,b:g>100 and g>r*1.65 and g>b*1.65)(*pixels[x,y])]
            centres=[round(319.5-j*.78*320/math.tan(.56)/(5+2.579-.0175)) for j in range(-4,5)]
            marks=[statistics.mean(.2126*r+.7152*g+.0722*b for r,g,b in
                (pixels[x,y] for x in range(c-3,c+4) for y in range(139,146))) for c in centres]
            light,dark=statistics.mean(marks[::2]),statistics.mean(marks[1::2])
            frames[sec]={'seq':i,'ball_row':statistics.mean(ball) if ball else None,
                         'ball_pixels':len(ball),'patch_contrast':(light-dark)/(light+dark)}
    return frames

def main(folder):
    g,w=(inspect(folder/('01-'+e)) for e in ('gazebo','webots'))
    common=sorted(g.keys() & w.keys())
    diffs=[abs(g[t]['ball_row']-w[t]['ball_row']) for t in common if g[t]['ball_row'] and w[t]['ball_row']]
    summary=dict(common=len(common),usable=len(diffs),first_ms=common[0],last_ms=common[-1],
                 median_abs_row=statistics.median(diffs),max_abs_row=max(diffs),
                 contrast_gazebo=g[2800]['patch_contrast'],contrast_webots=w[2800]['patch_contrast'])
    print(summary)
    (folder/'optics.json').write_text(json.dumps(dict(summary=summary,gazebo=g,webots=w),indent=2)+'\n')
if __name__=='__main__':main(Path(sys.argv[1]))
