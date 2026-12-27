import sys,json,math; sys.argv=['x',sys.argv[1]+'/prod/pics/turn',sys.argv[1]+'/prod/pics/asm2','layers']
import numpy as np
src=open('layers.py',encoding='utf8').read(); exec(compile(src[:src.index("if __name__=='__main__':")],'layers','exec'))
from scipy.spatial import cKDTree
v=stl('shell').reshape(-1,3,3); n=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0]); ar=np.linalg.norm(n,axis=1); n/=ar[:,None]+1e-12; c=v.mean(1)
mid=np.array((0,.15,0)); out_=((c-mid)*n).sum(1)>0; hull=(np.abs(c[:,0])>.68)|(np.abs(c[:,2])>.42)|(c[:,1]>.2)
rng=np.random.default_rng(1); ok=out_&hull; idx=rng.choice(np.where(ok)[0],6000,p=ar[ok]/ar[ok].sum()); w=rng.random((6000,2)); s=np.sqrt(w[:,:1]); P=(1-s)*v[idx,0]+s*(1-w[:,1:])*v[idx,1]+s*w[:,1:]*v[idx,2]; N=n[idx]
keep=[0]                                                   # spread points evenly
d=np.linalg.norm(P-P[0],axis=1)
while len(keep)<140: i=int(d.argmax()); keep.append(i); d=np.minimum(d,np.linalg.norm(P-P[i],axis=1))
G,GN=P[keep],N[keep]
rim=film()*np.array((1.02,1,1.03)); 
def vis(p,t,P,N):
    R=rz(rad(p))@rx(-rad(t)); w=(P@rx(-rad(t)).T+T)@rz(rad(p)).T; nn=N@R.T; return ((EYE-w)*nn).sum(1)/np.linalg.norm(EYE-w,axis=1)
def fit(A,B,w,persp):
    x,y=A.T; X,Y=B.T; o=np.ones_like(x); z=np.zeros_like(x); m=475; 
    x,y,X,Y=[(q-m)/m for q in(x,y,X,Y)]
    if persp: M=np.r_[np.c_[x,y,o,z,z,z,-x*X,-y*X],np.c_[z,z,z,x,y,o,-x*Y,-y*Y]]
    else: M=np.r_[np.c_[x,y,o,z,z,z],np.c_[z,z,z,x,y,o]]
    r=np.r_[X,Y]; ww=np.r_[w,w]; h=np.linalg.lstsq(M*ww[:,None],r*ww,rcond=None)[0]; return np.r_[h,[0]*(8-len(h)),1].reshape(3,3)
def use(H,A): m=475; q=np.c_[(A-m)/m,np.ones(len(A))]@H.T; return q[:,:2]/q[:,2:]*m+m
F=film(); FN=np.tile((0,-1.,0),(len(F),1))
for persp in(0,1):
  worst=[]; 
  for p in range(-60,60,5):
    for t in range(-16,32,8):
      a=(p+2.5,t+4.)
      for q in((p,t),(p+5,t),(p,t+8),(p+5,t+8)):
        va,vb=vis(*q,G,GN),vis(*a,G,GN); g=(va>-.15)&(vb>-.15); A=np.r_[project(G[g],*q),project(rim,*q)]; B=np.r_[project(G[g],*a),project(rim,*a)]
        h=fit(A,B,np.r_[np.ones(g.sum()),np.full(len(rim),.7)],persp); vv=(vis(*q,P,N)>0)&(vis(*a,P,N)>0); e=np.linalg.norm(use(h,project(P[vv],*q))-project(P[vv],*a),axis=1); er=np.linalg.norm(use(h,project(rim,*q))-project(rim,*a),axis=1)
        c4=np.array([(x,F[0,1],z) for x,z in((-.6048,.3402),(.6048,.3402),(.6048,-.3402),(-.6048,-.3402))]); h0=fit(project(c4,*q),project(c4,*a),np.ones(4),1); e0=np.linalg.norm(use(h0,project(P[vv],*q))-project(P[vv],*a),axis=1)
        worst.append((e.max(),np.percentile(e,95),np.median(e),er.max(),e0.max(),np.median(e0)))
  print('perspective' if persp else 'affine','| back: worst, 95 %, middle | rim worst | glass bend alone: worst, middle ->',np.max(worst,0).round(1),'typical',np.median(worst,0).round(1))
json.dump({'p':(G/K).round(1).tolist(),'n':GN.round(2).tolist()},open('shellpoints.json','w'),separators=(',',':'))
