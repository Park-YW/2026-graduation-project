from pathlib import Path
import numpy as np, json, io, base64, contextlib, html, os, hashlib
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path(__file__).resolve().parent;R=P.parents[2]
O=Path(__file__).resolve().parents[3]/'research-output/현재 연구/05_걸림대안/12.10_16_초기걸림';O.mkdir(parents=True, exist_ok=True)
D=R/'MADYPG/collision_evidence_20261113';A=R/'experiments/2026-12-04/review/alternatives'
summary=json.loads((P/'comparison.json').read_text());modes=[r['mode'] for r in summary]
bundle={};sources=[]
for m in modes:
 path=A/f'start1_{m}/positions.npy'
 if m=='16-2':path=next((R/'experiments/2026-12-04').rglob('gpu_strict/positions.npy'))
 bundle[m]=np.load(path)[:201];sources.append({'mode':m,'source':str(path),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
bundle['faces']=np.load(D/'snapshot_000001/mesh_faces.npy').reshape(-1,3)
bundle['obstacle']=np.load(D/'obstacle_vertices.npy').reshape(-1,3);bundle['obstacle_faces']=np.load(D/'obstacle_faces.npy').reshape(-1,3)
bundle['release']=np.concatenate([bundle['16'][:1],np.stack([np.load(P/'release502'/f'position_{i}.npy') for i in range(1,201)])])
bundle['manual_force']=np.concatenate([bundle['16'][:1],np.stack([np.load(P/'manual_force'/f'position_{i}.npy') for i in range(1,201)])])
np.savez_compressed(O/'좌표자료.npz',**bundle)
for f in ['comparison.json','ablation.json','manual_match.json']:(O/f).write_bytes((P/f).read_bytes())
(O/'stages.csv').write_bytes((P/'staged16/stages.csv').read_bytes());(O/'vertex_trace.csv').write_bytes((P/'staged16/vertex_trace.csv').read_bytes())
(O/'sources.json').write_text(json.dumps(sources,ensure_ascii=False,indent=2),encoding='utf8')
cells=[]
def md(s):cells.append({'cell_type':'markdown','metadata':{},'source':s})
def code(s):cells.append({'cell_type':'code','metadata':{},'execution_count':None,'source':s,'outputs':[]})
md('''# 16의 200프레임 이전 걸림 분석 — 2026.12.10

## 먼저 확인한 결과
**힘 3, 시작 1, dt 0.001초, 반복 25회의 16에서 정점 502가 176~180프레임에 거의 멈추는 구간을 찾았다.**
정점 번호는 C++/NumPy의 **0부터 시작하는 번호**다. 정점 502의 이동 경로 길이는 5프레임 동안 0.0282mm, 이웃 505는 0.0853mm이며 두 정점 사이 변은 8.0079 → 8.0815mm로 늘어난다.

하지만 **좌표가 완전히 고정되는 현상은 아니다.** 1~200프레임에서 16의 정점 좌표가 전 프레임과 완전히 같은 경우는 없었다. 따라서 사용자가 화면에서 관찰한 지점과 일치하는지 아래의 표시 위치로 확인할 수 있게 했다. 장시간 완전 정지를 재현했다고 과장하지 않는다.

이 구간의 원인은 기존 16-1에서 확인한 `fraction = 0`과 다르다. **천의 모양 제약과 면 충돌 위치 보정이 번갈아 정점을 움직여, 프레임 마지막에 거의 원래 자리로 돌아오는 현상**이 확인됐다.

### 읽는 순서
1. 지점 위치 → 2. 이동량과 늘어남 → 3. 한 프레임 내부 동작 → 4. 보정 해제 대조 → 5. 이후 설정 비교

노트북과 같은 폴더의 자료만 있으면 실행 가능하다. 필요 패키지는 NumPy, pandas, Matplotlib이다. 이미 계산된 그림과 표도 저장되어 있다.''')
code('''from pathlib import Path
import numpy as np, pandas as pd, json
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
plt.rcParams.update({'font.family':'Malgun Gothic','axes.unicode_minus':False,'figure.dpi':110})
ROOT = Path.cwd()
if not (ROOT/'좌표자료.npz').exists():
    raise FileNotFoundError("좌표자료.npz가 있는 폴더에서 노트북을 실행하세요.")
data = np.load(ROOT/'좌표자료.npz')
X = data['16'].astype(float)
F = data['faces'].astype(int)
E = np.unique(np.sort(np.concatenate([F[:,[0,1]], F[:,[1,2]], F[:,[2,0]]]), axis=1), axis=0)
stages = pd.read_csv(ROOT/'stages.csv')
trace = pd.read_csv(ROOT/'vertex_trace.csv')
comparison = json.loads((ROOT/'comparison.json').read_text())
ablation = json.loads((ROOT/'ablation.json').read_text())
print('범위: 0~200프레임 / 정점', X.shape[1], '/ 면', len(F))
print('진단 실행과 원래 16의 200개 상태가 모두 비트 단위 일치:', ablation['baseline_all200_bitwise_equal'])
''')
md('''## 1. 정점 502와 이웃 505의 위치
회색은 발, 가는 선은 천의 베이스 메시다. **빨간 점이 정점 502**, 파란 점이 이웃 505이며, 오른쪽은 이웃 면을 확대한 그림이다. 화면의 실 한 가닥이 아니라 그 실을 움직이는 베이스 메시의 정점을 추적했다.''')
code('''fig = plt.figure(figsize=(12,5))
ax = fig.add_subplot(121, projection='3d')
foot = data['obstacle']*1000; OF=data['obstacle_faces'].astype(int)
ax.add_collection3d(Poly3DCollection(foot[OF],facecolor='#bbbbbb',edgecolor='none',alpha=.12))
for edge in E:
    q=X[180,edge]*1000;ax.plot(*q.T,color='#555555',lw=.25,alpha=.3)
for v,c in [(502,'#c63535'),(505,'#2467b2')]:
    q=X[180,v]*1000;ax.scatter(*q,c=c,s=60)
    if v==502:ax.text(q[0],q[1],q[2]+12,'502',color=c)
lo=np.minimum(foot.min(0),X[180].min(0)*1000);hi=np.maximum(foot.max(0),X[180].max(0)*1000)
ax.set(xlim=(lo[0],hi[0]),ylim=(lo[1],hi[1]),zlim=(lo[2],hi[2]),xlabel='X (mm)',ylabel='Y (mm)',zlabel='Z (mm)',title='180프레임 전체 위치')
ax.set_box_aspect(hi-lo);ax.view_init(elev=23,azim=-75)
ax=fig.add_subplot(122,projection='3d')
faces=F[np.any(F==502,axis=1)]
ax.add_collection3d(Poly3DCollection(X[180,faces]*1000,facecolor='#dddddd',edgecolor='#555555',alpha=.2))
for v,c in [(502,'#c63535'),(505,'#2467b2')]:
    q=X[170:191,v]*1000;ax.plot(*q.T,c=c,label=f'정점 {v}의 170~190프레임 경로');ax.scatter(*q[10],c=c,s=60);ax.text(*q[10],str(v))
ids=np.unique(faces);q=X[180,ids]*1000;lo=q.min(0);hi=q.max(0)
ax.set(xlim=(lo[0]-1,hi[0]+1),ylim=(lo[1]-1,hi[1]+1),zlim=(lo[2]-1,hi[2]+1),xlabel='X (mm)',ylabel='Y (mm)',zlabel='Z (mm)',title='정점 502 주변 확대')
ax.set_box_aspect(np.maximum(hi-lo,1));ax.view_init(elev=28,azim=-80);ax.legend(fontsize=8)
fig.tight_layout();plt.show()
''')
md('''## 2. 정지처럼 보이지만, 정확히는 매우 작은 이동
‘거의 정지’를 **매 프레임 이동 ≤ 0.01mm가 5프레임 연속 지속**된 경우로 정의했다. 여기에 **같은 5프레임 동안 인접 변이 0.05mm 초과 증가**해야 후보로 잡았다. 임의의 진단 기준이지 물리 법칙이나 보편적인 불량 판정 기준은 아니다.

16에서는 이 조건을 만족한 정점이 502 하나였다. 해당 5프레임의 시작 상태는 175, 갱신 프레임은 176~180이다. 기준을 정하기 전 완전 정지와 더 작은 이동 기준도 먼저 검사했으며, 완전 정지라는 가정은 성립하지 않았다.''')
code('''motion=np.linalg.norm(np.diff(X,axis=0),axis=2)*1000
length=np.linalg.norm(X[:,502]-X[:,505],axis=1)*1000
fig,axs=plt.subplots(1,2,figsize=(12,4))
for v,c in [(502,'#c63535'),(505,'#2467b2')]:
    axs[0].plot(np.arange(1,201),motion[:,v],c=c,label=f'정점 {v}')
axs[0].axhline(.01,color='black',ls=':',label='거의 정지 기준 0.01mm')
axs[0].set(xlim=(150,200),ylim=(0,.2),xlabel='프레임',ylabel='프레임별 이동 (mm)',title='502는 176~180에서 매우 느리다');axs[0].legend()
axs[1].plot(np.arange(201),length,color='black');axs[1].scatter([175,180],length[[175,180]],c='#c63535')
axs[1].set(xlim=(150,200),xlabel='프레임',ylabel='502–505 변 길이 (mm)',title='같은 시간에 변 길이는 증가')
for ax in axs:ax.axvspan(175,180,color='#eeeeee',zorder=-1);ax.grid(alpha=.2)
fig.tight_layout();plt.show()
print('502의 이동 경로 합:',motion[175:180,502].sum(),'mm')
print('505의 이동 경로 합:',motion[175:180,505].sum(),'mm')
print('변 길이:',length[175], '→',length[180],'mm')
print('16 전체 정점의 1~200프레임 완전 정지 횟수:',np.all(X[1:]==X[:-1],axis=2).sum())
''')
md('''## 3. 한 프레임 안에서는 많이 움직였다가 돌아온다
176프레임 시작에는 이전 접촉 처리에서 받은 속도로 약 5.5mm를 이동한다. 그 후 천의 늘어남·굽힘 제약이 정점을 당기고, 후반 반복에서는 면 충돌 보정이 반대 방향으로 밀어낸다. **프레임 끝의 순이동만 보면 작지만 내부 보정은 계속 일어나고 있다.**

정점 502에는 176프레임에서 면 위치 보정 16회, 누적 밀어내기 약 1.29mm가 기록됐다. 반면 `clips = 0`, `zeros = 0`이다. 따라서 이 정점의 이 구간을 16-1의 ‘이동 비율 0으로 좌표를 고정하는 원인’으로 설명하면 틀린다.

SDF 거리는 약 +3.15mm로 표면 바깥이다. 그래도 삼각형 면의 보정은 별도로 작동할 수 있다. 코드가 사용하는 것은 한 정점의 SDF만이 아니라 **천 삼각형과 장애물 삼각형 사이의 분리 평면**이기 때문이다. 0.2mm의 면 보정 여유와 원래 SDF 접촉의 5mm 여유는 서로 다른 값이다.''')
code('''v=stages[(stages.frame==176)&(stages.vertex==502)]
start=v[v.phase=='frame_start'][['x','y','z']].to_numpy()[0]
before=v[v.phase=='before_face'].sort_values('iteration');after=v[v.phase=='after_face'].sort_values('iteration')
fig,axs=plt.subplots(1,2,figsize=(12,4))
for label,t,color in [('면 보정 전',before,'#2467b2'),('면 보정 후',after,'#c63535')]:
    d=np.linalg.norm(t[['x','y','z']].to_numpy()-start,axis=1)*1000
    axs[0].plot(t.iteration,d,'o-',ms=3,label=label,c=color)
axs[0].set(xlabel='제약 반복 (0=위치 예측 직후)',ylabel='프레임 시작점에서 거리 (mm)',title='큰 내부 이동과 작은 최종 이동');axs[0].legend()
push=np.linalg.norm(after[['x','y','z']].to_numpy()-before[['x','y','z']].to_numpy(),axis=1)*1000
axs[1].bar(after.iteration,push,color='#555555');axs[1].set(xlabel='제약 반복',ylabel='면 보정 전후 순이동 (mm)',title='18~25회에서 반복되는 밀어내기')
for ax in axs:ax.grid(alpha=.2)
fig.tight_layout();plt.show()
print(trace[(trace.frame==176)&(trace.vertex==502)].to_string(index=False))
''')
md('''### 속도와 실제 프레임 이동량도 구분해야 한다
프레임 끝 속도는 약 5.56m/s지만, 위치 차이를 dt로 나눈 값은 약 0.0059m/s다. 원래 SDF 접촉 처리가 위치 보정 이후 속도에 접촉 반발과 마찰을 적용하기 때문이다. 다음 프레임에서는 그 속도로 예측한 위치를 다시 천·면 제약이 수정한다.

즉, ‘속도가 5.56m/s이므로 화면에서도 계속 빠르게 움직여야 한다’고 판단하면 안 된다. 접촉의 페널티 강성 3000과 SDF 여유 5mm가 이 속도 갱신에 관여한다. 이 분석은 그 값들이 최적이라는 뜻이 아니며, 별도 변경을 하지 않았다.''')
md('''## 4. 정점 하나의 면 보정만 해제한 대조 실험
1~175프레임까지 완전히 같은 상태로 진행했다. 176프레임부터 **정점 502의 밀어내기만 생략**했다. 천 제약, 다른 정점의 면 보정, 원래 SDF 접촉과 힘은 유지했다.

해제 후 5프레임의 이동 경로 합은 0.0282 → 0.2540mm로 약 9배 늘었다. 이 정점의 미세 이동 상태에 면 보정이 직접 관여함을 확인한다. 하지만 변 길이 증가도 약 0.0736 → 0.1510mm로 커졌다. **이것은 원인 검증이며 수정안이 아니다.** 충돌 보정을 제거하면 교차를 허용할 수 있고, 이를 제품 설정에 반영하지 않았다.''')
code('''B=data['16'].astype(float);Q=data['release'].astype(float)
fig,axs=plt.subplots(1,2,figsize=(12,4))
for name,x,c in [('원래 16',B,'black'),('176부터 정점 502 밀어내기 해제',Q,'#c63535')]:
    axs[0].plot(np.arange(175,191),np.linalg.norm(x[175:191,502]-x[175,502],axis=1)*1000,label=name,c=c)
    edge=np.linalg.norm(x[:,502]-x[:,505],axis=1)*1000
    axs[1].plot(np.arange(175,191),edge[175:191]-edge[175],label=name,c=c)
axs[0].set(title='정점은 더 많이 움직인다',ylabel='175프레임 위치에서 거리 (mm)')
axs[1].set(title='변의 늘어남은 더 커진다',ylabel='175 대비 변 길이 증가 (mm)')
for ax in axs:ax.set_xlabel('프레임');ax.legend(fontsize=8);ax.grid(alpha=.2)
fig.tight_layout();plt.show()
print(json.dumps(ablation,ensure_ascii=False,indent=2))
''')
md('''## 5. 16 이후 설정에도 같은 증상이 있는가
모든 설정을 **힘 3, 시작 1, dt 0.001초, 반복 25회, 1~200프레임**으로 비교한다. CPU 기준 데이터는 1스레드이며 GPU 설정은 실제 GPU 실행의 저장 좌표다.

두 가지 질문을 분리했다.
- **같은 정점 502가 같은 방식으로 거의 멈추는가?** 이후 설정에서는 502가 5프레임 연속 기준을 만족하지 않았다.
- **다른 위치에서 ‘거의 정지 + 인접 변 증가’가 있는가?** 16-1, 16-1-3, 16-1-4, 16-1-5에서 발견됐고, 16-1-8에도 짧은 경계 사례가 있었다.

아래 코드는 원좌표에서 동일 기준을 다시 계산한다. ‘없음’은 이 구간과 이 기준에서 검출되지 않았다는 뜻이다. 같은 증상이라도 같은 원인이라고 자동으로 판단하지 않는다.''')
code('''def detect(x,threshold=.01,window=5,growth_limit=.05):
    x=x.astype(float);move=np.linalg.norm(np.diff(x,axis=0),axis=2)*1000
    run=np.zeros(x.shape[1],int);long=run.copy();exact_run=run.copy();exact_long=run.copy();hits=[]
    for t in range(200):
        run=np.where(move[t]<=threshold,run+1,0);long=np.maximum(long,run)
        exact_run=np.where(np.all(x[t+1]==x[t],axis=1),exact_run+1,0);exact_long=np.maximum(exact_long,exact_run)
        if t<window-1:continue
        a=t-window+1;b=t+1
        lens=np.linalg.norm(x[[a,b]][:,E[:,0]]-x[[a,b]][:,E[:,1]],axis=2)*1000
        grow=lens[1]-lens[0]
        for j in np.flatnonzero((grow>growth_limit)&((run[E[:,0]]>=window)|(run[E[:,1]]>=window))):
            u,v=E[j]
            for v,n in [(u,v),(v,u)]:
                if run[v]>=window:hits.append((int(v),int(n),a+1,b,float(grow[j])))
    return hits,long,int(exact_long.max())
rows=[]
for ref in comparison:
    mode=ref['mode'];hits,long,exact=detect(data[mode])
    count=len(set(h[0] for h in hits));assert count==ref['near_stall_vertices']
    first=hits[0] if hits else None
    rows.append({'설정':mode,'거의 정지+늘어남 정점 수':count,'첫 구간':f'{first[2]}~{first[3]}' if first else '없음','첫 정점':first[0] if first else '-', '502의 5프레임 미세이동':bool(long[502]>=5),'최장 완전정지(프레임)':exact})
result=pd.DataFrame(rows)
print(result.to_string(index=False))
''')
md('''### 짧은 걸림도 따로 보아야 한다
기존 결과의 ‘50프레임 이상 완전 정지 0개’는 **5프레임 정도의 미세 이동까지 없다는 뜻이 아니었다.** 16-1-8은 정점 496에서 182~186프레임의 짧은 사례가 검출됐다. 변 증가가 0.0516mm로 이번 0.05mm 기준에 매우 가까우므로 경계 사례로 표시한다.

이 짧은 구간 검사에서 16-1-7은 검출 0개였다. 다만 이동 기준을 0.02mm로 느슨하게 하면 16-1-7에서도 후보가 나온다. 따라서 이것은 기준과 구간을 명시한 비교이며, 어떤 정지도 없다는 보장이 아니다. 16-1-1/2도 0개지만 기존 1,000프레임 검사에서 관통이 있었으므로 전체 품질이 더 좋다고 결론내릴 수 없다.''')
code('''fig,ax=plt.subplots(figsize=(11,4))
ax.bar(result['설정'],result['거의 정지+늘어남 정점 수'],color='#555555')
ax.set(ylabel='조건을 만족한 서로 다른 정점 수',title='1~200프레임: 거의 정지와 변 늘어남 동시 검출')
ax.tick_params(axis='x',rotation=35);ax.grid(axis='y',alpha=.2)
fig.tight_layout();plt.show()
print('기준 민감도: 5프레임, 변 증가 > 0.05mm는 고정')
for mode in ['16','16-1-7','16-1-8']:
    print(mode,{str(t)+' mm':len(set(h[0] for h in detect(data[mode],threshold=t)[0])) for t in [.005,.01,.02]})
''')
md('''## 6. 실제 수동 실행 기록과의 일치
사용자가 기본값으로 인식한 최근 실행은 로그에 힘 **3.01099992**로 저장되어 있었다. 시작 프레임 1, dt 0.001, 반복 25회는 같았다. 기존 슬라이더로 값을 맞추면서 생긴 차이일 가능성이 있으나 원인은 추측이다.

그 힘으로 별도 재현한 결과와 실제 저장 기록의 **10, 20, …, 200프레임 20개 상태가 모두 비트 단위로 일치**했다. 따라서 사용자 실행과 무관한 다른 메시를 분석한 것은 아니다. 다만 16의 강한 장시간 완전 고정이라는 서술 자체는 이 기록에서도 확인되지 않았다. 표시한 502 주변이 사용자가 지목한 위치와 다른 경우에는 화면상 위치를 더 확인해야 한다.''')
code('''print(json.loads((ROOT/'manual_match.json').read_text()))
fig,ax=plt.subplots(figsize=(10,3.7))
for mode,x,c in [('힘 3',data['16'],'black'),('실제 기록의 힘 3.011',data['manual_force'],'#2467b2')]:
    y=np.linalg.norm(np.diff(x.astype(float),axis=0),axis=2)*1000
    ax.plot(np.arange(1,201),y[:,502],label=mode,c=c)
ax.set(xlim=(150,200),ylim=(0,.2),xlabel='프레임',ylabel='502의 프레임별 이동 (mm)',title='실제 실행도 같은 부근에서 느려진다')
ax.legend();ax.grid(alpha=.2);fig.tight_layout();plt.show()
''')
md('''## 7. GUI 변경과 사용법
좌측 작업실의 힘, dt, 마찰, 반복 횟수를 **직접 숫자를 쓰는 입력란과 − / + 버튼**으로 변경했다. 힘은 0.1, dt는 0.0001초, 마찰은 0.01, 반복은 1씩 조절한다. Ctrl을 누르면 각각 1, 0.001초, 0.1, 10 단위다. 입력한 소수가 숨겨지지 않도록 유효숫자 7자리로 표시한다.

기존처럼 **설정 적용 + 초기화**를 눌러야 새 실험에 반영된다. dt≤0, 비정상 숫자, 음수 마찰, 반복 범위 오류는 기존 적용 검사를 유지한다. 시작 프레임 기본값 1도 유지했다.

Release 빌드와 실제 창에서 ± 버튼, 키보드 숫자 입력, 적용 후 설정 저장을 확인했다. 실행 파일은 MADYPG/bin의 mesh2yarns_projection.exe, mesh2yarns.exe, mesh2yarns_debug.exe에 반영했다.

## 해석 범위와 다음 단계
- 이 보고서는 **걸린 후보 위치와 원인을 검증**한 것이며, 새 물리 해결 설정을 추가하지 않았다.
- 16 정점 502의 원인과 16-1의 fraction=0 고정 원인은 구별해야 한다.
- 16-1-8의 짧은 미세 이동은 검출됐지만 같은 내부 원인인지는 별도 단계 추적이 필요하다.
- 국소 보정을 없애는 대신 천 제약과 충돌 보정이 양립하도록 바꾸는 방향이 필요하다. SDF 접촉 여유/페널티와 면 제약의 상호작용도 별도 변인으로 검증해야 한다.

## 근거 파일
저장 좌표 출처와 SHA-256은 `sources.json`, 원인 대조는 `ablation.json`, 수동 실행 일치는 `manual_match.json`에 기록했다. `stages.csv`는 170~190프레임의 내부 단계, `vertex_trace.csv`는 정점별 보정 횟수다.

코드: `MADYPG/src/mesh/SweptFaceContact.h`의 `pass()`와 `limitMotion()`, `PositionBasedRigidBodyDynamics.cpp`의 `velocitySolve_ParticleRigidBodyContactConstraint()`, `CubicSDFCollisionDetection.cpp`의 `collisionTest()`.

재현 및 분석 스크립트: `experiments/2026-12-10/early_snag/`. 진단 클래스는 별도 복사본이며, 원래 물리 헤더에는 변경을 넣지 않았다.''')

# Execute every code cell, capture the actual output and plots, then serialize nbformat 4.
os.chdir(O);scope={'__name__':'__main__'};count=0;fig_count=0;active=[]
def capture_show(*args,**kwargs):
 global fig_count
 for number in plt.get_fignums():
  fig=plt.figure(number);b=io.BytesIO();fig.savefig(b,format='png',bbox_inches='tight',dpi=125);fig_count+=1
  (P/f'notebook_figure_{fig_count}.png').write_bytes(b.getvalue())
  active.append({'output_type':'display_data','data':{'image/png':base64.b64encode(b.getvalue()).decode()},'metadata':{}});plt.close(fig)
plt.show=capture_show
for cell in cells:
 if cell['cell_type']!='code':continue
 count+=1;cell['execution_count']=count;active=cell['outputs'];buf=io.StringIO()
 with contextlib.redirect_stdout(buf):exec(compile(cell['source'],f'cell_{count}','exec'),scope)
 if buf.getvalue():active.append({'output_type':'stream','name':'stdout','text':buf.getvalue()})
nb={'nbformat':4,'nbformat_minor':5,'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},'language_info':{'name':'python','version':'3.13'}},'cells':cells}
for i,c in enumerate(cells):c['id']=f'early-snag-{i:03d}'
(O/'16_초기걸림_원인과_설정비교.ipynb').write_text(json.dumps(nb,ensure_ascii=False,indent=1),encoding='utf8')
def markdown(s):
 import re
 out=[]
 for para in s.split('\n\n'):
  para=html.escape(para);para=re.sub(r'\*\*(.*?)\*\*',r'<strong>\1</strong>',para);para=re.sub(r'`(.*?)`',r'<code>\1</code>',para)
  if para.startswith('#'):
   level=min(len(para)-len(para.lstrip('#')),4);out.append(f'<h{level}>'+para[level:].strip()+f'</h{level}>')
  else:out.append('<p>'+para.replace('\n','<br>')+'</p>')
 return '\n'.join(out)
parts=['<!doctype html><html lang="ko"><meta charset="utf-8"><title>16 초기 걸림 분석</title><style>body{font-family:"Malgun Gothic",sans-serif;max-width:1150px;margin:40px auto;padding:20px;line-height:1.8;color:#222}h1{font-size:30px}h2{margin-top:48px}img{max-width:100%;height:auto}pre{white-space:pre-wrap;background:#f6f6f6;padding:14px;font-size:13px}details{margin:14px 0}code{background:#f4f4f4}strong{font-weight:700}</style>']
for c in cells:
 if c['cell_type']=='markdown':parts.append(markdown(c['source']))
 else:
  parts.append('<details><summary>계산 코드 보기</summary><pre>'+html.escape(c['source'])+'</pre></details>')
  for o in c['outputs']:
   if o['output_type']=='stream':parts.append('<pre>'+html.escape(o['text'])+'</pre>')
   else:parts.append('<img alt="실제 계산 결과 그림" src="data:image/png;base64,'+o['data']['image/png']+'">')
parts.append('</html>');(O/'16_초기걸림_원인과_설정비교.html').write_text('\n'.join(parts),encoding='utf8')
print(json.dumps({'notebook':str(O/'16_초기걸림_원인과_설정비교.ipynb'),'executed_code_cells':count,'figures':fig_count},ensure_ascii=False))
