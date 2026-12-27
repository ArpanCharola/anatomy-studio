"""Set STUDIO_WORK to a folder with the downloads, and STUDIO_DONOR to the donor
CT workspace. Run from the repository root."""
import os
import sys,json,re,numpy as np,cv2,trimesh; from pathlib import Path
F=os.environ['STUDIO_DONOR'] + '/'; sys.path.insert(0,F+'scripts'); from common import Atlas,bh2ct
R=Path('public/sections'); M=json.load(open(R/'female.json')); P=json.load(open(R/'female-place.json'))['slices']
J=json.load(open(next(Path(F+'seg/models/Dataset952_abdominal_muscles_167subj').rglob('dataset.json'))))['labels']; Z=np.load(F+'seg/final.npz'); L,S,A,X=(Z[k] for k in('lab','S','A','X')); q=np.load(F+'ct/q.npy'); b=Atlas('bonehub.json')
W,H=864,560; gx=-216+(np.arange(W)+.5)*.5; ga=152-(np.arange(H)+.5)*.5
names={i:k for k,i in J.items() if i}
ix=np.round(np.interp(gx,X[::-1],np.arange(len(X))[::-1])).astype(int); ia=np.round(np.interp(ga,A,np.arange(len(A)))).astype(int); okx=(gx>=X.min())&(gx<=X.max()); oka=(ga>=A.min())&(ga<=A.max())
meshes={p['name']:bh2ct(b.mesh(i)[0],q) for i,p in b.p.items() if not re.search('phalan|metac|metat|carp|tars|tibia|fibula|patella|hamate|capit|lunate|scaph|triq|trapez|pisi|talus|calc|cubo|cunei|navic|radius|ulna',p['name'],re.I)}; tri={p['name']:b.mesh(i)[1] for i,p in b.p.items()}
def muscle(s):
  if not S.min()<=s<=S.max(): return np.zeros((H,W),int)
  k=int(np.abs(S-s).argmin()); m=L[k][np.ix_(ia,ix)].astype(int); m[~oka]=0; m[:,~okx]=0; return m
def bones(s,shift):
  o={}
  for n,v in meshes.items():
    if not v[:,2].min()<s<v[:,2].max(): continue
    d=v[:,2]-s; f=tri[n]; t=f[(d[f].min(1)<0)&(d[f].max(1)>0)]; im=np.zeros((H,W),np.uint8); spine=re.search('vertebra|sacrum|coccyx',n,re.I); dx,da=shift if spine else (0,0)
    for w in t:
      p=[]
      for i,j in((0,1),(1,2),(2,0)):
        a_,b_=w[i],w[j]
        if (d[a_]<0)!=(d[b_]<0): c=v[a_]+d[a_]/(d[a_]-d[b_])*(v[b_]-v[a_]); p.append((int(round((c[0]+dx+216)*2)),int(round((152-c[1]-da)*2))))
      if len(p)==2: cv2.line(im,p[0],p[1],1,1)
    # Nested outlines alternate: a ring inside the bone is the spinal canal.
    c,_=cv2.findContours(cv2.morphologyEx(im,cv2.MORPH_CLOSE,np.ones((3,3))),cv2.RETR_LIST,cv2.CHAIN_APPROX_NONE); nlab,lb=cv2.connectedComponents(cv2.morphologyEx(im,cv2.MORPH_CLOSE,np.ones((3,3))),connectivity=8); g=np.zeros_like(im)
    for w in range(1,nlab):
      e,_=cv2.findContours((lb==w).astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE); f1=np.zeros_like(im); cv2.drawContours(f1,e,-1,1,-1); g^=f1; o[n]=g>0
  return o
if __name__=='__main__':
  print(names); by={s['slice']:i for i,s in enumerate(M['slices'])}; T=[]
  for s in (1300,1345,1390,1440,1480,1540,1590,1640,1690,1740,1785,1840):
    i=by[s]; ph=cv2.imread(str(R/M['slices'][i]['photo'].split('/')[-1])); pl=P[i]; sh=((pl['ct'][0]-pl['x'])*1000,(pl['ct'][1]-pl['z'])*1000); m=muscle(s); rng=np.random.default_rng(4); col=rng.integers(60,255,(40,3)).tolist()
    for k in np.unique(m)[1:]: c,_=cv2.findContours((m==k).astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE); cv2.drawContours(ph,c,-1,col[k],3)
    for n,g in bones(s,sh).items(): c,_=cv2.findContours(g.astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE); cv2.drawContours(ph,c,-1,(255,255,255),2)
    ph=cv2.resize(ph,None,fx=.62,fy=.62,interpolation=cv2.INTER_AREA); cv2.putText(ph,f'{s} shift {sh[0]:.0f},{sh[1]:.0f}',(6,18),0,.5,(255,255,255),1); T.append(ph)
  cv2.imwrite('ov.jpg',np.vstack([np.hstack(T[j:j+3]) for j in (0,3,6,9)]))
