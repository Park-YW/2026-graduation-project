from pathlib import Path
import json,base64,io
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path(__file__).resolve().parent;R=P.parents[2]
out=Path(__file__).resolve().parents[3]/'research-output/현재 연구/05_걸림대안/12.10_16-1_초기걸림';out.mkdir(parents=True, exist_ok=True)
data=json.loads((P/'results.json').read_text())
fig,axs=plt.subplots(2,2,figsize=(12,7),constrained_layout=True)
for j,(base,new,title) in enumerate([(R/'experiments/2026-12-04/review/alternatives/start1_16-1',P/'new_f3','Force 3'),(P/'base_actual',P/'new_actual','Force 3.01099992')]):
 for path,label in [(base,'16-1'),(new,'16-1-9')]:
  X=np.load(path/'positions.npy');df=pd.read_csv(path/'frames.csv')
  dist=np.linalg.norm(np.diff(X[:,1622].astype(float),axis=0),axis=1)*1000
  axs[0,j].plot(np.arange(1,201),dist[:200],label=label,lw=1)
  axs[1,j].plot(df.frame,df.crossed_faces,label=label,lw=1)
 axs[0,j].set(title=title,xlabel='Frame',ylabel='Vertex 1622 motion (mm/frame)');axs[0,j].legend()
 axs[1,j].set(xlabel='Frame',ylabel='Intersecting cloth faces');axs[1,j].legend()
 for ax in axs[:,j]:ax.grid(alpha=.2)
buf=io.BytesIO();fig.savefig(buf,format='png',dpi=140);plt.close(fig)
rows=''.join(f'<tr><td>{r["label"]}</td><td>{r["any_vertex_max_frozen"]}</td><td>{r["frames_with_crossing"]}</td><td>{r["max_crossed_faces"]}</td><td>{r["final_crossed_faces"]}</td></tr>' for r in data['results'])
html='''<!doctype html><html lang="ko"><meta charset="utf-8"><title>16-1 이동 제한 해제 검증</title><style>body{font-family:Segoe UI,Malgun Gothic,sans-serif;max-width:1050px;margin:40px auto;padding:0 24px;line-height:1.7;color:#111}table{border-collapse:collapse;width:100%}td,th{border:1px solid #bbb;padding:8px}img{width:100%}code{background:#eee;padding:2px 5px}</style>
<h1>16-1 이동 제한 해제 검증 — 2026.12.10</h1>
<p><b>결론: 이동 제한을 끄자 완전 정지는 사라졌지만, 면 관통이 생겼다.</b> 새 타입 16-1-9는 원인 비교용 실험이며, 관통까지 해결한 대안은 아니다.</p>
<h2>1. 왜 정점이 멈추는가</h2>
<p>16-1은 정점의 이동 경로가 물체 쪽으로 향하면, 예정된 이동량에 0~1 사이 비율을 곱한다. 비율이 0.5이면 절반만 이동하고, 0이면 이전 위치로 돌아간다. 이때 물체 안쪽으로 향하는 성분뿐 아니라 표면을 따라 움직이는 성분도 함께 줄어든다.</p>
<p>안전 거리 0.2mm의 90%인 0.18mm를 기준으로, <code>비율 = (이동 전 평면 거리 − 0.18mm) / (이동 전 거리 − 이동 후 거리)</code>를 0~1로 제한한다. 여러 면의 제한을 받으면 가장 작은 비율이 적용된다. 이미 0.18mm보다 가까운 곳에서 물체 쪽으로 움직이려 하면 비율이 0이 될 수 있다.</p>
<p>힘 3의 35프레임에서 정점 1622에 적용된 평면 거리는 이동 전 약 0.176936mm, 이동 후 약 −0.265323mm였다. 따라서 비율이 0이 되어 이동 전체가 취소됐다. 주변 정점은 움직이므로 연결된 변이 늘어난다. 이 거리는 접촉 평면 기준이며 정점의 SDF 거리와 다르다.</p>
<h2>2. 기존 타입과 새 타입</h2>
<p>16-1-6과 16-3은 표면을 따라가는 이동은 보존하지만, 수직 방향 제한은 남는다. 전체 이동 비율 제한을 끄는 GUI 타입은 없어서 <b>16-1-9</b>를 추가했다. 16-1과 같은 반복 5·10·15·20·25회에 접촉 처리를 하고, 밀어내기 보정은 유지하며 이동 비율 제한만 모든 정점에서 생략한다. 이전 위치 갱신과 다른 충돌 처리는 유지한다.</p>
<p>GUI에서 <code>16-1-9 … 이동 제한 해제 (실험용)</code>를 선택하거나 <code>MADYPG/run_face_contact_16_1_9.cmd</code>로 실행한다. 바로가기는 힘 3, 반복 25회, 시작 프레임 1을 명시한다.</p>
<h2>3. 검증 결과</h2>
<p>동일 초기 상태, 시작 프레임 1, dt=0.001, 반복 25회, CPU 단일 스레드에서 1,000프레임 비교했다. 힘 3과 기존 수동 실행 기록의 3.01099992를 별도 비교했다. 완전 정지는 이전 프레임과 좌표가 정확히 같은 상태로 정의했다. 관통은 프레임 종료 시 별도 삼각형 교차 검사로 집계했다.</p>
<table><tr><th>조건</th><th>최장 연속 완전 정지<br>(전 정점 중 최대, 프레임)</th><th>관통 검출 프레임 수</th><th>최대 교차 면 수</th><th>마지막 교차 면 수</th></tr>'''+rows+'''</table>
<p>힘 3의 새 타입에서는 134프레임에 2개 면의 교차가 검출됐고 나머지 프레임에서는 검출되지 않았다. 힘 약 3.011에서는 67프레임부터 마지막 프레임까지 교차가 지속됐다. 작은 힘 차이에 결과가 민감하므로 힘 3의 결과만으로 안전한 대안이라고 판단할 수 없다. 프레임 사이 순간적인 관통까지 배제하는 검사는 아니다.</p>
<img alt="정점 이동량과 면 교차 비교" src="data:image/png;base64,'''+base64.b64encode(buf.getvalue()).decode()+'''">
<h2>4. 구현 검증과 해석</h2>
<ul><li>GUI 및 실험 실행기 빌드 성공. 모든 타입의 접촉 실행 순서 검사 통과.</li><li>기존 16-1의 200프레임 좌표가 수정 전 결과와 완전히 일치.</li><li>독립 구현에서 이동 제한만 생략한 결과와 새 타입의 100프레임 좌표가 완전히 일치.</li><li>실제 GUI 실행 파일의 0·1·35·66·100프레임 좌표가 실험 실행기와 완전히 일치. 시작 프레임 1 및 내부 타입 28 기록 확인.</li></ul>
<p>이 실험은 이동 제한이 완전 정지를 만드는 직접 원인임을 지지한다. 다만 단순 해제는 관통 방지 기능도 잃는다. 후속 대안은 접촉면을 따라 이동하게 하면서 실제 충돌 방향만 막는 방식에서 검토해야 한다. 이번 실행은 진단을 켠 품질 검증이며 속도 비교 실험은 아니다.</p>
<p>원시 자료: 저장소 <code>experiments/2026-12-10/no_clip/</code>의 results.json, 각 조건의 positions.npy 및 frames.csv, 독립 검증 자료와 GUI 캡처.</p></html>'''
(out/'16-1-9_이동제한해제_검증.html').write_text(html,encoding='utf-8')
print(out/'16-1-9_이동제한해제_검증.html')
