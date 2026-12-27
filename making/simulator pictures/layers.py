"""layers.py <pictures folder> <asm folder> <out folder>  cuts every picture of the robot into its head and what is behind it.
The head's outline comes from the 3D model through the same camera. What the head hides is taken from the nearest angle where it can be seen."""
import json,math,pathlib,sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
from scipy import ndimage
W,H,K,Q=950,800,.01,3
src,asm,out=map(pathlib.Path,sys.argv[1:4]); PANS=range(-60,61,5); TILTS=range(-16,33,8)
T=np.array((0,-.12,.762)); rad=math.radians
def rx(a): c,s=math.cos(a),math.sin(a); return np.array(((1,0,0),(0,c,-s),(0,s,c)))
def rz(a): c,s=math.cos(a),math.sin(a); return np.array(((c,-s,0),(s,c,0),(0,0,1)))
el,ds,hg=rad(8),9.0,.585; EYE=np.array((0,-ds*math.cos(el),hg+ds*math.sin(el))); f=np.array((0,0,hg))-EYE; f/=np.linalg.norm(f); r=np.array((1.,0,0)); u=np.cross(r,f)
def project(v,p,t):
    v=(v@rx(-rad(t)).T+T)@rz(rad(p)).T-EYE; z=v@f; k=100/(100*1.55/9.0)*H
    return np.stack((W/2+v@r/z*k,H/2-v@u/z*k),1)
def stl(n):
    b=(asm/'stl'/f'{n}.stl').read_bytes(); c=int.from_bytes(b[80:84],'little'); a=np.frombuffer(b,np.dtype([('n','<f4',3),('v','<f4',(3,3)),('a','<u2')]),c,84); return a['v'].reshape(-1,3).astype(float)*K-T
ONLY='shell,face,display,body,floor,glow,skin,cap,neck,cover,frame_,yoke,feet,switch,tilt_servo,lid'.split(',')
names=[b['name'] for b in json.load(open(asm/'bodies.json'))['bodies'] if b['moves_with']=='head' and any(b['name'].startswith(o) for o in ONLY)]
def film():
    hx,hz,cr=.700,.4355,.108; return np.array([(sx*(hx-cr)+cr*math.cos(rad(g)),-.3656+.12,sz*(hz-cr)+cr*math.sin(rad(g))) for sx,sz,g0 in((1,1,0),(-1,1,90),(-1,-1,180),(1,-1,270)) for g in range(g0,g0+91,5)])
def mask(a):
    p,t=a; im=Image.new('L',(W*Q,H*Q)); d=ImageDraw.Draw(im)
    for tri in np.round(project(V,p,t)*Q,1).reshape(-1,6).tolist(): d.polygon(tri,fill=255)
    d.polygon((project(film(),p,t)*Q).ravel().tolist(),fill=255)
    return np.asarray(im.resize((W,H),Image.BOX))
V=np.concatenate([stl(n) for n in names if n in('shell','face','display','yoke') or n.startswith('frame_')]) if __name__=='__mp_main__' or __name__=='__main__' else None
def cut(a):
    p,t=a; M=np.load(out/'_masks.npy',mmap_mode='r'); im=np.asarray(Image.open(src/f'{p}_{t}.png').convert('RGBA')); m=M[key[a]]
    hd=im.copy(); hd[...,3]=np.minimum(im[...,3],m); hd[hd[...,3]==0]=0; Image.fromarray(hd,'RGBA').save(out/f'{p}_{t}.webp',quality=86,method=6,alpha_quality=92)
    hole=ndimage.binary_dilation(m>0,iterations=3); b=im.copy(); left=hole.copy()
    for q in sorted((x for x in key if x!=a),key=lambda x:abs(x[0]-p)/5*3+abs(x[1]-t)/8)[:90]:
        if not left.any(): break
        see=left&~ndimage.binary_dilation(M[key[q]]>0,iterations=3)
        if see.any(): b[see]=np.asarray(Image.open(src/f'{q[0]}_{q[1]}.png').convert('RGBA'))[see]; left&=~see
    if left.any():
        far,(iy,ix)=ndimage.distance_transform_edt(left,return_indices=True); near=left&(far<14); b[near]=b[iy[near],ix[near]]; b[left&~near]=0
    b[b[...,3]==0]=0; Image.fromarray(b[TOP:],'RGBA').save(out/f'under_{p}_{t}.webp',quality=82,method=6,alpha_quality=88)
    return int(left.sum())
key={a:i for i,a in enumerate((p,t) for t in TILTS for p in PANS)}; TOP=400
if __name__=='__main__':
    print(names,len(V)//3,'triangles'); w=json.load(open(src/'where.json')); c=np.array([(x,-.3656+.12,z) for x,z in((-.6048,.3402),(.6048,.3402),(.6048,-.3402),(-.6048,-.3402))])
    print('largest difference to Blender\'s own corners, picture points:',max(abs(project(c,p,t)-np.array(w[f'{p},{t}'])).max() for p,t in key).round(3))
    out.mkdir(exist_ok=True)
    with ProcessPoolExecutor(8) as ex:
        np.save(out/'_masks.npy',np.stack(list(ex.map(mask,key,chunksize=4)))); l=list(ex.map(cut,key,chunksize=4))
    (out/'_masks.npy').unlink(); f=list(out.glob('*.webp')); print(len(f),'files',sum(x.stat().st_size for x in f)//1000,'kB, points never seen, most',max(l))
