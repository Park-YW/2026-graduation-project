import os
HERE=os.path.dirname(os.path.abspath(__file__))
REPO=os.environ.get('LAB_REPO',os.path.abspath(os.path.join(HERE,'..','..','..','..')))
RUNS=os.environ.get('LAB_RUNS',os.path.join(HERE,'..','results'))+os.sep
os.makedirs(os.path.join(HERE,'fig'),exist_ok=True); os.chdir(HERE)
import sys; sys.path.insert(0,HERE)
import numpy as np, geom as g, csv, json, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
for f in fm.findSystemFonts():
    if 'NotoSansCJK' in f: fm.fontManager.addfont(f)
plt.rcParams['font.family']=[f.name for f in fm.fontManager.ttflist if 'CJK KR' in f.name][0]; plt.rcParams['axes.unicode_minus']=False
import metrics as M
def stuck_series(run,w=20):
    P,S,F=g.load(run); same=np.all(P[1:]==P[:-1],axis=2); cur=np.zeros(P.shape[1],int); out=[]
    for t in range(len(same)): cur=np.where(same[t],cur+1,0); out.append(int((cur>=w).sum()))
    return F[1:],out
def rows(run): return list(csv.DictReader(open(RUNS+f'{run}/frames.csv')))[1:]
# cause: the stuck vertices of 16-1 started at 342
P,S,F=g.load('s_161'); same=np.all(P[1:]==P[:-1],axis=2); frozen=np.nonzero(same[-300:].all(0))[0]; print('16-1 from 342: vertices fixed for the last 300 frames',frozen)
ev=list(csv.DictReader(open(RUNS+'ev_161/clip_events.csv'))); z=[e for e in ev if float(e['fraction'])==0]
st=np.array([float(e['start_mm']) for e in z]); print('zero-fraction events',len(z),'start max mm',st.max(),'all below 0.18:',bool((st<=0.18+1e-6).all()))
nz=[e for e in ev if float(e['fraction'])>0]; print('non-zero events',len(nz),'min start',min(float(e['start_mm']) for e in nz))
v=int(frozen[0]) if len(frozen) else None
mine=[e for e in z if int(e['vertex'])==v][:5]; print(mine)
nb=np.unique(g.CF[np.any(g.CF==v,axis=1)]); nb=nb[nb!=v]
mv=lambda i:np.linalg.norm(P[-1,i].astype(float)-P[F.index(343),i]) *1000
print('vertex',v,'moved mm 343->1000:',mv(v),'neighbours:',{int(i):round(mv(i),2) for i in nb})
json.dump({'frozen':[int(i) for i in frozen],'zero_events':len(z),'zero_start_max_mm':float(st.max()),'nonzero_start_min_mm':min(float(e['start_mm']) for e in nz),'example_vertex':v,'example_events':mine,'neighbour_motion_mm':{int(i):round(mv(i),2) for i in nb}},open('fig/5_cause.json','w'),ensure_ascii=False,indent=1)
# figure: stuck vertices and crossings over time, clean start
sets=[('처음(0프레임)부터 적용',[('z_16','16 (26회)','#555555'),('z_161','16-1 (5회)','#b2182b'),('z_b5','16-1-5 (마지막 1회)','#e08214'),('z_c3','16-1-7 (5회, 병렬 구조)','#1b7837'),('z_162','16-2 (26회, 병렬 구조)','#2166ac')]),
      ('342프레임(이미 뚫린 상태)에서 켬',[('s_16','16','#555555'),('s_161','16-1','#b2182b'),('s_c1','16-1-6 (5회, 평면 방향 이동 유지)','#762a83'),('s_c3','16-1-7','#1b7837'),('s_162','16-2','#2166ac')])]
fig,ax=plt.subplots(2,2,figsize=(11,6.6))
for c,(title,runs) in enumerate(sets):
    for run,label,col in runs:
        fr,st=stuck_series(run); ax[0,c].plot(fr,st,color=col,lw=1.6,label=label)
        R=rows(run); ax[1,c].plot([int(x['frame']) for x in R],[int(x['crossed_faces']) for x in R],color=col,lw=1.6,label=label)
    ax[0,c].set_title(title,loc='left',fontsize=11); ax[0,c].legend(frameon=False,fontsize=8)
    ax[0,c].set_ylabel('20프레임 이상 제자리인 정점 수'); ax[1,c].set_ylabel('발과 교차한 천 삼각형 수'); ax[1,c].set_xlabel('프레임')
ax[1,0].set_ylim(-1,28)
for a in ax.flat: a.grid(alpha=.3); a.spines[['top','right']].set_visible(False)
fig.tight_layout(); fig.savefig('fig/C_걸림비교.png',dpi=140)
