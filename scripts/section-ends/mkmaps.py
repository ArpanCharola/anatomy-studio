import json,re,numpy as np,cv2; from concurrent.futures import ThreadPoolExecutor; from scipy import ndimage as ndi
import maps as X
R=X.R; M=X.M; P=X.P; W,H=X.W,X.H; cv2.setNumThreads(1)
at=json.load(open(R.parent/'models/atlas-female.json')); part={p['name'].lower():p['id'] for p in at['parts']}; con={c['name'].lower():c['elements'] for c in at['concepts']}
MUS={1:'Pectoralis major',3:'Rectus abdominis',5:'Serratus anterior',7:'Latissimus dorsi',9:'Trapezius',11:'External oblique',13:'Internal oblique',15:'Erector spinae',17:'Transversospinales',19:'Psoas major',21:'Quadratus lumborum'}
S={}; ID={}
def sid(name,mid='',r='',l=''):
  k=(name,mid,r,l)
  if k not in ID: ID[k]=len(ID)+1; S[ID[k]]=[name,mid,r,l]
  return ID[k]
def boneid(n):
  s=re.match(r'(Left|Right) (.+)',n); b=(s[2] if s else n); side=s[1].lower() if s else ''
  c=[f'{b} ({side})',f'{side} {b}',b] if side else [b]
  hit=next((part[x.lower()] for x in c if x.lower() in part),''); nm=b[0].upper()+b[1:]; nm=f'{nm} ({side})' if side else nm
  return sid(nm,hit)
bn={n:boneid(n) for n in X.meshes}; print('bones without a model part:',[n for n in bn if not S[bn[n]][1]][:40])
mu={}
for k,n in MUS.items():
  for j,s in((k,'right'),(k+1,'left')): mu[j]=sid(f'{n} ({s})',part.get(f'{n} ({s})'.lower(),''))
def one(i):
  e=M['slices'][i]; s=e['slice']; pl=P[i]; f=R/e['photo'].split('/')[-1]; ph=cv2.imread(str(f)).astype(int); sh=((pl['ct'][0]-pl['x'])*1000,(pl['ct'][1]-pl['z'])*1000)
  m=X.muscle(s); deep=np.isin(m,[9,10,*range(15,23)]); moved=np.zeros_like(m); T=np.float32([[1,0,sh[0]*2],[0,1,-sh[1]*2]]); d=cv2.warpAffine(np.where(deep,m,0).astype('uint8'),T,(W,H),flags=cv2.INTER_NEAREST); wall=np.where(deep,0,m); lab=np.where(d>0,d,wall)
  b,g,r=[cv2.GaussianBlur(ph[...,c].astype('float32'),(0,0),1.2) for c in range(3)]; red=(r<150)&(r>38)&(r-b>14)&(r-g>16)  # muscle is dark red, fat and fascia are pale
  out=np.zeros((H,W),int); keep={}
  if (lab>0).any():
    dist,ix=ndi.distance_transform_edt(lab==0,return_indices=True); near=lab[ix[0],ix[1]]; grown=np.where((dist<=7)&red,near,0)
    for k in np.unique(grown)[1:]:
      a=ndi.binary_opening(grown==k,iterations=1); src=(lab==k).sum(); keep[int(k)]=(a.sum()/max(1,src),(red&(lab==k)).sum()/max(1,src))
      if a.sum()>60 and keep[int(k)][1]>.35: out[a]=mu[int(k)]
  for n,gm in X.bones(s,sh).items(): out[gm]=bn[n]
  ring=np.zeros((H,W),np.uint8); cv2.fillPoly(ring,[np.array(pl['ring']).reshape(-1,1,2)],1); arm=np.isin(out,[bn[n] for n in bn if 'umerus' in n]); out[(ring==0)&~arm]=0
  h=out[::2,::2]; im=np.zeros((*h.shape,3),np.uint8); im[...,2]=h>>8; im[...,1]=h&255; name=f.name.replace('f-photo-','f-map-'); cv2.imwrite(str(R/name),im,[cv2.IMWRITE_WEBP_QUALITY,101]); return i,name,keep,out
with ThreadPoolExecutor(8) as e: res=list(e.map(one,range(len(M['slices']))))
for i,n,_,_ in res:
  e=M['slices'][i]; lung=e.pop('lung',None); e['map']='./sections/'+n
  if lung: e['lung']=lung
used=set(int(v) for _,_,_,o in res for v in np.unique(o)); M['structures']={k:v for k,v in S.items() if k in used}; json.dump(M,open(R/'female.json','w'),separators=(',',':'))
from collections import defaultdict; q=defaultdict(list)
for _,_,k,_ in res:
  for a,(x,y) in k.items(): q[X.names[a]].append(y)
print('share of each label that is muscle-colored in the photograph:',{a:f'{np.median(v):.0%} of {len(v)}' for a,v in q.items()}); print(len(M['structures']),'named; maps MB',round(sum(p.stat().st_size for p in R.glob('f-map-*'))/1e6,2))
by={s['slice']:i for i,s in enumerate(M['slices'])}; T=[]; col=np.random.default_rng(4).integers(70,255,(400,3))
for s in (1345,1440,1540,1590,1690,1785):
  o=res[by[s]][3]; ph=cv2.imread(str(R/M['slices'][by[s]]['photo'].split('/')[-1])); c=col[o]; mix=np.where((o>0)[...,None],(ph*.35+c*.65),ph).astype('uint8'); T.append(cv2.resize(np.vstack([ph,mix])[:, :],None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA))
cv2.imwrite('mm.jpg',np.vstack([np.hstack(T[:3]),np.hstack(T[3:])]))
