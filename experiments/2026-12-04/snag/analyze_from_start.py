from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
B=Path(__file__).resolve().parent
R=B/'results/from_start'
x=np.stack([np.load(R/f'position_{f}.npy') for f in range(1,1001)])
initial=np.load(R/'checkpoint/position.npy')
assert np.isfinite(x).all()
v=1622; n=1626
assert np.array_equal(x[214:,v],np.broadcast_to(x[214,v],x[214:,v].shape))
d=pd.read_csv(R/'vertex_trace.csv')
events=pd.read_csv(R/'clip_events.csv')
first=events[(events.frame==35)&(events.vertex==v)&(events.fraction==0)].iloc[0].to_dict()
ratio=np.linalg.norm(x[:,n]-x[:,v],axis=1)/np.linalg.norm(initial[n]-initial[v])
summary={'force':3,'start_frame':1,'last_frame':1000,'original_only_steps':0,'first_zero_fraction_frame':int(d[d.zeros>0].frame.min()),'tracked_vertex':v,'first_full_frame_freeze':35,'continuous_same_position_frames':[215,1000],'edge_vertices':[v,n],'edge_length_ratio_to_initial_at1000':float(ratio[-1]),'first_zero_event_in_frame35':first,'final_metrics':pd.read_csv(R/'metrics.csv').iloc[-1].to_dict(),'finite_position_arrays':1000}
(B/'from_start_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
fig,ax=plt.subplots(1,2,figsize=(10,3.6),layout='constrained')
f=np.arange(1,1001)
ax[0].plot(f,np.linalg.norm(x[:,v]-x[214,v],axis=1)*1000);ax[0].axvline(215,color='gray',ls='--');ax[0].set(title='Vertex 1622 stops moving',xlabel='Frame',ylabel='Distance from its frame-215 position (mm)')
ax[1].plot(f,ratio);ax[1].set(title='The connected edge keeps stretching',xlabel='Frame',ylabel='Edge 1622-1626 length / initial length')
for a in ax:a.grid(alpha=.2)
fig.savefig(B/'from_start.png',dpi=170)
html="""<!doctype html><html lang="ko"><meta charset="utf-8"><title>처음부터 16-1 실행 결과</title><style>body{max-width:900px;margin:40px auto;font:17px/1.8 'Malgun Gothic',sans-serif}img{width:100%}table{border-collapse:collapse}td,th{border:1px solid #bbb;padding:10px}</style><h1>처음부터 16-1을 켜도 걸림은 생김</h1><p>힘 3, dt 0.001, 반복 25회. 저장된 물리 frame 0 초기 상태에서 원본 전용 진행 없이 첫 스텝부터 16-1 적용. 기존 바로가기와 생산 코드는 변경하지 않음. C++ 물리 재실행이며 GUI 화면 관찰은 아님.</p><p>29프레임에 처음으로 이동 비율 0이 발생했다. 정점 1622는 35프레임부터 완전히 멈추는 구간이 생겼으며, 잠깐씩 움직이다가 215~1000프레임에는 같은 위치에 계속 남았다. 연결된 정점 1626과의 모서리는 초기 길이의 2.883배까지 늘었다.</p><p>즉, 천 전체가 멈추는 것이 아니라 특정 점이 붙잡힌 채 주변 천이 계속 움직이는 현상이다. 중간 전환 때문에만 생기는 현상이 아니다. 이전의 정점9 대신 다른 위치에서 같은 이동 취소 로직이 작동한다.</p><img src="from_start.png" alt="고정점과 주변 모서리 늘어남"><p>1000프레임의 좌표 배열은 모두 유한하다. SDF 조회 범위를 벗어난 정점이 1365개이므로 SDF 내부 정점 0이라는 수치로 전체 무관통을 주장하지 않는다. 본 결과는 걸림 재현에 대한 확인이며, 모든 삼각형 뒤집힘·자기 교차를 판정한 결과가 아니다.</p><h2>재현</h2><pre>experiments/2026-11-26/build/Release/snag_replay.exe MADYPG/collision_evidence_20261113 experiments/2026-12-04/snag/results/from_start 0 1000 17 0</pre><p>이미 존재하는 결과를 보존하려면 다른 출력 폴더를 사용한다. 수치 원본: from_start_summary.json 및 results/from_start의 CSV/NPY.</p></html>"""
(B/'from_start_report.html').write_text(html,encoding='utf8')
print(json.dumps(summary,ensure_ascii=False,indent=2))
