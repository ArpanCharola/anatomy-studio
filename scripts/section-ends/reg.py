"""Set STUDIO_WORK to a folder with the downloads, and STUDIO_DONOR to the donor
CT workspace. Run from the repository root."""
import os
import sys,json,numpy as np; from pathlib import Path
F=os.environ['STUDIO_DONOR'] + '/'; sys.path.insert(0,F+'scripts')
import common; common.W=Path(os.environ['STUDIO_WORK']); from common import *; import trimesh
from scipy.spatial import cKDTree; from scipy.spatial.transform import Rotation as R
import re,cv2; import sections as X
q=np.load(F+'ct/q.npy'); b=Atlas('bonehub.json'); f=Atlas('atlas-female.json'); np.random.seed(0)
def sim(A,B):
  ca,cb=A.mean(0),B.mean(0); U,s,Vt=np.linalg.svd((B-cb).T@(A-ca)); D=np.diag([1,1,np.sign(np.linalg.det(U@Vt))]); r=U@D@Vt; k=(s*np.diag(D)).sum()/((A-ca)**2).sum(); return k*r,cb-k*r@ca
def pts(at,rx,n=6000):
  o=[]
  for p in at.p.values():
    if re.search(rx,p['id']+' '+p['name']): v,t=at.mesh(p['id']); o.append(np.asarray(trimesh.Trimesh(v,t,process=False).sample(n)))
  return np.vstack(o)
def icp(A,B,axisflip=True):
  T,t=np.eye(3),(B.min(0)+B.max(0))/2-(A.min(0)+A.max(0))/2; tr=cKDTree(B)
  for i in range(80):
    d,j=tr.query(A@T.T+t); m=d<np.quantile(d,.85); T,t=sim(A[m],B[j[m]])
  d,_=tr.query(A@T.T+t); return T,t,np.median(d),np.quantile(d,.9)
C=lambda v:np.c_[v[:,0],-v[:,2],v[:,1]]
out={}
for name,ra,rb in(('head','SKULL_CRANIAL','SKULL_CRANIAL'),('hips','HIP_','(Ilium|Ischium|Pubis) compact')):
  A=C(bh2ct(pts(b,ra),q)); B=pts(f,rb); T,t,m,p=icp(A,B); k=np.cbrt(np.linalg.det(T)); print(name,'scale %.3f'%k,'tilt',R.from_matrix(T/k).as_euler('xyz',degrees=True).round(1),'gap median %.1f p90 %.1f mm'%(m,p)); out[name]=(T,t)
P=json.load(open('public/sections/female-place.json'))['slices']; S=json.load(open('public/sections/female.json'))['slices']
def put(name,s): T,t=out[name]; return (T@np.array([0,-s,12.])+t)/1000
for i in (-1,-3,-5): print('neck',S[i]['slice'],'now y %.3f ct'%S[i]['y'],P[i]['ct'],'by skull',put('head',S[i]['slice']).round(4))
for i in (0,2,4): print('hip',S[i]['slice'],'now y %.3f ct'%S[i]['y'],P[i]['ct'],'by hips',put('hips',S[i]['slice']).round(4))
ids=[*range(1005,1240,5),*range(1790,1906,5)]
def safe(i):
  try: return X.fit(i)
  except Exception: return None
with ThreadPoolExecutor(8) as e: got=list(e.map(safe,ids))
print('skipped',[i for i,g in zip(ids,got) if g is None]); ids=[i for i,g in zip(ids,got) if g is not None]; Fz=np.array([g for g in got if g is not None])
print('overlap',Fz[:,3].min().round(3),np.median(Fz[:,3]).round(3),[(i,round(d,2)) for i,d in zip(ids,Fz[:,3]) if d<.93]); np.savez('reg.npz',ids=ids,F=Fz,**{k+s:v for k,(T,t) in out.items() for s,v in(('T',T),('t',t))})
print(np.c_[ids,Fz[:,:4]][::3].round(2))
