"""shape.py <pictures> <asm> <shape.js>: the head's outside as a light mesh, in millimetres from the tilt axis."""
import sys,json,math; dst=sys.argv[3]; sys.argv=['x',*sys.argv[1:3],'layers']
import numpy as np
src=open('layers.py',encoding='utf8').read(); exec(compile(src[:src.index("if __name__=='__main__':")],'layers','exec'))
from scipy.spatial import ConvexHull
v=stl('shell').reshape(-1,3,3); n=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0]); ar=np.linalg.norm(n,axis=1); n/=ar[:,None]+1e-12
a=v.reshape(-1,3); print('shell from',(a.min(0)/K).round(2),'to',(a.max(0)/K).round(2))
h=ConvexHull(a); eq=h.equations; rng=np.random.default_rng(1)       # points of the skin itself: they lie on the hull
idx=rng.choice(len(v),60000,p=ar/ar.sum()); w=rng.random((60000,2)); s=np.sqrt(w[:,:1]); Q_=(1-s)*v[idx,0]+s*(1-w[:,1:])*v[idx,1]+s*w[:,1:]*v[idx,2]; N=n[idx]
on=(Q_@eq[:,:3].T+eq[:,3]).max(1)>-.004; Q_,N=Q_[on],N[on]; front=a[:,1].min(); m=Q_[:,1]>front+.02; Q_,N=Q_[m],N[m]
hx,hz,cr=a[:,0].max(),a[:,2].max(),.122; ring=np.array([(sx*(hx-cr)+cr*math.cos(rad(g)),front,sz*(hz-cr)+cr*math.sin(rad(g))) for sx,sz,g0 in((1,1,0),(-1,1,90),(-1,-1,180),(1,-1,270)) for g in range(g0,g0+91,15)])
extra=[]
for i in range(len(ring)):                                            # the four straight edges get points of their own
    p,q=ring[i],ring[(i+1)%len(ring)]; k=int(np.linalg.norm(q-p)/.13); extra+=[p+(q-p)*j/k for j in range(1,k)]
pts=np.r_[ring,extra]; d=np.min(np.linalg.norm(Q_[:,None]-pts[None],axis=2),1); keep=[]
while len(keep)<430: i=int(d.argmax()); keep.append(i); d=np.minimum(d,np.linalg.norm(Q_-Q_[i],axis=1))
back=Q_[keep]+N[keep]*.007; pts=np.r_[pts,back]; hull=ConvexHull(pts); F=hull.simplices.copy(); e=hull.equations
for i,f in enumerate(F):
    if np.dot(np.cross(pts[f[1]]-pts[f[0]],pts[f[2]]-pts[f[0]]),e[i,:3])<0: F[i]=f[[0,2,1]]
F=F[~((pts[F][:,:,1]<front+.002).all(1))]; used=np.unique(F); F=np.searchsorted(used,F); pts=pts[used]
print(len(pts),'points',len(F),'faces; ring points',len(ring)+len(extra),'gap to the next point, most',round(d.max()/K,1),'mm')
open(dst,'w',encoding='utf8',newline='\n').write('// The outside of the head as a light mesh: points in tenths of a millimetre from the axis it nods on, and the corners of each face.\n// Made from the 3D model. FRONT is the outline of the front: half the width, half the height, its corner and how far forward it is.\nexport const FRONT = '+json.dumps([round(x/K,2) for x in(hx,hz,cr,front)])+';\nexport const POINTS = '+json.dumps((pts/K*10).round().astype(int).ravel().tolist(),separators=(',',':'))+';\nexport const FACES = '+json.dumps(F.ravel().tolist(),separators=(',',':'))+';\n')
