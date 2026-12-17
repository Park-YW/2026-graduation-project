from pathlib import Path
import json, shutil, textwrap
import nbformat as nbf
HERE=Path(__file__).resolve().parent
P=HERE/'package';R=HERE.parents[2]
cells=[]
def md(s):cells.append(nbf.v4.new_markdown_cell(textwrap.dedent(s).strip()))
def code(s):cells.append(nbf.v4.new_code_cell(textwrap.dedent(s).strip()))
md('''# 500프레임 부근: 같은 상태에서 원본과 16번 비교
- **498프레임 종료 상태 저장 → 499·500·501 비교**
- 이전 실험과 동일: force=3.0, dt=0.001초, 위치 보정 25회
- 499에서 새로 관통하는 정점 **42·50** 추적 (번호는 0부터)
- 498에는 다른 정점의 기존 관통이 있음. **16번을 중간에 켜는 실험**이며, 처음부터 켠 실험이 아님.
- 거리: 발 SDF의 부호 있는 거리. 양수=바깥, 음수=안쪽. 격자 밖 값은 따로 집계.

사용: 이 파일과 `data` 폴더를 함께 두고 **모두 실행**. 저장된 실제 C++ 결과를 분석함. C++ 재실행은 아래 선택 셀 사용.''')
code('''from pathlib import Path
import json, hashlib, subprocess, os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from IPython.display import display, Markdown
BASE = Path.cwd()
if not (BASE/'data/at498').exists():
    import zipfile
    manifest=json.loads((BASE/'data_manifest.json').read_text(encoding='utf8'))
    for name,meta in manifest.items():
        archive=BASE/name
        assert hashlib.sha256(archive.read_bytes()).hexdigest()==meta['sha256']
        with zipfile.ZipFile(archive) as z:
            assert all((BASE/n).resolve().is_relative_to(BASE.resolve()) for n in z.namelist())
            z.extractall(BASE)
assert (BASE/'data/at498').exists(), '노트북이 있는 폴더에서 실행하세요.'
DATA=BASE/'data/at498'
STATIC=BASE/'data/static'
plt.rcParams['font.family']='Malgun Gothic'
plt.rcParams['axes.unicode_minus']=False
pd.set_option('display.max_columns', 20)
def load(folder, field='position'):
    return np.load(DATA/folder/(field+'.npy'))
print('저장 프레임: 498 / 비교 프레임: 499, 500, 501')
''')
md('''## 1. 선택: 실제 C++ 물리 계산부터 다시 실행
- 기본값 False: 동봉된 결과로 분석 재실행
- True: Git 폴더의 실행 파일로 원본 498프레임 진행 후 두 방식 실행
- 실행 후 아래 모든 셀 재실행. 생산 코드의 `TimeStepController`, `SweptFaceContact`를 직접 사용.
- 빌드: Git 폴더에서 `cmake --build experiments/2026-11-26/build --config Release --target frame500_compare --parallel 4`
''')
code(r'''RUN_ENGINE=False
REPO=Path(os.environ.get('MADYPG_REPO') or next((p for p in (Path.cwd(), *Path.cwd().parents) if (p/'MADYPG/src').is_dir()), Path.cwd()))
if RUN_ENGINE:
    exe=REPO/'experiments/2026-11-26/build/Release/frame500_compare.exe'
    assert exe.exists(), '먼저 README의 빌드 절차를 실행하세요.'
    env=dict(os.environ, OMP_NUM_THREADS='1', OMP_DYNAMIC='FALSE')
    subprocess.run([str(exe),str(REPO/'MADYPG/collision_evidence_20261113'),str(DATA),'498','3'], env=env, check=True)
else:
    print('동봉된 실제 C++ 실행 결과 사용')
''')
md('''## 2. 입력 상태가 정말 같은지 확인
- 위치·속도·이전 위치·가속도·질량·접촉 누적값·시간 비교
- 천의 기준 모양 행렬도 복원: `constraint_state.csv`
- 원본을 한 번 더 복원해 재실행한 결과와 비교 → 기록용 코드의 영향 확인
''')
code('''names=['position.npy','velocity.npy','old_position.npy','last_position.npy','acceleration.npy','rest_position.npy','mass.npy','inv_mass.npy','sdf.npy','contacts.csv','state.json']
checks=[]
for name in names:
    hashes=[hashlib.sha256((DATA/p/name).read_bytes()).hexdigest() for p in ['checkpoint','original/input','mode16/input','original_check/input']]
    checks.append({'저장 항목':name,'세 분기 입력 동일':len(set(hashes))==1})
assert all(r['세 분기 입력 동일'] for r in checks)
display(pd.DataFrame(checks))
errors=[]
for frame in [499,500,501]:
    for field in ['position','velocity','old_position','last_position','acceleration']:
        errors.append(np.max(np.abs(load(f'original/frame_{frame}',field)-load(f'original_check/frame_{frame}',field))))
assert max(errors)==0
old_gui=np.load(STATIC/'gui500_mesh_position.npy')
gui_error=np.max(np.abs(load('original/frame_500')-old_gui))
assert gui_error==0
print(f'복원 재실행 차이: {max(errors):g} / 이전 GUI 500프레임 위치 차이: {gui_error:g} m')
''')
md('''## 3. 새로 관통한 정점 찾기
- 498에서 양수 → 원본 499에서 음수인 정점 전부 선택
- 결과가 좋은 정점만 골라내지 않음
''')
code('''before=load('checkpoint','sdf').ravel()
after=load('original/frame_499','sdf').ravel()
watch=np.flatnonzero((before>=0)&(before<1e100)&(after<0)).tolist()
assert watch==[42,50]
display(pd.DataFrame({'정점':watch,'498 거리(mm)':before[watch]*1000,'원본 499 거리(mm)':after[watch]*1000}))
rows=[]
x0=load('checkpoint')
for branch,frames in [('공통',[498]),('original',[499,500,501]),('mode16',[499,500,501])]:
    for frame in frames:
        folder='checkpoint' if branch=='공통' else f'{branch}/frame_{frame}'
        x,v,d=load(folder),load(folder,'velocity'),load(folder,'sdf').ravel()
        for i in watch:
            rows.append(dict(방식=branch,프레임=frame,정점=i,거리_mm=d[i]*1000,x_mm=x[i,0]*1000,y_mm=x[i,1]*1000,z_mm=x[i,2]*1000,vx_mps=v[i,0],vy_mps=v[i,1],vz_mps=v[i,2],이동거리_mm=np.linalg.norm(x[i]-x0[i])*1000,속력_mps=np.linalg.norm(v[i])))
points=pd.DataFrame(rows)
points.to_csv(BASE/'위치_속도_거리.csv',index=False,encoding='utf-8-sig')
display(points.round(4))
''')
code('''fig,axes=plt.subplots(2,3,figsize=(15,8))
for row,vid in enumerate(watch):
    for col,field in enumerate(['거리_mm','이동거리_mm','속력_mps']):
        ax=axes[row,col]
        for branch,color in [('original','#2266aa'),('mode16','#d65325')]:
            data=points[(points.정점==vid)&points.방식.isin(['공통',branch])].sort_values('프레임')
            ax.plot(data.프레임,data[field],'-o',label=branch,color=color)
        if col==0:ax.axhline(0,color='gray',lw=1)
        ax.set(title=f'정점 {vid} — {field}',xticks=[498,499,500,501],xlabel='프레임')
        ax.grid(alpha=.2);ax.legend()
fig.tight_layout();plt.show()
''')
md('''## 4. 한 프레임 안에서 언제 위치가 바뀌는지
- 초기화: 16번을 처음 켤 때 위치 보정 5회
- 0: 힘으로 다음 위치를 예측한 직후
- 1~25: 천의 위치 보정 직후
- 각 단계 before/after: 16번 충돌 처리 전후
- 이 구간의 속도는 아직 최종 속도가 아님. 마지막에 위치 차이로 속도 계산 후 기존 접촉 처리.
''')
code('''stage_rows=[]
for branch in ['original','mode16']:
    folders=[('입력',f'{branch}/input'),('힘 적용',f'{branch}/frame_499_forced'),('초기화 후',f'{branch}/frame_499_initialized')]
    folders += [(f'{i}:{side}',f'{branch}/stages/frame_499_iteration_{i}_{side}') for i in range(26) for side in ['before','after']]
    folders += [('프레임 종료',f'{branch}/frame_499')]
    for seq,(label,folder) in enumerate(folders):
        x,v,d=load(folder),load(folder,'velocity'),load(folder,'sdf').ravel()
        for vid in watch:
            stage_rows.append(dict(방식=branch,순서=seq,단계=label,정점=vid,거리_mm=d[vid]*1000,이동거리_mm=np.linalg.norm(x[vid]-x0[vid])*1000,속력_mps=np.linalg.norm(v[vid])))
stages=pd.DataFrame(stage_rows)
stages.to_csv(BASE/'499_단계별_변화.csv',index=False,encoding='utf-8-sig')
display(stages[stages.단계.isin(['입력','초기화 후','0:before','0:after','25:after','프레임 종료'])].round(4))
shift=np.linalg.norm(load('mode16/frame_499_initialized')-x0,axis=1)*1000
print(f'16번 초기화만으로 생긴 최대 위치 이동: {shift.max():.3f} mm')
fig,axs=plt.subplots(1,2,figsize=(13,4))
for ax,vid in zip(axs,watch):
    for branch in ['original','mode16']:
        q=stages[(stages.정점==vid)&(stages.방식==branch)]
        ax.plot(q.순서,q.거리_mm,label=branch)
    ax.axhline(0,color='gray');ax.set(title=f'정점 {vid}',xlabel='저장 단계 순서',ylabel='거리 (mm)');ax.legend()
plt.tight_layout();plt.show()
''')
md('''## 5. 발·천 확대 보기
- 회색: 발 / 파랑: 천 / 빨강: 정점 42 / 보라: 정점 50
- 아래 그림은 같은 카메라와 같은 범위
''')
code('''from IPython.display import Image
for label,name in [('공통 498','common498.png'),('원본 499','original499.png'),('16번 499','mode16_499.png')]:
    display(Markdown('**'+label+'**'));display(Image(filename=str(BASE/'figures'/name),width=480))
''')
md('''### 회전 가능한 실제 메시
- 마우스 드래그: 회전 / 휠: 확대
- 아래 함수의 프레임을 500 또는 501로 변경 가능
''')
code('''import plotly.graph_objects as go
from plotly.subplots import make_subplots
from IPython.display import HTML
foot=np.load(STATIC/'obstacle_vertices.npy').reshape(-1,3)
foot_faces=np.load(STATIC/'obstacle_faces.npy').reshape(-1,3)
faces=np.load(STATIC/'mesh_faces.npy').reshape(-1,3)
def show_mesh(frame=499):
    fig=make_subplots(rows=1,cols=2,specs=[[{'type':'scene'},{'type':'scene'}]],subplot_titles=['원본','16번'])
    for col,branch in enumerate(['original','mode16'],1):
        x=load(f'{branch}/frame_{frame}')
        for vertices,tri,color,opacity,name in [(foot,foot_faces,'gray',.28,'발'),(x,faces,'#3597ba',.75,'천')]:
            fig.add_trace(go.Mesh3d(x=vertices[:,0],y=vertices[:,1],z=vertices[:,2],i=tri[:,0],j=tri[:,1],k=tri[:,2],color=color,opacity=opacity,name=name,showlegend=col==1),row=1,col=col)
        fig.add_trace(go.Scatter3d(x=x[watch,0],y=x[watch,1],z=x[watch,2],mode='markers+text',text=[str(i) for i in watch],marker=dict(size=5,color=['red','purple']),showlegend=False),row=1,col=col)
    center=x0[watch].mean(0);r=.023
    scene=dict(aspectmode='cube',xaxis=dict(range=[center[0]-r,center[0]+r]),yaxis=dict(range=[center[1]-r,center[1]+r]),zaxis=dict(range=[center[2]-r,center[2]+r]))
    fig.update_layout(height=540,scene=scene,scene2=scene,margin=dict(l=0,r=0,t=40,b=0))
    display(HTML(fig.to_html(full_html=False,include_plotlyjs=True)))
show_mesh(499)
''')
md('''## 6. 정점은 바깥인데 삼각형 면은 발을 통과하는 실제 사례
- 원본 499프레임: 천 삼각형 9 / 정점 16·11·13 / 발 삼각형 1629
- 세 정점의 SDF가 모두 양수인지 재확인
- 별도 선분–삼각형 교차 계산으로 실제 교차점 확인
- 초록: 천 정점 / 빨강: 교차점 / 회색: 발 삼각형
''')
code('''w=json.loads((BASE/'summary.json').read_text(encoding='utf8'))['face_only_witness']
x=load('original/frame_499'); d=load('original/frame_499','sdf').ravel()
tri=x[faces[w['cloth_face']]]; obs=foot[foot_faces[w['foot_face']]]
assert np.all(d[faces[w['cloth_face']]]>0)
def segment_triangle(a,b,t):
    e=t[1]-t[0];f=t[2]-t[0];delta=b-a;q=a-t[0];h=np.cross(delta,f);det=np.dot(e,h)
    if abs(det)<1e-15:return None
    u=np.dot(q,h)/det;v=np.dot(delta,np.cross(q,e))/det;s=np.dot(f,np.cross(q,e))/det
    if 0<u<1 and 0<v and u+v<1 and 0<s<1:return a+s*delta
crossings=[]
for i in range(3):
    for a,b,t in [(tri[i],tri[(i+1)%3],obs),(obs[i],obs[(i+1)%3],tri)]:
        p=segment_triangle(a,b,t)
        if p is not None:crossings.append(p)
assert len(crossings)>=2
print('검출 교차점 수:',len(crossings))
display(pd.DataFrame({'정점':faces[w['cloth_face']],'발과 거리_mm':d[faces[w['cloth_face']]]*1000}))
display(Image(filename=str(BASE/'figures/face_only_witness.png'),width=650))
''')
md('''## 7. 전체 결과와 한계
- 정점 50: 원본에서 관통 / 16번에서는 바깥 유지
- 정점 42: 16번에서 더 깊게 들어감
- 초기화 최대 이동 28.748 mm → 순수한 다음 1프레임 보정과 구분 필요
- 격자 밖 정점을 성공으로 세지 않음
''')
code('''metrics=pd.read_csv(DATA/'metrics.csv')
metrics=metrics[metrics.branch.isin(['original','mode16'])].copy()
metrics['최소거리_mm']=metrics.min_sdf_m*1000
display(metrics[['branch','frame','inside_vertices','invalid_sdf_vertices','최소거리_mm']].round(4))
assert all(np.isfinite(load(f'{b}/frame_{f}')).all() for b in ['original','mode16'] for f in [499,500,501])
print('좌표는 모두 유한함. SDF 격자 밖은 거리 측정 불가이며 관통 여부 미판정.')
''')
md('''## 8. 실제 코드: 무엇이 다른가
- 원본: 위치 예측 → 천 모양 보정 → 속도 계산 → 정점과 발 충돌 → 속도 수정
- 16번: 위치 예측 뒤·천 보정 매회 **삼각형 충돌 처리 추가**
- 기존 원본 접촉 처리도 마지막에 계속 실행
- 아래는 저장소 실제 코드 발췌. `...`는 중간 줄 생략 표시.
''')
sources={}
paths={
 'original_point':('MADYPG/src/dependencies/PositionBasedDynamics/Simulation/DistanceFieldCollisionDetection.cpp',327,331),
 'original_velocity':('MADYPG/src/dependencies/PositionBasedDynamics/Simulation/Constraints.cpp',1872,1877),
 'hook':('MADYPG/src/mesh/PBDSimulation.cpp',568,582),
 'step':('MADYPG/src/dependencies/PositionBasedDynamics/Simulation/TimeStepController.cpp',125,128),
 'move':('MADYPG/src/mesh/SweptFaceContact.h',81,88),
 'limit':('MADYPG/src/mesh/SweptFaceContact.h',134,140),
 'init':('MADYPG/src/mesh/SweptFaceContact.h',127,133)}
# Locate dependency layout rather than assuming its directory name.
for key,(rel,a,b) in paths.items():
    path=R/rel
    if not path.exists():
        path=next((R/'MADYPG/src').rglob(Path(rel).name));rel=path.relative_to(R).as_posix()
    excerpt='\n'.join(path.read_text(encoding='utf-8-sig').splitlines()[a-1:b])
    sources[key]={'file':rel,'start':a,'end':b,'code':excerpt}
    md(f'**{rel}:{a}–{b}**\n```cpp\n{excerpt}\n```')
(P/'source_excerpts.json').write_text(json.dumps(sources,ensure_ascii=False,indent=2),encoding='utf8')
md('''## 실행 범위
- 실제 C++ 계산 완료: 원본 498프레임 → 두 분기 각각 3프레임
- 같은 상태 복원 검증 완료 / 이전 GUI 500프레임 위치 오차 0
- 정적 첫 번째 발 장애물, 현재 입력·힘·제약 조건에 한정
- 16번을 처음부터 켠 장기 안정성·속도 성능은 이 실험의 측정 대상 아님
- 화면 저장용 PNG는 참고용. 위 수치·교차 판정은 배열에서 다시 계산.
''')
nb=nbf.v4.new_notebook(cells=cells,metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},'language_info':{'name':'python','version':'3.13'}})
nbf.write(nb,P/'500프레임_동일상태_비교.ipynb')
print('Created',len(cells),'cells')
