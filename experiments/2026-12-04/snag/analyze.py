from pathlib import Path
import json, hashlib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
BASE=Path(__file__).resolve().parent
ROOT=BASE.parents[2]
R=BASE/'results'
Z=np.load(ROOT/'experiments/2026-11-26/mode16_1/package/positions.npz')
frames=np.arange(343,1001)
x=np.stack([np.load(R/f'baseline/position_{f}.npy') for f in frames])
y=np.stack([np.load(R/f'release9/position_{f}.npy') for f in frames])
delta=np.linalg.norm(x-y,axis=2)*1000
summary={'conditions':{'force':3,'dt':.001,'iterations':25,'start_frame':343,'end_frame':1000,'release_vertex':9,'release_frame':500},'validation':{},'propagation':[]}
for mode,folder in [('mode16_1','baseline'),('mode16','mode16')]:
 errors=[float(np.max(np.abs(np.load(R/f'{folder}/position_{f}.npy')-Z[f'{mode}_{f}_position']))) for f in range(343,544)]
 summary['validation'][mode]={'frames':201,'max_position_error_m':max(errors)}
assert not delta[:157].any()
for f in [499,500,501,510,600,1000]:
 d=delta[f-343];summary['propagation'].append({'frame':f,'changed_over_0_01mm':int((d>.01).sum()),'changed_over_1mm':int((d>1).sum()),'vertex9_difference_mm':float(d[9])})
summary['vertex9_baseline_max_motion_from343_mm']=float(np.linalg.norm(x[:,9]-x[0,9],axis=1).max()*1000)
summary['source_sha256']={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in ['MADYPG/src/mesh/SweptFaceContact.h','MADYPG/src/mesh/FaceContactSchedule.h']}
summary['edge7_9_ratio_to342']={str(f):float(np.linalg.norm(x[f-343,7]-x[f-343,9])/np.linalg.norm(Z['checkpoint_position'][7]-Z['checkpoint_position'][9])) for f in [500,1000]}
(BASE/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
pd.DataFrame(summary['propagation']).to_csv(BASE/'propagation.csv',index=False)
events=pd.read_csv(R/'events/clip_events.csv');events[events.vertex==9].to_csv(BASE/'vertex9_clip_events.csv',index=False)
fig,ax=plt.subplots(1,2,figsize=(11,4),layout='constrained')
ax[0].plot(frames,np.linalg.norm(x[:,9]-x[0,9],axis=1)*1000,label='16-1 baseline')
ax[0].plot(frames,np.linalg.norm(y[:,9]-x[0,9],axis=1)*1000,label='Release vertex 9 at frame 500')
ax[0].set(xlabel='Frame',ylabel='Vertex 9 displacement from frame 343 (mm)',title='The clamp locks vertex 9 in place')
ax[0].legend(fontsize=8)
ax[1].plot(frames,(delta>.01).sum(axis=1));ax[1].set(xlabel='Frame',ylabel='Vertices differing by more than 0.01 mm',title='Changing one vertex affects the connected mesh',ylim=(-50,2500))
for a in ax:a.axvline(500,color='gray',ls='--',lw=1);a.grid(alpha=.2)
fig.savefig(BASE/'diagnosis.png',dpi=170);plt.close(fig)
rows=''.join(f"<tr><td>{v['frame']}</td><td>{v['changed_over_0_01mm']}</td><td>{v['changed_over_1mm']}</td><td>{v['vertex9_difference_mm']:.4f}</td></tr>" for v in summary['propagation'])
html='<!doctype html><html lang="ko"><meta charset="utf-8"><title>16-1 폴리곤 걸림 원인 분석</title><style>body{max-width:960px;margin:40px auto;font:16px/1.7 "Malgun Gothic",sans-serif;color:#182433}h1,h2{line-height:1.3}table{border-collapse:collapse;width:100%}td,th{border:1px solid #ccd4dc;padding:9px}code,pre{background:#eef2f6}img{width:100%}</style><h1>16-1 폴리곤 걸림 원인 분석</h1><p>2026-12-04 · 힘 3, dt 0.001, 위치 반복 25회, 원본 342 종료 상태에서 분기.</p><h2>확인한 원인</h2><p>면 10의 정점 9에서 이동 제한 비율 fraction이 0이 되어, 위치 투영 후의 전체 이동을 이전 위치로 되돌린다. 법선 방향뿐 아니라 접선 방향도 함께 취소되므로 수치적인 고정점이 생긴다. 정점 9는 343~1000프레임 동안 동일 위치다. 역질량은 양수이므로 사용자가 고정한 정점은 아니다.</p><pre>fraction = clamp((start - 0.18 mm) / (start - end), 0, 1)\nx = old + fraction * (x - old)</pre><p>343프레임, 반복 5, 천 면 10 / 발 면 1956: start=0.070736mm, end=-0.150159mm. 분자가 음수여서 fraction=0. 이 간격은 선택된 분리 평면에 대한 값이며 SDF나 유한 삼각형까지의 최단거리가 아니다. 해당 정점의 프레임 종료 SDF는 +2.674795mm다.</p><h2>주변으로 전달되는 이유</h2><p>정점 9는 삼각형 6개에 공유되고, 변형 제약 6개와 굽힘 제약 12개에 참여한다. 주변 정점은 외력과 제약으로 계속 움직이지만 정점 9의 움직임은 반복해서 취소된다. 그 위치 차이가 연결된 제약을 통해 전달된다. 모서리 7–9 길이는 342프레임 대비 500에서 2.142배, 1000에서 2.457배다. 이는 초기 휴지 길이 대비 변형률이 아니라 342 상태 대비 길이 비율이다.</p><h2>단일 정점 대조 실험</h2><p>499프레임까지 완전히 같은 상태를 유지하고 500부터 정점 9의 마지막 fraction 적용만 생략했다. 다른 정점·위치 투영·기존 SDF·힘·제약은 유지했다. 아래 수치는 기준 실행과의 위치 차이이며, 차이가 난 정점 전체가 관통하거나 손상됐다는 뜻은 아니다.</p><table><tr><th>프레임</th><th>차이 &gt;0.01mm</th><th>차이 &gt;1mm</th><th>정점9 차이(mm)</th></tr>'+rows+'</table><img src="diagnosis.png" alt="정점 고정 및 영향 전파 그래프"><h2>16번에서도 발생</h2><p>같은 정점 9의 고정은 16번에서도 343~543 동안 재현됐다. 16-1에서는 매 프레임 5회, 16번에서는 26회 fraction=0이 발생한다. 따라서 검사 횟수 감소만으로 생긴 문제가 아니다.</p><h2>검증과 한계</h2><p>기록을 추가한 16번과 16-1의 343~543 위치 배열 각각 201개가 기존 저장 결과와 비트 단위로 일치했다. 기본 조건의 구체적인 걸림 메커니즘을 확인했지만, 면담 영상 속 단 하나의 면 번호와 동일한지는 영상 대조 없이 확정하지 않는다. 삼각형 뒤집힘 및 자기 교차 전체의 최초 발생 원인은 이번 조사에서 별도로 확정하지 않았다.</p><p>모든 정점의 이동 제한을 없앤 대조 실행에서는 정점9가 움직였지만 다른 변형은 커졌다. 제한 제거는 해결책이 아니다. 복구 투영을 되돌리는 조건과 접선 이동 보존을 함께 재설계하고 회귀 검증해야 한다. 생산 코드 수정·커밋·푸시는 하지 않았다.</p><h2>재현</h2><p>소스: replay.cpp, TracedContact.h. 분석: analyze.py. 결과: results/baseline, no_clip, release9, mode16, events.</p><pre>cmake --build experiments/2026-11-26/build --config Release --target snag_replay -- /m:1 /nodeReuse:false\nsnag_replay.exe DATA OUT 342 658 17 0  # baseline\nsnag_replay.exe DATA OUT 342 658 17 1  # disable final clamp everywhere\nsnag_replay.exe DATA OUT 342 658 17 2  # release vertex9 from frame500\nsnag_replay.exe DATA OUT 342 201 16 0  # mode16 comparison\nDATA = MADYPG/collision_evidence_20261113\nEach OUT must be a distinct new directory.</pre></html>'
(BASE/'report.html').write_text(html,encoding='utf8')
print(json.dumps(summary,ensure_ascii=False,indent=2))
