from pathlib import Path
import numpy as np,json,csv,html
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
R=Path(__file__).resolve().parents[3];O=R/'experiments/2026-12-04/review';D=R/'MADYPG/collision_evidence_20261113';U=Path(__file__).resolve().parents[3]/'research-output/12월 4일';U.mkdir(parents=True, exist_ok=True)
CF=np.load(D/'snapshot_000001/mesh_faces.npy').reshape(-1,3).astype(int);FV=np.load(D/'obstacle_vertices.npy').reshape(-1,3).astype(float);FF=np.load(D/'obstacle_faces.npy').reshape(-1,3).astype(int);FT=FV[FF];LO=FT.min(1);HI=FT.max(1)
def plane_segment(p,q,t):
 # Independent formulation: intersect supporting plane, then solve Gram system for barycentric coordinates.
 e=t[:,1]-t[:,0];f=t[:,2]-t[:,0];n=np.cross(e,f);d=q-p
 den=np.sum(n*d,axis=1);valid=np.abs(den)>1e-16
 s=np.sum(n*(t[:,0]-p),axis=1)/np.where(valid,den,1);point=p+s[:,None]*d;v=point-t[:,0]
 aa=np.sum(e*e,1);bb=np.sum(e*f,1);cc=np.sum(f*f,1);u0=np.sum(e*v,1);v0=np.sum(f*v,1);det=aa*cc-bb*bb;ok=np.abs(det)>1e-24
 u=(cc*u0-bb*v0)/np.where(ok,det,1);w=(aa*v0-bb*u0)/np.where(ok,det,1)
 return valid&ok&(s>1e-8)&(s<1-1e-8)&(u>1e-8)&(w>1e-8)&(u+w<1-1e-8),point

def crossings(X):
 T=X[CF];a=T.min(1);b=T.max(1);I=[];J=[]
 for k in range(0,len(T),128):
  mask=np.all(a[k:k+128,None]<=HI[None],2)&np.all(b[k:k+128,None]>=LO[None],2);i,j=np.nonzero(mask);I.extend(i+k);J.extend(j)
 I=np.array(I,dtype=int);J=np.array(J,dtype=int);hit=np.zeros(len(I),bool)
 for k in range(3):
  hit|=plane_segment(T[I,k],T[I,(k+1)%3],FT[J])[0];hit|=plane_segment(FT[J,k],FT[J,(k+1)%3],T[I])[0]
 return np.unique(I[hit]),I[hit],J[hit]
results=[];arrays={}
for mode in ['orig0','sdf0','face0']:
 path=O/'results'/mode;P=np.load(path/'positions.npy');S=np.load(path/'sdf.npy');F=np.load(path/'frames.npy');C={int(x['frame']):x for x in csv.DictReader((path/'frames.csv').open())};arrays[mode]=(P,S,F,C)
 for fr in [343,500,543]:
  i=list(F).index(fr);cross,_,_=crossings(P[i].astype(float));cpp=int(C[fr]['crossed_faces']);assert cpp==len(cross),(mode,fr,cpp,len(cross))
  results.append(dict(mode=mode,frame=fr,sdf_inside=int(np.sum(S[i]<0)),invalid=int(C[fr]['invalid']),python_crossed=int(len(cross)),cpp_crossed=cpp))
P,S,F,C=arrays['orig0'];evidence=[]
for fr in [341,342,343,344]:
 i=list(F).index(fr);cross,I,J=crossings(P[i].astype(float));evidence.append(dict(frame=fr,ids=CF[2397].tolist(),sdf_mm=(S[i,CF[2397]]*1000).tolist(),intersecting_foot_faces=J[I==2397].tolist()))
assert evidence[1]['intersecting_foot_faces']==[] and evidence[2]['intersecting_foot_faces']
assert min(evidence[2]['sdf_mm'])>0
plt.rcParams.update({'font.family':'Malgun Gothic','axes.unicode_minus':False})
fig,ax=plt.subplots(1,2,figsize=(12,4.5));labels=['원본','정점 SDF 26회','면 보정 26회'];colors=['#666666','#c46a22','#24598a']
for n,mode in enumerate(arrays):
 rows=[x for x in results if x['mode']==mode];x=np.arange(3)+(n-1)*.25
 ax[0].bar(x,[r['sdf_inside'] for r in rows],.25,color=colors[n],label=labels[n]);ax[1].bar(x,[r['python_crossed'] for r in rows],.25,color=colors[n])
 for xx,r in zip(x,rows):ax[1].text(xx,r['python_crossed']+1,str(r['python_crossed']),ha='center',fontsize=10)
for a,title in zip(ax,['점만 확인: SDF 음수 정점 수','면을 따로 확인: 실제 교차 면 수']):a.set_title(title);a.set_xticks(range(3),['343','500','543']);a.set_xlabel('프레임');a.spines[['top','right']].set_visible(False)
ax[0].legend(frameon=False);fig.tight_layout();fig.savefig(U/'3_검사비교.png',dpi=160);plt.close(fig)
fig=plt.figure(figsize=(12,5));a=fig.add_subplot(121);a.bar([str(i) for i in CF[2397]],evidence[2]['sdf_mm'],color='#24598a');a.set_xlabel('정점 번호');a.set_ylabel('SDF 거리 (mm)');a.set_title('343프레임: 세 점 모두 발 바깥');a.axhline(0,color='black');
for k,v in enumerate(evidence[2]['sdf_mm']):a.text(k,v+.05,f'+{v:.3f}',ha='center')
a.set_ylim(0,2.5)
b=fig.add_subplot(122,projection='3d');T=P[list(F).index(343)][CF[2397]].astype(float);obs=evidence[2]['intersecting_foot_faces'];origin=T.mean(0);ct=(T-origin)*1000;ot=(FT[obs]-origin)*1000
b.add_collection3d(Poly3DCollection(ot,facecolors='#aaaaaa',edgecolors='#777777',alpha=.35));b.add_collection3d(Poly3DCollection([ct],facecolors='#4386bf',edgecolors='#24598a',alpha=.45))
for k,id in enumerate(CF[2397]):b.scatter(*ct[k],color='black');b.text(*ct[k],str(id))
for j in obs:
 points=[]
 for k in range(3):
  for p,q,t in [(T[k],T[(k+1)%3],FT[j]),(FT[j,k],FT[j,(k+1)%3],T)]:
   hit,point=plane_segment(p[None],q[None],t[None]);
   if hit[0]:points.append((point[0]-origin)*1000)
 if len(points)>=2:
  pts=np.array(points);b.plot(*pts.T,color='red',lw=3)
allp=np.concatenate([ct,ot.reshape(-1,3)]);lo=allp.min(0);hi=allp.max(0);mid=(lo+hi)/2;span=max(hi-lo)*.6
b.set(xlim=(mid[0]-span,mid[0]+span),ylim=(mid[1]-span,mid[1]+span),zlim=(mid[2]-span,mid[2]+span),xlabel='x (mm)',ylabel='y (mm)',zlabel='z (mm)');b.view_init(elev=22,azim=-65);b.set_title('같은 면: 발 삼각형과 교차\n파랑=천, 회색=발, 빨강=교차선');fig.tight_layout();fig.savefig(U/'3_면2397_직접검증.png',dpi=160);plt.close(fig)
report={'comparison':results,'face2397':evidence,'method':'float64 plane-segment intersection + Gram barycentric solve; all AABB pairs; not production SAT/BVH','limits':'open interiors only; coplanar/touching/degenerate cases excluded; end states only'}
(O/'cause_validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
rows=''.join('<tr>'+''.join(f'<td>{x[k]}</td>' for k in ['mode','frame','sdf_inside','invalid','python_crossed'])+'</tr>' for x in results)
page=f'''<!doctype html><html lang="ko"><meta charset="utf-8"><style>body{{font:18px/1.8 'Malgun Gothic';max-width:1000px;margin:40px auto}}img{{max-width:100%}}table{{border-collapse:collapse}}td,th{{border:1px solid #aaa;padding:8px}}</style><h1>3. 점은 바깥인데 면은 뚫릴 수 있다</h1><p>쉽게 말하면, 삼각형의 꼭짓점 세 개가 바깥에 있어도 가운데를 발끝이 뚫고 나올 수 있다. 원본 343프레임의 면 2397에서 이를 확인했다.</p><img src="3_면2397_직접검증.png"><p>정점 13·17·18의 SDF는 모두 양수다. 별도로 계산한 선분–평면 교차점이 두 삼각형 내부에 들어오므로 면 교차는 존재한다. 342프레임에는 이 면의 교차가 없고 343에 발생한다.</p><h2>Windows에서 다시 실행한 비교</h2><p>힘 3, dt 0.001초, 제약 반복 25회. 세 방식 모두 처음부터 543프레임까지 실행했다. SDF 대조군과 면 보정군은 예측 직후와 매 반복 뒤의 같은 26개 시점에서 호출된다.</p><img src="3_검사비교.png"><table><tr><th>방식</th><th>프레임</th><th>SDF 음수 점</th><th>SDF 범위 밖</th><th>교차 면</th></tr>{rows}</table><h2>확정한 것과 남는 범위</h2><p><b>확정:</b> 이 장면에서 정점 SDF만으로 면 교차를 놓칠 수 있다. 호출 횟수를 26회로 늘린 SDF 대조군에서도 교차가 남는다. 면 보정군과는 결과가 다르다.</p><p><b>확정하지 않은 것:</b> 모든 개선이 SAT 판정식 하나 때문이라는 주장. 면 보정군에는 초기 복구·0.2mm 간격·이동 제한도 있으므로 서로를 더 분리한 실험 없이는 개별 기여도를 단정할 수 없다. 모든 장면에서 무관통이라는 보장도 아니다.</p><h2>독립 검증</h2><p>C++의 분리 평면 판정과 BVH를 재사용하지 않았다. Python 배정밀도로 모든 AABB 겹침 쌍을 열거하고, 선분과 면의 평면 교점 및 Gram 행렬로 구한 무게중심 좌표를 검사했다. 3방식 × 3프레임의 교차 면 수 9건 모두 C++ 진단과 일치했다. 모서리 접촉·공면·퇴화면과 프레임 사이 교차는 이 검사의 범위 밖이다.</p><p>Claude의 Linux 면 보정 결과와 Windows의 결과는 후보 순서 차이로 달라질 수 있어, 발표에는 위 Windows 재실행 수치를 사용한다.</p></html>'''
(U/'3_해결원인_검증.html').write_text(page,encoding='utf8');print(json.dumps(report,ensure_ascii=False))
