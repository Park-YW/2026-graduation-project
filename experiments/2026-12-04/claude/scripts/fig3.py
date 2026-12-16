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
    if 'NotoSansCJK' in f or 'NanumGothic' in f: fm.fontManager.addfont(f)
names=[f.name for f in fm.fontManager.ttflist if 'CJK KR' in f.name or 'Nanum' in f.name]
plt.rcParams['font.family']=names[0] if names else 'DejaVu Sans'; plt.rcParams['axes.unicode_minus']=False
def rows(run): return list(csv.DictReader(open(RUNS+f'{run}/frames.csv')))
C={'orig0':'#555555','sdf0':'#d95f02','face0':'#1b7837'}; L={'orig0':'원본 (0번)','sdf0':'SDF 투영을 26회 (정점 검사)','face0':'삼각형 검사를 26회 (16번)'}
# Fig A
fig,ax=plt.subplots(2,1,figsize=(9,6.2),sharex=True)
for r in C:
    R=rows(r); fr=[int(x['frame']) for x in R]
    ax[0].plot(fr,[int(x['inside']) for x in R],color=C[r],label=L[r],lw=1.8)
    ax[1].plot(fr,[int(x['crossed_faces']) for x in R],color=C[r],label=L[r],lw=1.8)
ax[0].set_ylabel('SDF가 음수인 정점 수'); ax[0].set_title('SDF 검사가 보는 것: 발 안에 있는 정점',loc='left',fontsize=11)
ax[1].set_ylabel('발과 교차한 천 삼각형 수'); ax[1].set_title('실제 상태: 발 삼각형과 서로 꿰뚫린 천 삼각형',loc='left',fontsize=11)
ax[1].set_xlabel('프레임'); ax[0].legend(frameon=False,fontsize=9)
for a in ax: a.grid(alpha=.3); a.spines[['top','right']].set_visible(False)
fig.tight_layout(); fig.savefig('fig/A_전체비교.png',dpi=140); plt.close(fig)
# Fig B
P,S,F=g.load('orig0'); face=2397; ids=g.CF[face]; fr=list(range(325,366)); gap=[];cr=[]
for f in fr:
    X=P[F.index(f)].astype(float); T=X[ids][None]
    m=np.all(T.min(1)-0.004<=g.Fmax,axis=1)&np.all(T.max(1)+0.004>=g.Fmin,axis=1); J=np.nonzero(m)[0]
    gap.append(g.sat_gap(np.repeat(T,len(J),0),g.FT[J]).min()*1000); cr.append(face in g.crossed_faces(X)[0])
sd=np.array([S[F.index(f)][ids]*1000 for f in fr])
fig,ax=plt.subplots(2,1,figsize=(9,6.2),sharex=True)
for k in range(3): ax[0].plot(fr,sd[:,k],lw=1.8,label=f'정점 {ids[k]}의 SDF')
ax[0].axhline(0,color='k',lw=.8); ax[0].set_ylabel('mm'); ax[0].set_ylim(-0.3,2.6)
ax[0].set_title('SDF 검사: 면 2397의 세 정점은 계속 발 밖 (양수)',loc='left',fontsize=11); ax[0].legend(frameon=False,fontsize=9,ncol=3)
ax[1].plot(fr,gap,color='#1b7837',lw=1.8,marker='o',ms=3,label='면 2397과 가장 가까운 발 삼각형 사이의 분리 간격')
ax[1].axhline(0,color='k',lw=.8); ax[1].set_ylabel('mm'); ax[1].set_xlabel('프레임 (원본 실행)')
first=fr[cr.index(True)]
for a in ax: a.axvline(first-0.5,color='#b2182b',ls='--',lw=1); a.grid(alpha=.3); a.spines[['top','right']].set_visible(False)
ax[1].annotate(f'{first}프레임: 간격이 음수가 됨 = 면이 발을 통과',xy=(first,gap[fr.index(first)]),xytext=(first+2,0.12),fontsize=9,arrowprops=dict(arrowstyle='-',color='#b2182b'))
ax[1].set_title('삼각형 검사: 같은 면의 분리 간격은 0을 지나 음수로',loc='left',fontsize=11); ax[1].legend(frameon=False,fontsize=9,loc='lower left')
fig.tight_layout(); fig.savefig('fig/B_면2397.png',dpi=140); plt.close(fig)
json.dump({'frames':fr,'sdf_mm':sd.tolist(),'gap_mm':gap,'crossed':[bool(c) for c in cr],'first_crossed':first},open('fig/B_data.json','w'))
print(first,gap[fr.index(first)-1],gap[fr.index(first)],sd[fr.index(first)])
