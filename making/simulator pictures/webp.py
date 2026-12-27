"""webp.py <folder with the drawn pictures> <deskbuddy/edge/ui/body> <where.json>"""
import json,pathlib,sys
import numpy as np
from PIL import Image
src,dst=map(pathlib.Path,sys.argv[1:3])
for f in src.glob('*_*.png'):
    if not (dst/f'{f.stem}.webp').exists(): Image.open(f).save(dst/f'{f.stem}.webp',quality=84,method=6,alpha_quality=90)
if (src/'glow.png').exists():  # only what the light adds, as a mask that takes any colour
    a,b=[np.asarray(Image.open(src/n).convert('RGBA')).astype(float) for n in('glow.png','0_8.png')]
    d=np.clip((a-b)[...,:3].max(axis=2)-5,0,None); m=np.clip(d/np.percentile(d[d>20],90),0,1)**.8
    out=np.full(a.shape,255,np.uint8); out[...,3]=(m*255).astype(np.uint8); Image.fromarray(out,'RGBA').save(dst/'glow.webp',quality=88,method=6)
    Image.open(src/'shadow.png').save(dst/'shadow.webp',quality=84,method=6)
w=json.load(open(sys.argv[3])); (dst.parent/'where.js').write_text('// Where the four corners of the glass are in each picture of body/, by pan and tilt.\nexport const WHERE = '+json.dumps(w,separators=(',',':'))+';\n',newline='\n')
print(len(w),'angles',len(list(dst.glob('*_*.webp'))),'pictures',sum(f.stat().st_size for f in dst.glob('*.webp'))//1000,'kB')
