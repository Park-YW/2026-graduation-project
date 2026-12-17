from pathlib import Path
import numpy as np,json,io,base64,contextlib,html,os
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path(__file__).resolve().parent;R=P.parents[2];D=R/'MADYPG/collision_evidence_20261113'
O=Path(__file__).resolve().parents[3]/'research-output/현재 연구/05_걸림대안/12.10_16-1_초기걸림';O.mkdir(parents=True, exist_ok=True)
base=np.load(R/'experiments/2026-12-04/review/alternatives/start1_16-1/positions.npy')[:251]
manual=np.concatenate([base[:1],np.stack([np.load(P/'manual'/f'position_{i}.npy') for i in range(1,251)])])
release=np.concatenate([base[:1],np.stack([np.load(P/'release1622'/f'position_{i}.npy') for i in range(1,101)])])
np.savez_compressed(O/'좌표자료.npz',base=base,manual=manual,release=release,faces=np.load(D/'snapshot_000001/mesh_faces.npy').reshape(-1,3),obstacle=np.load(D/'obstacle_vertices.npy').reshape(-1,3),obstacle_faces=np.load(D/'obstacle_faces.npy').reshape(-1,3))
for f in ['intervals.json','manual_intervals.json','verification.json','mode_comparison.json','comparison_tracks.npz']:(O/f).write_bytes((P/f).read_bytes())
for f in ['stages.csv','vertex_trace.csv','clip_events.csv']:(O/f).write_bytes((P/'staged'/f).read_bytes())
for f in ['vertex_trace.csv','clip_events.csv']:(O/('manual_'+f)).write_bytes((P/'manual'/f).read_bytes())
cells=[]
def md(s):cells.append({'cell_type':'markdown','metadata':{},'source':s})
def code(s):cells.append({'cell_type':'code','metadata':{},'execution_count':None,'source':s,'outputs':[]})
md('''# 16-1의 초기 걸림 — 정점 1622와 1625
2026.12.10 / 시작 프레임 1 / dt 0.001초 / 반복 25회

**이 노트북은 16-1을 대상으로 다시 조사한 결과다. 앞선 16의 정점 502 분석과 구별한다.**

## 확인한 현상
- **정확한 힘 3:** 정점 1622는 **35~66프레임, 32프레임 연속 완전 정지**한다. 이웃 1623과의 변 길이는 **13.49 → 17.31mm**, 약 **28.4%** 증가한다.
- **실제 수동 실행 기록의 힘 3.011:** 정점 1622와 1625는 **38~159프레임, 122프레임 연속 완전 정지**한다. 정점 1622와 이웃 1618 사이 변 길이는 그동안 **12.17mm 증가**한다.
- **원인:** 각 검사에서 이동 허용 비율 `fraction`이 0이 되어, 표면을 따라가는 이동까지 통째로 취소된다.

정점 번호는 C++/NumPy의 0부터 시작하는 번호다. ‘완전 정지’는 세 좌표가 직전 프레임과 비트 단위로 같다는 뜻이다. 미세 이동 기준을 쓰지 않았다.

기본 조건을 힘 3으로 맞춘 결과와 실제 기록의 값을 분리했다. 실제 기록의 힘은 슬라이더 조작 중 생긴 차이일 가능성이 있지만 입력 과정 자체는 확인하지 않았다.''')
code('''from pathlib import Path
import numpy as np,pandas as pd,json
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
plt.rcParams.update({'font.family':'Malgun Gothic','axes.unicode_minus':False,'figure.dpi':110})
ROOT=Path.cwd()
if not (ROOT/'좌표자료.npz').exists():raise FileNotFoundError("좌표자료.npz가 있는 폴더에서 노트북을 실행하세요.")
d=np.load(ROOT/'좌표자료.npz');X=d['base'].astype(float);M=d['manual'].astype(float);Q=d['release'].astype(float);F=d['faces'].astype(int)
checks=json.loads((ROOT/'verification.json').read_text());intervals=json.loads((ROOT/'intervals.json').read_text())
trace=pd.read_csv(ROOT/'vertex_trace.csv');events=pd.read_csv(ROOT/'clip_events.csv');stages=pd.read_csv(ROOT/'stages.csv')
assert checks['baseline_250_equal'] and checks['manual_all_equal'] and checks['staged100_equal'] and checks['ablation_before35_equal']
print('진단 실행 ↔ 원래 16-1: 250프레임 모두 일치')
print('실제 수동 실행 2회 ↔ 힘 3.011 재현:',checks['manual_samples'],'개 저장 상태 모두 일치')
print('대조 실험은 34프레임까지 같은 상태: 확인')
''')
md('''## 1. 어디가 붙잡히는가
빨간 점이 정점 **1622**, 주황색이 함께 멈추는 **1625**, 파란색이 계속 움직이는 이웃 **1623**이다. 전체 위치와 주변 면을 같이 표시했다. 각 점은 실 한 가닥이 아니라 베이스 메시의 정점이다.''')
code('''E=np.unique(np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]),axis=1),axis=0)
fig=plt.figure(figsize=(12,5));ax=fig.add_subplot(121,projection='3d')
foot=d['obstacle']*1000;OF=d['obstacle_faces'].astype(int)
ax.add_collection3d(Poly3DCollection(foot[OF],facecolor='#bbbbbb',alpha=.10,edgecolor='none'))
for edge in E:
    p=X[50,edge]*1000;ax.plot(*p.T,c='#555555',lw=.25,alpha=.3)
for v,c in [(1622,'#c63535'),(1625,'#d58025')]:
    p=X[50,v]*1000;ax.scatter(*p,c=c,s=55)
p=X[50,1622]*1000;ax.text(p[0],p[1],p[2]+12,'1622',color='#c63535')
lo=np.minimum(foot.min(0),X[50].min(0)*1000);hi=np.maximum(foot.max(0),X[50].max(0)*1000)
ax.set(xlim=(lo[0],hi[0]),ylim=(lo[1],hi[1]),zlim=(lo[2],hi[2]),title='50프레임: 전체 위치',xlabel='X (mm)',ylabel='Y (mm)',zlabel='Z (mm)');ax.set_box_aspect(hi-lo);ax.view_init(23,-75)
ax=fig.add_subplot(122,projection='3d');ff=F[np.any(np.isin(F,[1622,1625]),axis=1)]
ax.add_collection3d(Poly3DCollection(X[50,ff]*1000,facecolor='#dddddd',edgecolor='#555555',alpha=.2))
for v,c in [(1622,'#c63535'),(1625,'#d58025'),(1623,'#2467b2')]:
    p=X[34:67,v]*1000;ax.plot(*p.T,c=c,label=str(v));ax.scatter(*p[16],c=c,s=55);ax.text(*p[16],str(v))
ax.set(title='주변 확대: 34~66프레임 경로',xlabel='X (mm)',ylabel='Y (mm)',zlabel='Z (mm)');ax.view_init(25,-65);ax.legend();fig.tight_layout();plt.show()
''')
md('''## 2. 주변이 이동하는 동안 1622의 좌표는 그대로다
35프레임의 갱신부터 66프레임의 갱신까지 32번의 위치 갱신이 모두 0이다. 따라서 기준 위치는 **34프레임**이다. 이 구간에는 움직이지 않도록 고정한 정점이 아니라, 질량이 있는 동적 정점이 충돌 제한으로 멈춰 있다.''')
code('''motion=np.linalg.norm(np.diff(X,axis=0),axis=2)*1000
edge=np.linalg.norm(X[:,1622]-X[:,1623],axis=1)*1000
fig,axs=plt.subplots(1,2,figsize=(12,4))
for v,c in [(1622,'#c63535'),(1623,'#2467b2')]:axs[0].plot(np.arange(1,251),motion[:,v],c=c,label=str(v))
axs[0].set(xlim=(25,75),ylim=(0,2.5),xlabel='프레임',ylabel='프레임별 이동 (mm)',title='1622는 35~66에서 완전 정지');axs[0].legend()
axs[1].plot(np.arange(251),edge,c='black');axs[1].scatter([34,66],edge[[34,66]],c='#c63535');axs[1].set(xlim=(25,75),ylim=(10,20),xlabel='프레임',ylabel='1622–1623 변 길이 (mm)',title='인접 변은 약 28.4% 증가')
for a in axs:a.axvspan(34,66,color='#eeeeee',zorder=-1);a.grid(alpha=.2)
fig.tight_layout();plt.show()
assert np.all(X[35:67,1622]==X[34:66,1622])
print('1622의 이동 합:',motion[34:66,1622].sum(),'mm')
print('1623의 이동 경로 합:',motion[34:66,1623].sum(),'mm')
print('변 길이:',edge[34],'→',edge[66],'mm / 증가율:',(edge[66]/edge[34]-1)*100,'%')
print(pd.DataFrame(intervals)[['vertex','start','end','duration','neighbor','growth_mm']].to_string(index=False))
''')
md('''## 3. 왜 멈추는가: 이동 비율이 0으로 잘린다
16-1은 위치 제약 반복 **5, 10, 15, 20, 25회 뒤에** 면 검사를 수행한다.

이동 비율은 다음과 같이 계산된다. 여기서 거리는 장애물 **분리 평면**까지의 거리이며 정점 SDF와 다르다.

`fraction = clamp((시작 거리 − 0.18mm) / (시작 거리 − 제안 위치 거리), 0, 1)`

35프레임의 첫 검사에서는 시작 거리 **0.176936mm**, 제안 위치 거리 **−0.265323mm**다. 분자는 음수이므로 fraction이 **0**이 된다. 이후 위치 갱신은 아래와 같다.

`새 위치 = 이전 위치 + 0 × (제안 위치 − 이전 위치)`

즉 **표면 쪽 이동뿐 아니라 옆으로 빠져나가는 이동까지 전부 취소**한다. 35프레임의 5번 검사에서 전부 0이 되어, 천 제약이 이동을 제안해도 프레임 끝의 좌표는 원래 위치에 남는다. 여기서 관여한 천 면은 **3823**, 장애물 면은 **1552**다.

정점 1622의 SDF는 약 **+1.51mm**인데도 걸릴 수 있다. 삼각형 전체에 대한 분리 평면 제한이므로 ‘정점이 발 내부라서만 멈춘다’고 설명하면 안 된다.''')
code('''ev=events[(events.frame==35)&(events.vertex==1622)&(events.fraction==0)]
print(ev.to_string(index=False))
v=stages[(stages.frame==35)&(stages.vertex==1622)]
origin=v[v.phase=='frame_start'][['x','y','z']].to_numpy()[0]
fig,axs=plt.subplots(1,2,figsize=(12,4))
for phase,label,c in [('before_face','면 검사 직전','#2467b2'),('after_face','이동 제한 직후','#c63535')]:
    z=v[v.phase==phase];dist=np.linalg.norm(z[['x','y','z']].to_numpy()-origin,axis=1)*1000
    axs[0].plot(z.iteration,dist,'o-',c=c,label=label)
axs[0].set(xlabel='위치 제약 반복 번호',ylabel='프레임 시작점에서 거리 (mm)',title='이동을 제안해도 매번 원위치');axs[0].legend()
z=trace[(trace.vertex==1622)&trace.frame.between(30,70)]
axs[1].plot(z.frame,z.zeros,c='black');axs[1].set(xlabel='프레임',ylabel='이동 비율 0인 검사 횟수',title='한 프레임의 다섯 검사 모두 0');axs[1].axvspan(35,66,color='#eeeeee',zorder=-1)
for a in axs:a.grid(alpha=.2)
fig.tight_layout();plt.show()
''')
md('''## 4. 원인 대조: 1622의 이동 제한만 해제
34프레임까지는 기준 실행과 모든 정점의 좌표가 같았다. **35프레임부터 정점 1622의 fraction 적용만 생략**했고, 밀어내기·다른 정점의 제한·힘·천 제약·SDF 처리는 그대로 두었다.

34→66프레임에서 정점 1622의 이동 경로 합은 **0 → 77.88mm**가 됐다. 이것으로 정지의 직접 원인이 해당 이동 제한임을 확인했다. 경로 합은 매 프레임 이동 거리의 합이며 시작점과 끝점 사이의 직선 거리가 아니다.

**이 대조는 해결책이 아니다.** 충돌 제한을 제거하면 관통을 허용할 수 있다. 실제 설정이나 생산 물리 코드에는 해제 동작을 추가하지 않았다.''')
code('''fig,axs=plt.subplots(1,2,figsize=(12,4))
for name,x,c in [('원래 16-1',X,'black'),('35부터 1622의 이동 제한 해제',Q,'#c63535')]:
    axs[0].plot(np.arange(34,81),np.linalg.norm(x[34:81,1622]-x[34,1622],axis=1)*1000,label=name,c=c)
    e=np.linalg.norm(x[:,1622]-x[:,1623],axis=1)*1000;axs[1].plot(np.arange(34,81),e[34:81],label=name,c=c)
axs[0].set(title='이동 제한 해제 후 정지가 풀린다',ylabel='34프레임 위치에서 거리 (mm)')
axs[1].set(title='이웃과의 거리도 다른 경로를 따른다',ylabel='1622–1623 변 길이 (mm)')
for a in axs:a.set_xlabel('프레임');a.legend(fontsize=8);a.grid(alpha=.2)
fig.tight_layout();plt.show()
print('대조 실행의 34프레임 이전 좌표 일치:',checks['ablation_before35_equal'])
print('34→66프레임 경로 합 (mm):',checks['base1622_travel_34_66_mm'],checks['released1622_travel_34_66_mm'])
''')
md('''## 5. 실제 사용 기록에서는 122프레임 동안 정지했다
최근 16-1 수동 실행 두 개는 힘이 **3.01099992**였다. 이 값을 재현한 실행이 실제 저장된 50개 상태와 모두 일치했다. 아래의 정확한 시작·종료 프레임은 매 프레임을 저장한 재현에서 측정한 것이다.

정점 1622와 1625는 38~159프레임에서 122회 연속 정지한다. 실제 조건의 시작 정지에서는 **천 면 3823과 장애물 면 1967**이 관여했으며, 38프레임의 5번 검사 모두 fraction=0이었다. 이후에도 200프레임 이전에 정지가 다시 나타난다. **힘 3의 짧게 풀렸다 다시 걸리는 결과와, 힘 3.011의 오래 지속되는 결과를 섞지 않았다.** 작은 힘 차이가 접촉 분기와 이후 경로를 바꾸므로 이 사례에서는 지속 시간이 크게 달랐다.''')
code('''m_intervals=json.loads((ROOT/'manual_intervals.json').read_text())
print(pd.DataFrame(m_intervals).to_string(index=False))
fig,axs=plt.subplots(1,2,figsize=(12,4))
for label,x,c in [('힘 3',X,'black'),('실제 기록의 힘 3.011',M,'#2467b2')]:
    pos=np.linalg.norm(x[:201,1622]-x[37,1622],axis=1)*1000;axs[0].plot(np.arange(201),pos,label=label,c=c)
edge=np.linalg.norm(M[:,1622]-M[:,1618],axis=1)*1000;axs[1].plot(np.arange(201),edge[:201],c='black')
axs[0].set(xlim=(30,200),ylim=(-.3,12),xlabel='프레임',ylabel='37프레임 위치에서 거리 (mm)',title='힘 3.011: 38~159프레임 같은 위치');axs[0].legend()
axs[1].set(xlim=(30,200),xlabel='프레임',ylabel='1622–1618 변 길이 (mm)',title='실제 실행: 정지 중 변이 12.17mm 증가')
for a in axs:a.axvspan(38,159,color='#eeeeee',zorder=-1);a.grid(alpha=.2)
fig.tight_layout();plt.show()
print('실제 조건의 변 길이:',edge[37],'→',edge[159],'mm')
me=pd.read_csv(ROOT/'manual_clip_events.csv')
print(me[(me.frame==38)&(me.vertex==1622)&(me.fraction==0)].to_string(index=False))
''')
md('''## 6. 이후 설정의 완전 정지 비교
이번에는 미세 이동이 아닌 **5프레임 이상 완전 정지**와, 같은 정지 구간의 **인접 변 증가 > 0.05mm**를 사용했다. 비교 범위는 힘 **3**, 시작 1, 1~200프레임이다. 이전 16 노트북의 ‘거의 정지’ 개수와 다를 수 있다.

16-1에서는 정점 1622, 1625, 724, 725가 검출됐다. 16-1-3/4/5에도 다른 정점에서 같은 형태의 정지와 늘어남이 나온다. 16-1-6/7/8, 16-2, 16-3에서는 이 기준의 완전 정지가 검출되지 않았다. **증상 비교이며, 다른 설정의 모든 사례까지 같은 내부 원인이라고 확정한 것은 아니다.**

특히 이전에 16-1-8에서 찾은 짧은 미세 이동은 ‘완전 정지’가 아니므로 이번 표에서는 0이다. 16-1-1/2의 0도 관통이 없다는 뜻은 아니다.''')
code('''rows=json.loads((ROOT/'mode_comparison.json').read_text());table=[]
for r in rows:
    table.append({'설정':r['mode'],'완전 정지+늘어남 정점 수':len(r['stuck_vertices']),'정점 번호':', '.join(map(str,r['stuck_vertices'])) or '없음','1622 정지 구간':', '.join(f"{e['start']}~{e['end']}" for e in r['stationary1622']) or '없음'})
print(pd.DataFrame(table).to_string(index=False))
fig,ax=plt.subplots(figsize=(11,3.7));ax.bar([r['설정'] for r in table],[r['완전 정지+늘어남 정점 수'] for r in table],color='#555555')
ax.set(ylabel='서로 다른 정점 수',title='힘 3, 1~200프레임: 완전 정지와 인접 변 증가');ax.tick_params(axis='x',rotation=35);ax.grid(axis='y',alpha=.2);fig.tight_layout();plt.show()
''')
md('''## 결론
**16-1에서 찾은 지점은 1622와 1625이며, 원인은 fraction=0에 의한 전체 이동 취소다.** 기존 16의 502 분석은 다른 설정·다른 현상이다.

수정 방향으로는 표면을 따라 움직이는 성분을 남기거나, 분리 평면과 검사 사이의 이전 위치 갱신을 재검토할 수 있다. 그러나 단순 해제는 관통 위험이 있어 해결안으로 채택하지 않았다. 이번 작업은 위치 탐색, 원인 대조, 시각화까지이며 새 물리 설정을 추가하지 않았다.

## 재현과 근거
- 좌표 자료, 내부 단계, 이동 제한 이벤트를 이 노트북과 같은 폴더에 포함했다. 코드 셀은 실행된 상태다.
- 기준 실행 및 대조: `experiments/2026-12-10/early_snag_16_1/`
- 기존 생산 설정별 좌표: `experiments/2026-12-04/review/alternatives/start1_*`
- 실제 실행: `MADYPG/debug_runs/session_1796872628349/run_0002`, `run_0003`
- 원인 코드: `MADYPG/src/mesh/SweptFaceContact.h`의 `pass()`와 `limitMotion()`
- `verification.json`: 생산 결과와 진단 결과 일치, 실제 실행 일치, 대조 이전 상태 일치
- `mode_comparison.json`: 다른 설정의 정지 구간과 원자료 경로. 같은 기준으로 재계산하는 스크립트는 위 실험 폴더의 `analyze.py`다.

노트북 재실행에는 NumPy, pandas, Matplotlib이 필요하다. HTML은 설치 없이 읽을 수 있다.''')
tail=(P.parent/'early_snag/make_notebook.py').read_text(encoding='utf8').split('# Execute every code cell, capture the actual output and plots, then serialize nbformat 4.')[1]
tail=tail.replace('16_초기걸림_원인과_설정비교','16-1_완전정지_원인과_설정비교').replace('16 초기 걸림 분석','16-1 완전 정지 분석')
exec(compile(tail,'notebook_execution','exec'))
