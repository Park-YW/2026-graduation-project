from pathlib import Path
import json,sys,shutil,platform
import numpy as np,pandas as pd,nbformat as nbf
H=Path(__file__).parent;R=H/'results';P=H/'package';P.mkdir(exist_ok=True)
old=H.parent/'toe_onset/package';sys.path.insert(0,str(old.resolve()))
from geometry import front_distance
z=np.load(old/'states.npz');faces=z['mesh_faces'];tip=z['obstacle_vertices'][198]
t=pd.read_csv(R/'timings.csv');assert len(t)==5*3*201
for mode,count in [(0,0),(16,26),(17,5)]:assert (t.loc[t['mode']==mode,'calls']==count).all()
summary=[]
for mode,name in [(0,'원본'),(16,'16'),(17,'16-1')]:
 a=t[t['mode']==mode];steady=a[a.frame>343];means=steady.groupby('trial').step_ms.mean()
 summary.append(dict(mode=mode,name=name,mean_ms=float(means.mean()),trial_min_ms=float(means.min()),trial_max_ms=float(means.max()),p95_ms=float(steady.step_ms.quantile(.95)),hook_mean_ms=float(steady.hook_ms.mean()),init_mean_ms=float(a[a.frame==343].init_ms.mean()),total_201frames_ms=float(a.groupby('trial').step_ms.sum().mean()),calls_per_frame=int(a.calls.iloc[0])))
s=pd.DataFrame(summary);s.to_csv(P/'성능_요약.csv',index=False,encoding='utf-8-sig');shutil.copyfile(R/'timings.csv',P/'timings.csv')
q=pd.read_csv(R/'metrics.csv');q=q[q.branch.isin(['original','mode16','mode16_1'])].copy();rows=[];equal=0
save={'mesh_faces':faces,'obstacle_vertices':z['obstacle_vertices'],'obstacle_faces':z['obstacle_faces'],'checkpoint_position':z['at342_checkpoint_position']}
for branch in ['original','mode16','mode16_1']:
 inp=np.load(R/branch/'input/position.npy');assert np.array_equal(inp,z['at342_checkpoint_position'])
 for frame in range(343,544):
  base=R/branch/f'frame_{frame}';x=np.load(base/'position.npy');v=np.load(base/'velocity.npy');d=np.load(base/'sdf.npy')
  assert np.isfinite(x).all() and np.isfinite(v).all()
  if branch!='mode16_1':
   for field,arr in [('position',x),('velocity',v),('sdf',d)]:
    expected=z[f'at342_{branch}_{frame}_{field}'];assert np.array_equal(arr.reshape(expected.shape),expected),(branch,frame,field)
    equal+=1
  distance,face=front_distance(x,faces,tip)
  rows.append(dict(branch=branch,frame=frame,front_distance_mm=distance*1000,front_face=face));save[f'{branch}_{frame}_position']=x
q=q.merge(pd.DataFrame(rows),on=['branch','frame']);q.to_csv(P/'프레임별_관통.csv',index=False,encoding='utf-8-sig');np.savez_compressed(P/'positions.npz',**save)
ratio=float(s[s['mode']==16].mean_ms.iloc[0]/s[s['mode']==17].mean_ms.iloc[0]);reduction=(1-1/ratio)*100
validation=dict(equal_reference_arrays=equal,input_states_equal=True,all_positions_velocities_finite=True,calls={'original':0,'16':26,'16-1':5},frames=[343,543],trials=5,threads=1,speedup_vs_16=ratio,time_reduction_percent=reduction,platform=platform.platform(),processor=platform.processor())
gui=R/'gui_16_1/snapshot_000001/mapper_0'
if gui.exists():
 checks={}
 for source,key in [('mesh_position','position'),('particle_velocity','velocity'),('cloth_sdf','sdf')]:
  a=np.load(gui/(source+'.npy'));b=np.load(R/'mode16_1/frame_343'/(key+'.npy')).reshape(a.shape)
  assert np.array_equal(a,b)
  checks[key]={'exact_equal':True,'max_abs_error':float(np.max(np.abs(a-b)))}
 validation['gui_frame343']=checks
validation['machine']=json.loads((H/'machine.json').read_text(encoding='utf-8-sig'))
(P/'validation.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2),encoding='utf8');shutil.copyfile(R/'experiment.json',P/'experiment.json')
nb=nbf.v4.new_notebook();nb.metadata.kernelspec={'display_name':'Python 3','language':'python','name':'python3'}
nb.cells=[nbf.v4.new_markdown_cell('''# 16-1: 삼각형 충돌을 5회마다 실행
- 기존 16번: 예측 직후 + 1~25회 뒤 → 26회/프레임
- 16-1: 5·10·15·20·25회 뒤 → 5회/프레임
- 첫 적용 시 초기화 밀어내기 5회, 기존 SDF 검사·속도 보정 유지
- 같은 원본 342 종료 상태에서 시작, 343~543까지 실제 계산
- dt=0.001초 / 위치 제약 25회 / 힘=3 / 단일 CPU 스레드
- 각각 예열 1회 후 실행 순서를 바꿔 5회 측정
- 시간 측정에서 파일 출력·관통 분석·화면 렌더링 제외
- 대표 시간: 초기화가 없는 344~543의 프레임당 시간
- 초기화 포함 201프레임 총시간도 별도 제공. 화면 FPS와 다름'''),nbf.v4.new_code_cell('''from pathlib import Path
import json,numpy as np,pandas as pd,matplotlib.pyplot as plt
from IPython.display import display
BASE=Path.cwd();plt.rcParams['font.family']='Malgun Gothic';plt.rcParams['axes.unicode_minus']=False
perf=pd.read_csv(BASE/'성능_요약.csv');timing=pd.read_csv(BASE/'timings.csv');quality=pd.read_csv(BASE/'프레임별_관통.csv')
labels={0:'원본',16:'16',17:'16-1'}
display(perf.round(4))'''),nbf.v4.new_markdown_cell('''## 1. 물리 계산 시간
- 막대: 5회 실행 평균 / 세로선: 각 실행 평균의 최솟값~최댓값
- 호출 수 감소와 전체 시간 감소율은 다름
- 실행 간 시간 편차가 있으므로 평균과 범위를 함께 확인'''),nbf.v4.new_code_cell('''fig,axs=plt.subplots(1,2,figsize=(12,4));means=perf.mean_ms.to_numpy()
axs[0].bar([labels[x] for x in perf['mode']],means,yerr=[means-perf.trial_min_ms.to_numpy(),perf.trial_max_ms.to_numpy()-means],capsize=5,color=['#777777','#1976b8','#008d84'])
axs[0].set_ylabel('ms / 프레임');axs[0].set_title('344~543 평균 물리 계산 시간')
for mode in [0,16,17]:
 a=timing[(timing['mode']==mode)&(timing.frame>343)].groupby('frame').step_ms.mean();axs[1].plot(a.index,a,label=labels[mode],color={0:'#777777',16:'#1976b8',17:'#008d84'}[mode])
axs[1].set_xlabel('프레임');axs[1].set_ylabel('ms');axs[1].legend();fig.tight_layout();plt.show()
display(perf[['name','init_mean_ms','total_201frames_ms','calls_per_frame']].round(4))'''),nbf.v4.new_markdown_cell('''## 2. 관통 결과
- 기준 발끝 거리 양수: 천이 앞 / 음수: 발끝 돌출
- 특정 직선의 지표이며 발 전체의 관통 없음이라는 뜻은 아님
- 관통 정점: SDF 음수. 격자 밖 정점은 별도 집계'''),nbf.v4.new_code_cell('''names={'original':'원본','mode16':'16','mode16_1':'16-1'}
fig,axs=plt.subplots(1,3,figsize=(15,4))
for branch,g in quality.groupby('branch'):
 axs[0].plot(g.frame,g.front_distance_mm,label=names[branch],color={'original':'#777777','mode16':'#1976b8','mode16_1':'#008d84'}[branch]);axs[1].plot(g.frame,g.inside_vertices,label=names[branch],color={'original':'#777777','mode16':'#1976b8','mode16_1':'#008d84'}[branch]);axs[2].plot(g.frame,-g.min_sdf_m*1000,label=names[branch],color={'original':'#777777','mode16':'#1976b8','mode16_1':'#008d84'}[branch])
for ax in axs:ax.legend();ax.set_xlabel('프레임')
axs[0].axhline(0,color='black',lw=.8);axs[0].set_title('기준 발끝 거리 (mm)');axs[1].set_title('관통 정점 수');axs[2].set_title('가장 깊은 정점 (mm)');fig.tight_layout();plt.show()
display(quality[quality.frame.isin([343,500,543])][['branch','frame','front_distance_mm','inside_vertices','min_sdf_m','invalid_sdf_vertices']].round(6))'''),nbf.v4.new_markdown_cell('''## 3. 같은 면 9의 위치 비교
- 500프레임, 동일한 면 9(정점 16·11·13)
- 실제 저장 위치, 같은 시야. 발 전체의 관통 판정은 위 수치와 함께 확인'''),nbf.v4.new_code_cell('''from mpl_toolkits.mplot3d.art3d import Poly3DCollection
z=np.load(BASE/'positions.npz');ids=z['mesh_faces'][9];foot=z['obstacle_vertices']*1000
tris=[z[f'{b}_500_position'][ids]*1000 for b in names];allp=np.concatenate(tris);mid=(allp.min(0)+allp.max(0))/2;r=max(np.ptp(allp,axis=0).max()/2*1.15,5)
fig=plt.figure(figsize=(13,4))
for i,(branch,tri) in enumerate(zip(names,tris)):
 ax=fig.add_subplot(1,3,i+1,projection='3d');ax.add_collection3d(Poly3DCollection([tri],facecolors='#de922d',edgecolors='#874400',alpha=.8))
 ff=z['obstacle_faces'];centers=foot[ff].mean(1);near=np.all(np.abs(centers-mid)<r*1.2,axis=1)
 ax.add_collection3d(Poly3DCollection(foot[ff[near]],facecolors='#77aaa7',edgecolors='#5d8180',alpha=.15,linewidths=.2))
 ax.scatter(*tri.T,color='#874400');ax.set_xlim(mid[0]-r,mid[0]+r);ax.set_ylim(mid[1]-r,mid[1]+r);ax.set_zlim(mid[2]-r,mid[2]+r);ax.set_box_aspect((1,1,1));ax.view_init(20,-65);ax.set_title(names[branch]);ax.set_xlabel('x mm');ax.set_ylabel('y mm');ax.set_zlabel('')
fig.tight_layout();plt.show()'''),nbf.v4.new_markdown_cell('''## 4. 실행과 검증
- 메뉴: `16-1 삼각형 접촉: 천 보정 5회마다`
- `MADYPG/run_face_contact_16_1.cmd`: 343프레임부터 적용
- 내부 정수 ID=17. 명령행 `--physics-sequence=16-1` 가능
- 호출 조건: `iteration > 0 && iteration % 5 == 0`
- 25 이외의 반복 수에서도 5의 배수만 실행. 마지막 반복을 강제로 추가하지 않음
- 원본·16번의 위치/속도/SDF 1,206개 배열을 이전 실험과 대조
- 입력 상태 동일성·호출 수·유한한 위치와 속도 확인
- 실제 시뮬레이터 343프레임의 위치·속도·SDF도 성능 시험과 정확히 일치'''),nbf.v4.new_code_cell("display(json.loads((BASE/'validation.json').read_text(encoding='utf8')))")]
nbf.write(nb,P/'16-1_성능과관통_비교.ipynb')
report=['16-1 성능 및 관통 비교','',f'16 대비 속도 배율: {ratio:.3f}배',f'프레임 시간 감소: {reduction:.2f}%',s.to_string(index=False),'500·543프레임:',q[q.frame.isin([500,543])].to_string(index=False),'','CPU 단일 스레드 / 예열 1회 + 측정 5회 / 초기화 제외 344~543 평균','초기화 5회 보정과 SDF 유지. 총시간은 초기화 포함 201프레임.','렌더링·파일 출력·관통 분석 제외. 화면 FPS와 다름.','기준 발끝 거리가 양수여도 다른 부위 관통은 남을 수 있음.','기존 결과와 일치한 배열: '+str(equal)]
(P/'먼저_읽기.txt').write_text('\n'.join(report),encoding='utf8')
print(s.to_string(index=False));print(q[q.frame.isin([500,543])].to_string(index=False));print(json.dumps(validation,ensure_ascii=False))
