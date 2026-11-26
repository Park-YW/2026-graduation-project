from pathlib import Path
import nbformat as nbf,textwrap,json,shutil
H=Path(__file__).parent;P=H/'package';shutil.copy2(H/'geometry.py',P/'geometry.py')
c=[]
def md(t):c.append(nbf.v4.new_markdown_cell(textwrap.dedent(t).strip()))
def code(t):c.append(nbf.v4.new_code_cell(textwrap.dedent(t).strip()))
md('''# 발끝 관통 시작 직전부터 16번 적용
- **주 실험: 원본 342 종료 상태 저장 → 343부터 16번 적용 → 500까지 추적**
- 추가 비교: 원본 475 종료 상태 → 476부터 적용
- 같은 조건: force 3.0 / dt 0.001초 / 위치 보정 25회
- 기존 498 실험과 별도 보관. 실제 C++ 생산 코드로 실행한 결과.

**핵심 결과:** 342에서 켜면 발끝의 지속적인 노출은 막음. 발가락 주변 관통 정점 2개와 초기화 시 큰 위치 이동은 남음.
''')
code('''from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from IPython.display import display,Markdown,HTML
from geometry import front_distance
BASE=Path.cwd()
z=np.load(BASE/'states.npz')
metrics=pd.read_csv(BASE/'metrics.csv')
trace=pd.read_csv(BASE/'tip_trace.csv')
motion=pd.read_csv(BASE/'motion.csv')
points=pd.read_csv(BASE/'point_history.csv')
report=json.loads((BASE/'summary.json').read_text(encoding='utf8'))
foot=z['obstacle_vertices'];foot_faces=z['obstacle_faces'];faces=z['mesh_faces']
tip=foot[np.argmin(foot[:,0])]
plt.rcParams['font.family']='Malgun Gothic'
plt.rcParams['axes.unicode_minus']=False
pd.set_option('display.max_columns',20)
def state(start,branch,frame,field='position'):
    return z[f'at{start}_{branch}_{frame}_{field}']
print('발끝 정점:',report['tip_vertex'],'/ 위치(mm):',tip*1000)
''')
md('''## 1. 시작 시점은 어떻게 찾았나
- 발에서 가장 앞쪽인 정점 198을 기준으로 **앞뒤 방향의 직선과 천 삼각형의 실제 교차** 계산
- 양수: 천이 발끝보다 앞 / 음수: 발끝이 천을 통과해 앞으로 나옴
- 0~500 전 프레임 검색. **500까지 계속 이어지는 마지막 관통 구간의 시작은 343**
- 초기 26~27, 29~94에도 일시적 발끝 노출이 있음. 95~342에는 다시 덮임.
- 앞서 사용한 천 전체의 최소 x 좌표 기준은 359에서 감지 → 실제 면의 통과보다 16프레임 늦음.
- 한 발끝 지점의 앞뒤 거리이며, 모든 발가락의 노출 면적을 뜻하지 않음.
''')
code('''recomputed=[]
for frame in range(501):
    distance,face=front_distance(z[f'baseline_{frame}_position'],faces,tip)
    recomputed.append((frame,distance*1000,face))
scan=pd.DataFrame(recomputed,columns=['프레임','천이_발끝보다_앞인거리_mm','천_면'])
last_covered=int(scan[scan.천이_발끝보다_앞인거리_mm>=0].프레임.max())
assert last_covered==342
assert (scan[scan.프레임>=343].천이_발끝보다_앞인거리_mm<0).all()
display(scan[scan.프레임.between(338,346)].round(6))
fig,ax=plt.subplots(1,2,figsize=(13,4))
for a,limits in zip(ax,[(0,500),(334,350)]):
    q=scan[scan.프레임.between(*limits)]
    a.plot(q.프레임,q.천이_발끝보다_앞인거리_mm,'-o' if limits[0] else '-')
    a.axhline(0,color='gray');a.axvline(343,color='red',ls='--')
    a.set(xlabel='프레임',ylabel='천이 발끝보다 앞인 거리 (mm)',title='전체 기록' if limits[0]==0 else '관통 시작 확대')
plt.tight_layout();plt.show()
''')
md('''## 2. 면이 먼저 뚫리지만 세 정점은 여전히 바깥
- 시작 면: 2397 / 정점: 13, 17, 18 (번호는 0부터)
- 원본 343에서 발끝이 천 면을 통과
- 세 정점의 발 SDF는 모두 양수 → 정점 검사만으로 놓치는 사례
''')
code('''ids=faces[2397]
assert ids.tolist()==[13,17,18]
rows=[]
for frame in [342,343,344,345]:
    folder='checkpoint' if frame==342 else f'original_{frame}'
    d=z['at342_checkpoint_sdf'].ravel() if frame==342 else state(342,'original',frame,'sdf').ravel()
    for vid in ids:rows.append({'프레임':frame,'정점':int(vid),'SDF_mm':d[vid]*1000})
display(pd.DataFrame(rows).round(6))
assert np.all(state(342,'original',343,'sdf').ravel()[ids]>0)
''')
md('''## 3. 같은 입력인지와 원본 재현 검증
- 위치·속도·이전 위치·가속도·질량·접촉 누적값·시간 동일
- 천 제약의 기준 행렬 복원
- 원본 재실행과 첫 3프레임 기록용 원본: 위치·속도 등 차이 0
- 두 적용 시점 모두 원본 500 위치가 이전 GUI 저장과 정확히 일치
- 위 검증은 C++ 실행 후 분석 스크립트에서 확인. 체크포인트 원본 ZIP 동봉.
''')
code('''display(pd.DataFrame([{'저장 프레임':r['fork'],'입력 항목 모두 동일':all(r['same_state'].values()),'원본 재실행 최대 차이':r['replay_error'],'이전 GUI 500 위치 차이':r['gui500_error'],'초기화 최대 이동_mm':r['initialization_max_shift_mm'],'시작 시 기존 관통 수':r['common_inside']} for r in report['experiments']]).round(6))
for f in range(476,501):assert np.array_equal(state(342,'original',f),state(475,'original',f))
print('두 실험의 원본 476~500 위치 배열도 정확히 일치')
''')
md('''## 4. 켠 직후 1~3프레임 및 500프레임 결과
- 발끝 거리와 전체 관통 정점 수를 함께 확인
- 전체 최소 SDF는 특정 발끝 거리와 다른 값
- SDF 격자 밖 정점은 측정 불가로 별도 표기
''')
code('''selected=[]
for start in [342,475]:
    q=metrics[(metrics.fork_frame==start)&metrics.branch.isin(['original','mode16'])&metrics.frame.isin([start+1,start+2,start+3,500])].copy()
    q['최소_SDF_mm']=q.min_sdf_m*1000
    q['발끝_앞의_천거리_mm']=[front_distance(state(start,b,f),faces,tip)[0]*1000 for b,f in zip(q.branch,q.frame)]
    selected.append(q)
comparison=pd.concat(selected)
display(comparison[['fork_frame','branch','frame','발끝_앞의_천거리_mm','inside_vertices','최소_SDF_mm','invalid_sdf_vertices']].round(6))
comparison.to_csv(BASE/'핵심_비교표.csv',index=False,encoding='utf-8-sig')
fig,axs=plt.subplots(1,2,figsize=(13,4))
for ax,start in zip(axs,[342,475]):
    for branch in ['original','mode16']:
        q=trace[(trace.branch==branch)&((trace.fork==start)|(trace.branch=='original'))&trace.frame.ge(start+1)]
        ax.plot(q.frame,q.front_distance_mm,label='원본' if branch=='original' else '16번')
    ax.axhline(0,color='gray');ax.set(title=f'{start} 종료 상태에서 분기',xlabel='프레임',ylabel='천이 발끝보다 앞인 거리 (mm)');ax.legend()
plt.tight_layout();plt.show()
''')
md('''## 5. 위치·속도와 초기화 영향
- 추적 정점: 해당 시작 상태의 가장 앞 정점과 앞쪽 35 mm 구간에서 가장 깊게 들어간 정점
- 위치 XYZ, 속도 XYZ, 이동 거리, 속력은 `point_history.csv`에 전체 프레임 기록
- 초기화: 342에서 최대 15.556 mm / 475에서 최대 30.734 mm 이동
- 실제 코드의 `initialize()` 위치 보정 5회를 포함한 결과. 순수한 한 프레임 충돌 처리 효과와 구분.
''')
code('''display(points[((points.start==342)&points.frame.isin([343,344,345,500]))|((points.start==475)&points.frame.isin([476,477,478,500]))].round(5))
# 첫 프레임 안에서 충돌 처리 전/후에 바뀌는 거리
stage_rows=[]
for start in [342,475]:
    for b in ['original','mode16']:
        for it in range(26):
            for side in ['before','after']:
                x=z[f'at{start}_{b}_{start+1}_it{it}_{side}_position']
                stage_rows.append(dict(start=start,branch=b,iteration=it,side=side,tip_distance_mm=front_distance(x,faces,tip)[0]*1000))
stages=pd.DataFrame(stage_rows);stages.to_csv(BASE/'첫프레임_처리단계.csv',index=False,encoding='utf-8-sig')
display(stages[stages.iteration.isin([0,1,25])].round(6))
''')
md('''## 6. 천 전체가 멈춘 것인가
- 프레임 사이 실제 위치 변화로 확인
- 움직인 정점: 0.0001 mm보다 이동이 큰 정점
- 관통 상태에서 거의 움직이지 않는 정점은 별도 표시
- 저장 속도는 마지막 접촉 처리 후 값. 실제 프레임 이동량과 같다고 가정하지 않음.
''')
code('''display(motion[motion.frame.isin([343,344,345,400,476,477,478,500])].round(6))
for start in [342,475]:
    x=state(start,'mode16',500);prev=state(start,'mode16',499);d=state(start,'mode16',500,'sdf').ravel();v=state(start,'mode16',500,'velocity');ids=np.flatnonzero(d<0)
    display(Markdown(f'**{start}에서 켠 16번: 500프레임에 남은 관통 정점**'))
    display(pd.DataFrame({'정점':ids,'SDF_mm':d[ids]*1000,'직전대비_이동_mm':np.linalg.norm(x[ids]-prev[ids],axis=1)*1000,'저장_속력_mps':np.linalg.norm(v[ids],axis=1)}).round(6))
''')
md('''## 7. 실제 발가락 부위 확대
- 같은 카메라·같은 범위
- 회색: 발 / 파랑: 천 / 빨강: 기준 발끝 / 주황: 관통 정점
- 빨강 점은 위치 확인용으로 앞에 표시함. 그림의 가림만으로 안팎을 판정하지 않음.
''')
code('''from mpl_toolkits.mplot3d.art3d import Poly3DCollection
fig=plt.figure(figsize=(15,9))
cases=[('공통 342',z['at342_checkpoint_position'],z['at342_checkpoint_sdf']),('원본 343',state(342,'original',343),state(342,'original',343,'sdf')),('16번 343',state(342,'mode16',343),state(342,'mode16',343,'sdf')),('원본 500',state(342,'original',500),state(342,'original',500,'sdf')),('342에서 켠 16번 · 500',state(342,'mode16',500),state(342,'mode16',500,'sdf')),('475에서 켠 16번 · 500',state(475,'mode16',500),state(475,'mode16',500,'sdf'))]
ft=foot[foot_faces];fm=np.any(ft[:,:,0]<tip[0]+.075,axis=1)
for idx,(title,x,d) in enumerate(cases,1):
    ax=fig.add_subplot(2,3,idx,projection='3d',computed_zorder=False)
    cm=np.any(x[faces][:,:,0]<tip[0]+.075,axis=1)
    ax.add_collection3d(Poly3DCollection(ft[fm],facecolor='#aaaaaa',edgecolor='#aaaaaa',alpha=.45,linewidth=.15))
    ax.add_collection3d(Poly3DCollection(x[faces[cm]],facecolor='#389ec5',edgecolor='#17617b',alpha=.5,linewidth=.5))
    ax.scatter(*tip,c='red',s=35,zorder=20)
    ids=np.flatnonzero((d.ravel()<0)&(x[:,0]<tip[0]+.075))
    ax.scatter(x[ids,0],x[ids,1],x[ids,2],c='darkorange',s=18,zorder=20)
    ax.set(xlim=(tip[0]-.015,tip[0]+.075),ylim=(-.07,.02),zlim=(-.055,.04),title=title)
    ax.set_box_aspect((1,1,1));ax.view_init(25,-70);ax.set_axis_off()
plt.tight_layout();fig.savefig(BASE/'발끝_비교.png',dpi=160);plt.show()
''')
md('''### 회전하며 확인하기
- 아래 `show(342,500)`의 프레임을 343~500으로 변경 가능
- 추가 비교는 `show(475,500)`
''')
code('''import plotly.graph_objects as go
from plotly.subplots import make_subplots
def show(start=342,frame=500):
    fig=make_subplots(rows=1,cols=2,specs=[[{'type':'scene'},{'type':'scene'}]],subplot_titles=['원본',f'{start}에서 켠 16번'])
    for col,b in enumerate(['original','mode16'],1):
        x=state(start,b,frame)
        for vertices,tri,color,opacity,name in [(foot,foot_faces,'gray',.3,'발'),(x,faces,'#389ec5',.7,'천')]:
            fig.add_trace(go.Mesh3d(x=vertices[:,0],y=vertices[:,1],z=vertices[:,2],i=tri[:,0],j=tri[:,1],k=tri[:,2],color=color,opacity=opacity,name=name,showlegend=col==1),row=1,col=col)
        fig.add_trace(go.Scatter3d(x=[tip[0]],y=[tip[1]],z=[tip[2]],mode='markers',marker=dict(color='red',size=4),showlegend=False),row=1,col=col)
    scene=dict(aspectmode='cube',xaxis=dict(range=[float(tip[0]-.015),float(tip[0]+.075)]),yaxis=dict(range=[-.07,.02]),zaxis=dict(range=[-.055,.04]))
    fig.update_layout(height=520,scene=scene,scene2=scene,margin=dict(l=0,r=0,t=40,b=0))
    display(HTML(fig.to_html(full_html=False,include_plotlyjs=True)))
show(342,500)
''')
md('''## 결론
- 원본의 500프레임까지 이어지는 발끝 관통: **343부터 시작**
- 342 종료 상태에서 16번 적용: 해당 발끝은 500까지 바깥으로 나오지 않음
- 500 기준 발끝 앞의 천 거리: 원본 **−39.223 mm**, 16번 **+1.820 mm**
- 발가락 주변 관통 정점 **2개 유지**. 전체 관통 해결로 해석할 수 없음
- 초기화 최대 이동 **15.556 mm**. 초기화로 모양이 바뀌는 영향 포함
- 475에서 켜도 해당 발끝은 다시 덮지만, 관통 **6개**·SDF 격자 밖 **4개**가 500에 남음
- 천 전체의 정지는 아님. 남은 일부 관통 정점은 위치 변화가 거의 없어 추가 검토 필요

재실행: 이 노트북과 `states.npz`, CSV, `geometry.py`를 같은 폴더에 두고 모두 실행. 실제 C++ 재계산 명령은 `먼저_읽기.txt` 참고.
''')
nb=nbf.v4.new_notebook(cells=c,metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},'language_info':{'name':'python','version':'3.13'}})
nbf.write(nb,P/'발끝_관통시작_비교.ipynb')
print('Created',len(c),'cells')

# Keep the requested appended visualizations when regenerating this notebook.
import runpy
runpy.run_path(str(H/"append_frame_players.py"),run_name="__main__")
