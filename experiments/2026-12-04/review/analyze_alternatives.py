from pathlib import Path
import numpy as np,json,csv,html,base64,gzip,shutil
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
R=Path(__file__).resolve().parents[3];O=R/'experiments/2026-12-04/review';A=O/'alternatives';U=Path(__file__).resolve().parents[3]/'research-output/12월 4일';U.mkdir(parents=True, exist_ok=True);D=R/'MADYPG/collision_evidence_20261113'
CF=np.load(D/'snapshot_000001/mesh_faces.npy').reshape(-1,3).astype(int);X0=np.load(D/'snapshot_000001/mesh_position.npy').reshape(-1,3);mass=np.load(D/'snapshot_000001/particle_mass.npy').ravel();dynamic=mass>0
edges=np.unique(np.sort(np.concatenate([CF[:,[0,1]],CF[:,[1,2]],CF[:,[2,0]]]),axis=1),axis=0);rest=np.linalg.norm(X0[edges[:,0]]-X0[edges[:,1]],axis=1);assert rest.min()>1e-9
modes=['16-1','16-1-1','16-1-2','16-1-3','16-1-4','16-1-5','16-1-6','16-1-7','16-1-8','16','16-3'];desc={'16-1':'5회 주기','16-1-1':'3회 주기 (24에서 끝)','16-1-2':'2회 주기 (24에서 끝)','16-1-3':'3회 주기 + 25 뒤','16-1-4':'2회 주기 + 25 뒤','16-1-5':'25 뒤 1회','16-1-6':'5회 + 접선 이동 유지','16-1-7':'5회 + CPU 병렬 구조','16-1-8':'3회 + 25 뒤 + CPU 병렬 구조','16':'예측 뒤 + 매회','16-3':'예측 뒤 + 매회 + 접선 유지','original':'원본'}
metrics=[];viewer=[]
for start in [1,343]:
 for mode in modes+(['original'] if start==1 else []):
  name=f'start{start}_{mode}';p=A/name;X=np.load(p/'positions.npy');F=np.load(p/'frames.npy');rows=list(csv.DictReader((p/'frames.csv').open()));assert F[-1]==1000
  same=np.all(X[1:]==X[:-1],2);streak=np.zeros(X.shape[1],int);longest=streak.copy()
  for mask in same:streak=np.where(mask,streak+1,0);longest=np.maximum(longest,streak)
  rat=np.linalg.norm(X[-1,edges[:,0]]-X[-1,edges[:,1]],axis=1)/rest
  item=dict(name=name,start=start,mode=mode,calls=int(rows[-1]['calls']),cross_max=max(int(x['crossed_faces']) for x in rows[1:]),cross_end=int(rows[-1]['crossed_faces']),inside_end=int(rows[-1]['inside']),invalid_end=int(rows[-1]['invalid']),frozen50=int(np.sum((longest>=50)&dynamic)),longest_freeze=int(longest[dynamic].max()),edge_ratio_max_end=float(rat.max()),finite=bool(np.isfinite(X).all()))
  assert item['finite'];metrics.append(item)
  wanted=sorted(set([0,1,342,343]+list(range(25,1001,25))));ix=np.array([list(F).index(f) for f in wanted if f in F]);sample=X[ix].astype('<f4');data=base64.b64encode(gzip.compress(sample.tobytes(),compresslevel=6)).decode()
  viewer.append(dict(name=name,label=f'{mode} / {start}프레임부터',frames=F[ix].tolist(),positions=data,metrics=item,frozenIds=np.flatnonzero((longest>=50)&dynamic).tolist()))
(O/'alternative_metrics.json').write_text(json.dumps(metrics,ensure_ascii=False,indent=2),encoding='utf8')
# Verify that prior causal intervention is still a valid counterfactual for the present implementation.
old=R/'experiments/2026-12-04/snag/results';baseline_checks=[]
for start,folder in [(1,'from_start'),(343,'baseline')]:
 p=A/f'start{start}_16-1';X=np.load(p/'positions.npy');F=list(np.load(p/'frames.npy'));count=0;error=0.
 for f in (old/folder).glob('position_*.npy'):
  n=int(f.stem.split('_')[-1]);
  if n in F:err=float(np.max(np.abs(np.load(f)-X[F.index(n)])));error=max(error,err);count+=1
 assert error==0,(start,error);baseline_checks.append(dict(start=start,matching_states=count,max_error_m=error))
release=[]
for fr in [499,500,501,510,600,1000]:
 a=np.load(old/'baseline'/f'position_{fr}.npy');b=np.load(old/'release9'/f'position_{fr}.npy');delta=np.linalg.norm(a-b,axis=1)*1000
 release.append(dict(frame=fr,changed_over_0_01mm=int(np.sum(delta>.01)),changed_over_1mm=int(np.sum(delta>1)),vertex9_mm=float(delta[9])))
events=list(csv.DictReader((R/'experiments/2026-12-04/snag/vertex9_clip_events.csv').open()));bad=0
for row in events:
 a=float(row['start_mm']);b=float(row['end_mm']);expected=np.clip((a-.18)/(a-b),0,1);bad+=abs(expected-float(row['fraction']))>1e-5
assert bad==0
cause={'baseline_matches_previous':baseline_checks,'fraction_formula_mismatches':int(bad),'event_count':len(events),'release9':release};(O/'snag_validation.json').write_text(json.dumps(cause,ensure_ascii=False,indent=2),encoding='utf8')
plt.rcParams.update({'font.family':'Malgun Gothic','axes.unicode_minus':False})
fig,ax=plt.subplots(1,2,figsize=(13,5));chosen=['16-1','16-1-1','16-1-2','16-1-3','16-1-4','16-1-5','16-1-6','16-1-7','16-1-8','16-3']
for j,start in enumerate([1,343]):
 data=[next(x for x in metrics if x['start']==start and x['mode']==m) for m in chosen];xx=np.arange(len(data));ax[j].bar(xx-.18,[x['cross_end'] for x in data],.36,label='끝 프레임 교차 면',color='#9b4b37');ax[j].bar(xx+.18,[x['frozen50'] for x in data],.36,label='50회 이상 연속 고정 정점',color='#24598a');ax[j].set_xticks(xx,chosen,rotation=55,ha='right');ax[j].set_title(f'{start}프레임부터 적용');ax[j].spines[['top','right']].set_visible(False);ax[j].legend(frameon=False,fontsize=9)
fig.suptitle('주기만 바꾸면 관통 또는 걸림이 남는다');fig.tight_layout();fig.savefig(U/'5_대안비교.png',dpi=160);plt.close(fig)
fig,ax=plt.subplots(1,2,figsize=(12,4.5));fr=list(range(343,1001));p0=np.load(old/'baseline'/'position_343.npy')[9];base=[];rel=[]
for f in fr:
 base.append(np.linalg.norm(np.load(old/'baseline'/f'position_{f}.npy')[9]-p0)*1000);rel.append(np.linalg.norm(np.load(old/'release9'/f'position_{f}.npy')[9]-p0)*1000)
ax[0].plot(fr,base,label='원래 16-1',color='#9b4b37');ax[0].plot(fr,rel,label='500부터 정점 9의 마지막 제한만 해제',color='#24598a');ax[0].axvline(500,color='gray',ls='--');ax[0].set(xlabel='프레임',ylabel='정점 9의 이동 (mm)',title='움직이지 않던 정점이 제한을 풀면 움직인다');ax[0].legend(fontsize=9,frameon=False)
ax[1].bar([str(x['frame']) for x in release],[x['changed_over_0_01mm'] for x in release],color='#24598a');ax[1].set(xlabel='프레임',ylabel='위치가 0.01mm 넘게 달라진 정점 수',title='한 정점의 변화가 연결된 천으로 퍼진다');fig.tight_layout();fig.savefig(U/'5_걸림원인_대조.png',dpi=160);plt.close(fig)
# Static findings, with full data tables for both starts.
def tab(start):
 return '<table><tr><th>모드</th><th>검사</th><th>교차 최대 / 끝</th><th>고정 정점</th><th>SDF 범위 밖</th><th>최대 변 배율</th></tr>'+''.join(f"<tr><td>{x['mode']}</td><td>{desc[x['mode']]}</td><td>{x['cross_max']} / {x['cross_end']}</td><td>{x['frozen50']}</td><td>{x['invalid_end']}</td><td>{x['edge_ratio_max_end']:.2f}</td></tr>" for x in metrics if x['start']==start)+'</table>'
page='''<!doctype html><html lang="ko"><meta charset="utf-8"><style>body{font:18px/1.85 'Malgun Gothic';max-width:1150px;margin:40px auto}table{width:100%;border-collapse:collapse;font-size:15px}td,th{border:1px solid #bbb;padding:8px}img{max-width:100%}pre{background:#f3f3f3;padding:16px;white-space:pre-wrap}</style><h1>5. 걸림은 검사 횟수보다 이동 제한 규칙의 문제다</h1><p>쉽게 말하면, 충돌 보정이 어떤 점의 이동을 매번 전부 취소해 압정처럼 붙잡는다. 이웃 점은 계속 당겨지므로 그 사이의 면이 늘어나고, 천의 연결된 제약을 따라 영향이 퍼진다.</p><h2>코드에서 확인한 직접 원인</h2><pre>fraction = clamp((start - 0.18mm) / (start - end), 0, 1)
새 위치 = old + fraction × (제안 위치 - old)</pre><p>start는 SDF가 아니라 선택된 평면 위의 높이다. 0 &lt; start &lt; 0.18mm이고 평면 쪽으로 움직이면 fraction이 0으로 잘린다. 법선 방향뿐 아니라 옆으로 미끄러질 이동까지 취소한다. old도 그대로 저장되어 같은 제한이 반복될 수 있다.</p><p>Windows의 343프레임부터 적용한 경우 정점 9는 start=0.070736mm에서 제한 비율 0이 되었고, 1,000프레임까지 붙잡혔다. 처음부터 적용한 경우에는 정점 1622가 215~1,000프레임 동안 같은 위치에 있었다. 현재 생산 코드의 두 기준 실행이 이전 원인 추적 실행과 모든 저장 상태에서 일치하는지도 확인했다.</p><img src="5_걸림원인_대조.png"><p>정점 9의 마지막 이동 제한만 500프레임부터 풀면, 600프레임에서 2,401개 정점의 위치가 0.01mm 넘게 달라진다. 다만 1mm 넘는 차이는 34개다. “전반에 영향”은 모든 정점이 크게 움직였다는 뜻이 아니다. 제한을 전부 없애는 실험은 원인 확인용이며 해결책으로 채택하지 않았다.</p><h2>대안 시뮬레이션</h2><p>Claude가 만든 16-1-1~8과 16-3을 보존하고 Windows에서 다시 빌드·실행했다. 16-1-7은 실제 GUI 프로그램에서도 4스레드로 1,000프레임 실행했고, 1스레드 물리 재현의 최종 좌표와 비트 단위로 일치했다. 힘 3, dt 0.001초, 한 프레임의 제약 반복 25회, 1,000프레임까지 비교했다. “25회 뒤”는 25프레임을 기다린다는 뜻이 아니라, 매 프레임의 마지막 제약 풀이 직후를 뜻한다.</p><img src="5_대안비교.png"><h2>처음부터 적용</h2>'''+tab(1)+'''<h2>원본 342프레임 이후 적용</h2>'''+tab(343)+'''<h2>표를 읽는 기준</h2><p>교차 최대는 적용 후 프레임들의 최대 교차 면 수, 끝은 1,000프레임의 값이다. 고정은 질량이 있는 움직일 수 있는 정점이 50회 이상 연속 갱신에서 완전히 같은 위치였던 경우다. 최대 변 배율은 마지막 프레임의 변 길이를 공통 초기 메시의 같은 변 길이로 나눈 최대값이다. SDF 범위 밖은 거리 조회가 불가능한 정점 수이며, 그 수 하나만으로 물리적 실패를 확정하지 않는다. 위치·형태와 함께 봐야 한다.</p><h2>선택 방법</h2><p><b>처음부터 다시 시작할 수 있으면 16-1-7부터 비교한다.</b> 이 실험에서는 교차와 장기 고정 모두 없었다. 5회 주기를 유지하고 면별 계산 후 정점별로 결과를 모으는 CPU 병렬 구조다. 바로가기는 CPU 4스레드를 지정했다. 16-1-8도 함께 비교할 수 있다.</p><p><b>2·3회 주기만 쓰는 16-1-1·2는 마지막 25번째 이동이 검사 없이 끝난다.</b> 고정은 줄어도 관통이 남았다. 25번째 검사까지 넣은 16-1-3·4는 끝점 관통을 막지만 Windows에서는 장기 고정이 남았다. 특히 Linux 결과의 16-1-4 고정 0개를 Windows에도 그대로 적용하면 안 된다. 25번째에 한 번만 검사하는 16-1-5도 걸림이 심했다.</p><p>중간부터 켜는 경우에는 이미 생긴 교차 복구가 별도 문제다. 이번 Windows 343프레임 시작에서는 16-3이 적용 후 교차·장기 고정 모두 0이었다. 반면 16-1-6은 고정은 없지만 교차 12개가 끝까지 남아, 같은 대안으로 추천하지 않는다. 16-1-6과 16-3은 평면에 나란한 이동을 남겨 고정을 줄이려는 대안이다. 끝에 교차 0이어도 중간에 교차가 있었는지를 표에서 함께 확인한다. 어느 모드도 모든 장면의 무관통·무뒤집힘을 보장하지 않는다.</p><h2>실행과 다시 보기</h2><p>프로그램의 물리 시퀀스에서 모드를 고르고 시작 프레임을 1 또는 343으로 정한 뒤 적용·재시작한다. run_face_contact_16_1_1.cmd ~ run_face_contact_16_1_8.cmd는 기본 시작 프레임 1이다. 343부터 16-3을 실행하는 run_face_contact_16_3_from_343.cmd도 추가했다. 기존 16-1 바로가기는 재현용 343 설정을 보존했고, 처음부터 실행하는 run_face_contact_16_1_from_start.cmd를 따로 만들었다.</p><p><a href="5_시뮬레이션_다시보기.html">실제 저장 위치로 시뮬레이션 비교 열기</a></p><p>23개 대안 실행의 마지막 상태는 별도 Python 평면 교차·무게중심 계산으로 다시 검사해 C++ 교차 면 수와 일치함을 확인했다. 이번 비교는 천–발 교차와 정점 고정에 한정한다. 천 자기 교차·면 뒤집힘·모든 프레임 사이 연속 교차는 따로 완전 검증하지 않았다. 병렬 실행한 대안 실험의 시간은 성능 비교에 사용하지 않았다. 4번 속도 보고서는 별도로 순차 측정했다.</p></html>'''
(U/'5_걸림_대안_검증.html').write_text(page,encoding='utf8')
# Viewer data remains full float32; frames are sampled for a compact replay only.
foot=np.load(D/'obstacle_vertices.npy').reshape(-1,3).astype(float);ff=np.load(D/'obstacle_faces.npy').reshape(-1,3).astype(int)
payload=dict(vertices=int(X0.shape[0]),clothFaces=CF.tolist(),foot=foot.tolist(),footFaces=ff.tolist(),runs=viewer)
(O/'viewer_payload.json').write_text(json.dumps(payload,separators=(',',':'),ensure_ascii=False),encoding='utf8')
print(json.dumps({'metrics':metrics,'causal_checks':cause},ensure_ascii=False))

