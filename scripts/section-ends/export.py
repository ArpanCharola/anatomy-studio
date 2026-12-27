"""Set STUDIO_WORK to a folder with the downloads, and STUDIO_DONOR to the donor
CT workspace. Run from the repository root."""
import os
import json,re,sys,numpy as np,cv2; from pathlib import Path
F=os.environ['STUDIO_DONOR'] + '/'; sys.path.insert(0,F+'scripts')
import common; common.W=Path('.').resolve(); from common import *; import sections as X; from align_photo import load,mat,body
from scipy.ndimage import median_filter
cv2.setNumThreads(1); R=Path('.'); OUT=R/'public/sections'
Z=np.load('reg.npz'); I=[int(i) for i in Z['ids']]; Q=Z['F'][:,:3].copy(); old=np.load(F+'ct/sections.npz'); oi=list(old['ids'])
M=json.loads(__import__('subprocess').check_output(['git','show','HEAD:public/sections/female.json'],cwd=R)); PL=json.load(open(OUT/'female-place.json'))['slices']
assert len(M['slices'])==109==len(PL)
part={'head':[i for i in I if 1015<=i<1240],'hips':[i for i in I if i>1785]}
def smooth(ids):
  P=np.stack([Q[I.index(i)] for i in ids]); P=np.stack([median_filter(P[:,k],5,mode='nearest') for k in range(3)],1); P=np.stack([np.convolve(np.pad(P[:,k],1,'edge'),np.ones(3)/3,'valid') for k in range(3)],1)
  return dict(zip(ids,P))
pose={}; [pose.update(smooth(v)) for v in part.values()]
f=json.load(open(R/'public/models/atlas-female.json')); cv={int(p['name'].split()[-1]):p['bounds'] for p in f['parts'] if p['name'].startswith('Cervical vertebra')}
def put(n,s): return (Z[n+'T']@np.array([0,-s,12.])+Z[n+'t'])/1000
byslice={s['slice']:(s,p) for s,p in zip(M['slices'],PL)}
ends={}
for n,edge,reach in(('head',1240,40),('hips',1785,30)):
  s0,p0=byslice[edge]; b=put(n,edge); dct=np.array([p0['ct'][0]-b[0],s0['y']-b[1],p0['ct'][1]-b[2]]); dph=np.array([p0['x']-p0['ct'][0],0,p0['z']-p0['ct'][1]])
  for i in part[n]:
    w=max(0,1-abs(i-edge)/reach); c=put(n,i)+dct*w; ph=c+dph*w; ends[i]=dict(y=round(float(c[1]),4),x=round(float(ph[0]),4),z=round(float(ph[2]),4),ct=[round(float(c[0]),4),round(float(c[2]),4)])
x0,a1=-216,152
G=lambda z:np.array([[1/z,0,x0+240+.5/z],[0,-1/z,a1+240-.5/z],[0,0,1]])
warp=lambda im,A,w,h:cv2.warpAffine(im,A[:2],(w,h),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP)
win=lambda v,l,w:np.clip((v-(l-w/2))/w*255,0,255).astype('uint8')
def one(i):
  q=pose[i]; A=np.vstack([mat([3,q[0],q[1],q[2]/200]),[0,0,1]]); im=load(i); m=body(im); m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((61,61))) if i>1240 else cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((31,31))); m=cv2.erode(m,np.ones((3,3))); fill=m.copy()
  cs,_=cv2.findContours(m,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE); cv2.drawContours(fill,cs,-1,1,-1)
  bl=((im[...,0].astype(int)>im[...,2]+12)|(im.max(2)<34)); o=((bl|(fill==0))).astype('uint8'); o=cv2.morphologyEx(o,cv2.MORPH_OPEN,np.ones((5,5))); _,ol=cv2.connectedComponents(o); ice=ol==ol[2,2]; fill[cv2.dilate(ice.astype('uint8'),np.ones((5,5)))>0]=0
  a=cv2.GaussianBlur(fill.astype('float32'),(0,0),1.2)[...,None]; im=(im*a+np.array([20,18,18])*(1-a)).astype('uint8')
  ph=cv2.resize(warp(im,A@G(3),1296,840),(864,560),interpolation=cv2.INTER_AREA); cv2.imwrite(str(OUT/f'f-photo-s{i}.webp'),ph,[cv2.IMWRITE_WEBP_QUALITY,68])
  s=X.px(i); C=np.array([[1/s,0,255.5-240/s],[0,-1/s,255.5+240/s],[0,0,1]]); v=common.ct(i).astype('float32'); b=cv2.morphologyEx((v>-350).astype('uint8'),cv2.MORPH_OPEN,np.ones((5,5))); c,l,st,_=cv2.connectedComponentsWithStats(b); keep=sum(((l==j) for j in range(1,c) if st[j,4]>1200),np.zeros(b.shape,bool)).astype('uint8')
  cs,_=cv2.findContours(keep,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE); cv2.drawContours(keep,cs,-1,1,-1); keep=cv2.dilate(keep,np.ones((3,3))); v=np.where(keep>0,v,-1024).astype('float32')
  r=cv2.resize(cv2.warpAffine(v,(C@G(3))[:2],(1296,840),flags=cv2.INTER_CUBIC|cv2.WARP_INVERSE_MAP,borderValue=-1024),(576,373),interpolation=cv2.INTER_AREA)
  e=dict(slice=i,y=ends[i]['y'],photo=f'./sections/f-photo-s{i}.webp')
  for t,(lv,wd) in {'soft':(40,400),'bone':(300,1500)}.items(): cv2.imwrite(str(OUT/f'f-{t}-s{i}.webp'),win(r,lv,wd),[cv2.IMWRITE_WEBP_QUALITY,62]); e[t]=f'./sections/f-{t}-s{i}.webp'
  y=e['y']; e['level']=next((f'C{k}' for k in range(1,6) if cv[k][0][1]-.002<=y<cv[k][1][1]-.004),'Head' if y>1.43 else 'C6' if y>1.3 else 'Pelvis'); return e
with ThreadPoolExecutor(8) as ex: new=list(ex.map(one,sorted(ends)))
allS=sorted([*M['slices'],*new],key=lambda e:e['y']); assert all(b['y']>a['y'] for a,b in zip(allS,allS[1:])); print('smallest step mm',round(1000*min(b['y']-a['y'] for a,b in zip(allS,allS[1:])),1),'largest',round(1000*max(b['y']-a['y'] for a,b in zip(allS,allS[1:])),1))
order=['slice','y','level','photo','soft','bone','lung']
M['slices']=[{'index':n,**{k:e[k] for k in order if k in e}} for n,e in enumerate(allS)]; M['yMin']=allS[0]['y']; M['yMax']=allS[-1]['y']; json.dump(M,open(OUT/'female.json','w'),separators=(',',':'))
json.dump({'note':'Positions of the head and pelvis images, from the donor skull and hip bones. Read by fit-section-photos.py.','slices':{str(k):v for k,v in sorted(ends.items())}},open(R/'scripts/section-ends.json','w'),indent=0)
print(len(allS),'slices, y',M['yMin'],M['yMax'],[(e['slice'],e['level']) for e in allS][::12]); print('added MB',round(sum(p.stat().st_size for p in OUT.glob('f-*-s*.webp'))/1e6,1))
