"""Publish the verified numeric results as a readable Korean HTML report."""
from pathlib import Path
import argparse,json,html,shutil
p=argparse.ArgumentParser();p.add_argument('report_dir',type=Path);a=p.parse_args()
here=Path(__file__).resolve().parent;root=here.parents[1];s=json.loads((here/'analysis/summary.json').read_text(encoding='utf8'))
dest=a.report_dir;dest.mkdir(parents=True,exist_ok=True)
for src,name in [(here/'analysis','analysis'),(here/'results','raw')]:shutil.copytree(src,dest/'실험결과'/name,dirs_exist_ok=True)
rows=s['results'];by={r['mode']:r for r in rows};meta=s['metadata'];face=by['face26'];two=by['face2'];six=by['face6'];speedup=face['step_median_ms']/two['step_median_ms'];speedup6=face['step_median_ms']/six['step_median_ms']
stable=all(by[m]['max_crossed_faces']==0 and by[m]['final_toe_escape_mm']==0 for m in ['face26','face6','face2'])
table=''.join(f"<tr><td>{r['mode']}</td><td>{r['step_median_ms']:.2f}</td><td>{r['step_p95_ms']:.2f}</td><td>{r['hook_median_ms']:.2f}</td><td>{r['max_crossed_faces']}</td><td>{r['frames_with_crossings']}</td><td>{r['final_toe_escape_mm']:.2f}</td><td>{r['final_edge_ratio_p95']:.3f}</td></tr>" for r in rows)
first=''.join(f"<tr><td>{r['mode']}</td><td>{r['same_input_first_step_median_ms']:.2f}</td><td>{r['first_frame_inside_vertices']}</td><td>{r['first_frame_min_sdf_mm']:.4f}</td><td>{r['initialization_max_displacement_mm']:.4f}</td></tr>" for r in rows)
grid=''.join(f"<li>{r['mode']}: 모든 정점의 SDF가 유효 범위를 벗어난 첫 프레임 {r['first_all_vertices_outside_sdf_grid_frame']}; 발가락 이탈 30mm 초과 첫 프레임 {r['first_toe_escape_over_30mm_frame']}.</li>" for r in rows if r['first_all_vertices_outside_sdf_grid_frame'] or r['first_toe_escape_over_30mm_frame'])
summary=('삼각형 접촉 세 방식 모두 검사한 전체 프레임에서 열린 삼각형 내부 관통 0, 최종 발가락 이탈 0을 기록했다.' if stable else '접촉 방식별 관통 및 이탈 결과가 달랐다. 아래 표와 원시 기록을 기준으로 판단해야 한다.')
doc=f'''<!doctype html><html lang="ko"><meta charset="utf-8"><title>11월 26일 실행 결과 보고서</title>
<style>body{{font:16px/1.8 'Malgun Gothic',sans-serif;max-width:1120px;margin:45px auto;padding:0 24px;color:#202832}}h1,h2{{color:#172533}}h2{{margin-top:42px;border-bottom:1px solid #cbd5df;padding-bottom:8px}}table{{border-collapse:collapse;width:100%;font-size:14px}}td,th{{padding:10px;border:1px solid #cbd5df;text-align:left}}th{{background:#edf2f6}}img{{max-width:100%;height:auto}}.lead{{padding:22px;background:#edf5fa;border-left:5px solid #26719d}}.note{{padding:18px;background:#fff5dd}}pre{{background:#f2f4f6;padding:18px;white-space:pre-wrap}}a{{color:#075ba7}}@media print{{body{{font-size:10pt;margin:12mm}}h2{{break-after:avoid}}tr,img{{break-inside:avoid}}}}</style>
<h1>11월 26일 실행 결과 보고서</h1>
<div class="lead"><b>결론</b><p>{summary} 정점 보정만 26회 반복하는 방식은 삼각형 접촉과 같은 결과를 내지 못했다. 추가 검토 후보는 face6이다. CPU 스텝 중앙값이 face26 대비 {speedup6:.2f}배 빠르고, face2보다 형상 차이가 작다. 다만 face6도 face26과 최종 위치 RMS {six['final_rms_position_difference_from_face26_mm']:.2f}mm 차이가 있어 동일 품질의 대체 방식으로 확정하지 않는다. 더 빠른 face2는 RMS {two['final_rms_position_difference_from_face26_mm']:.2f}mm 차이와 큰 국소 변형이 있어 그대로 채택하기 어렵다.</p></div>
<p>이 보고서는 11월 20일 면담의 원리 이해, 동일 입력 비교, 효과 분리, 성능 개선, 발표 근거 정리 요청을 실제 코드와 실행 결과로 확인한다. <a href="분석보고서.html">코드 분석 및 실험 설계</a> · <a href="폴더_정리안.html">폴더 정리안</a> · <a href="실험결과/analysis/comparison.csv">비교 CSV</a> · <a href="실험결과/analysis/summary.json">검증 상세 JSON</a></p>
<h2>1 무엇을 검증했는가</h2>
<p>새 Git 저장소의 이식 소스를 사용해 MSVC Release로 CPU 실험 실행 파일을 새로 빌드했다. 원본 TimeStepController와 SweptFaceContact.h는 변경하지 않았다. 2026년 11월 13일 기록의 frame 0 메시·질량·속도·발 메시·SDF를 공통 모델로 재구성하고 각 방식으로 분기했다. 이는 11월 20일 GUI 영상의 499번째 프레임을 복원한 실험이 아니다.</p>
<table><tr><th>조건</th><th>값</th></tr><tr><td>메시 규모</td><td>정점 2,409개, 천 삼각형 4,772개, 장애물 삼각형 4,728개</td></tr><tr><td>물리 조건</td><td>dt 0.001초, 외력 배율 3.32399988, 천 제약 25회, 마찰 0.1, 중력 (0, −25, 0)</td></tr><tr><td>범위</td><td>방식 5개 × {meta['frames']:,}프레임 × {meta['repeats']}회 반복</td></tr><tr><td>실행 통제</td><td>OpenMP 1스레드, 반복마다 방식 순서 회전, 각 방식은 독립 프로세스</td></tr><tr><td>시작 상태</td><td>위치·속도·이전 위치·직전 위치·가속도 파일 SHA256이 모든 분기에서 동일. 과거 위치와 제약 내부 상태는 저장된 GUI 전체 상태가 아니라 공통 모델 구성에서 재생성됨.</td></tr><tr><td>원본 검증</td><td>새 원본 첫 프레임과 기존 original_controller_final_position.npy의 최대 절대 차이 {s['baseline_reference_max_abs']:.1f}</td></tr><tr><td>실험 코드 기준</td><td>{html.escape(meta['source_commit'])}</td></tr></table>
<h2>2 실제 원리와 같은 입력 비교</h2>
<p>현재 16번은 면 중심의 SDF를 몇 개 추가하는 구현이 아니다. BVH로 장애물 삼각형 후보를 찾고, 이전 천 면과 제안 천 면이 공통 분리 평면 바깥에 있는지 검사한다. 필요하면 위치를 투영하고 이동 비율을 제한한다. 기존 SDF 접촉 처리도 엔진에 남아 있다.</p>
<p>아래 간이 실험은 실제 C++ 헤더를 호출했다. 닫힌 상자 밖에 있는 세 정점의 SDF는 모두 양수지만, 삼각형 내부의 (0,0,0)은 SDF −0.5로 상자 안이다. 정점 검사만으로는 이 교차를 찾을 수 없다. 접촉 코드는 삼각형을 보정했고, 멀리 떨어진 비접촉 대조군의 좌표 변화는 0이었다.</p>
<img src="실험결과/analysis/synthetic_contact.png" alt="정점은 바깥이지만 면이 관통하는 간이 재현과 실제 접촉 보정 결과">
<table><tr><th>방식</th><th>첫 스텝 중앙값 ms</th><th>첫 프레임 관통 정점</th><th>최소 SDF mm</th><th>초기화 최대 이동 mm</th></tr>{first}</table>
<p>삼각형 방식의 초기화에는 5회 보정이 있어 약 {face['initialization_max_displacement_mm']:.4f}mm의 이동이 추가된다. 동일 입력은 이 초기화 직전 기준이다. 초기화 전후 상태를 따로 보존했으므로 전체 효과와 초기화 효과를 혼동하지 않는다.</p>
<img src="실험결과/analysis/frame1_closeup.png" alt="같은 입력의 첫 프레임 원본 정점 반복 삼각형 접촉 확대 비교">
<h2>3 효과를 분리한 장기 실행</h2>
<p>original은 원본, vertex26은 기존 정점 투영을 예측 직후와 매 반복에 적용한다. face26은 현재 16번과 같은 접촉 빈도, face6은 예측 직후와 5회마다, face2는 예측 직후와 마지막에만 접촉 처리한다. 모든 방식에서 천 자체의 제약 반복은 25회다.</p>
<table><tr><th>방식</th><th>CPU 중앙값 ms</th><th>95백분위 ms</th><th>후크 중앙값 ms</th><th>최대 교차 면</th><th>교차 발생 프레임</th><th>최종 발가락 이탈 mm</th><th>최종 변 길이 비율 P95</th></tr>{table}</table>
<p>교차 발생 프레임과 형상 지표는 첫 반복의 값이다. 반복별 최종 위치의 비트 단위 일치 여부는 JSON에 기록했다. 변 길이 비율은 초기 길이에 대한 최종 길이 비율이며, 응력이나 에너지 오차가 아니다. 서로 다른 경로를 거친 최종 형상이 같다는 뜻도 아니다.</p>
<div class="note"><b>관통 0만 보고 성공으로 판단하면 안 된다.</b> 천이 장애물에서 벗어나면 교차가 없어질 수 있고, SDF 격자 밖 정점도 기존 집계에서 제외된다. None은 해당 사건이 관측되지 않았다는 뜻이다.<ul>{grid}</ul></div>
<img src="실험결과/analysis/long_run_comparison.png" alt="시간 관통 면 발가락 이탈 및 유효 SDF 비교">
<img src="실험결과/analysis/final_shape_comparison.png" alt="같은 카메라와 축 범위로 비교한 최종 형상"><h2>4 성능 개선 판단</h2>
<p>face26 중앙값 {face['step_median_ms']:.2f}ms에서 face6 {six['step_median_ms']:.2f}ms, face2 {two['step_median_ms']:.2f}ms로 감소했다. face6은 {speedup6:.2f}배, face2는 {speedup:.2f}배 빠르지만 접촉 지표가 같다고 형상이 같은 것은 아니다.</p><table><tr><th>방식</th><th>face26 대비 최종 RMS 위치 차이 mm</th><th>최대 위치 차이 mm</th><th>최대 변 길이 비율</th></tr>{''.join(f"<tr><td>{r['mode']}</td><td>{r['final_rms_position_difference_from_face26_mm']:.2f}</td><td>{r['final_max_position_difference_from_face26_mm']:.2f}</td><td>{r['final_edge_ratio_max']:.2f}</td></tr>" for r in [face,six,two])}</table><p>최대 변 길이 비율은 face2에서 {two['final_edge_ratio_max']:.2f}배로 커진다. face6을 다음 검토 대상으로 삼되, face26 자체도 국소적으로 큰 변형이 있어 물리적 정확성이 입증된 기준해는 아니다. 원래 16번을 유지하고 다른 힘·메시·시간 간격과 실제 니트 렌더링에서 형상과 진동을 추가 검토해야 한다. GUI의 기본 16번은 자동으로 바꾸지 않았다.</p>
<img src="실험결과/analysis/timing.png" alt="방식별 CPU 스텝 중앙값">
<p>시간 집계는 각 반복의 처음 5프레임을 제외한 CPU 스텝이다. 후크 내부의 보정 크기 기록 오버헤드는 포함하며, 파일 쓰기·SDF 진단·교차 진단·렌더링은 제외한다. 따라서 표를 GUI FPS로 제시하면 안 된다. 각 방식은 장기적으로 다른 상태를 지나므로 전체 경로의 실행 비용 비교다. 같은 입력 한 스텝 비용은 앞 표를 사용한다. 측정 CPU는 Intel Core i5-13600KF이며 코어 affinity는 고정하지 않았다. 절대 성능 수치는 측정 환경의 영향을 받는다.</p>
<p>GPU SDF 전환은 이번에 구현하거나 성능을 측정하지 않았다. 16번의 추가 경로는 SDF 샘플링이 아닌 삼각형 접촉이므로, SDF 업로드만으로 그 비용이 줄어든다고 단정할 수 없다. 우선 빈도 조절을 검증한 뒤 후보 면 탐색과 분리축 검사 등 실제 병목을 세분화하고, 공유 정점 쓰기의 데이터 경합을 검토하는 것이 다음 순서다.</p>
<h2>5 발표 및 사용자가 확인할 자료</h2>
<ol><li>문제 제시: 정점 검사로 놓치는 면 관통. 간이 재현 그림을 사용한다.</li><li>원리 설명: 분리 평면과 이동 제한. 천 제약 반복과 실 데이터 보정을 구분한다.</li><li>동일 입력 근거: 입력 SHA256 및 원본 첫 프레임 좌표 오차 0.</li><li>비교 결과: vertex26과 face26으로 반복 증가만의 효과가 아님을 설명한다.</li><li>최적화: face26·face6·face2의 비용과 형상 지표를 함께 제시한다.</li><li>한계: 하나의 재구성 장면, 1,000프레임, 정적 첫 장애물, 보수적 접촉, 불완전한 교차 진단.</li></ol>
<p>새 PPT나 전체 시뮬레이션 동영상은 이번 산출물에 포함하지 않았다. 대신 발표에 바로 활용할 수 있는 비교 그림과 표, 확대 그림, 원시 상태 및 재현 명령을 제공한다. GUI 렌더링 결과와 GPU 성능은 미검증이다.</p>
<h2>재현 방법</h2><pre>저장소: F:\\GIT - Graduation Project\\2026-graduation-project
브랜치: work/nov26-collision-analysis

python experiments/2026-11-26/generate_replay.py
cmake -S experiments/2026-11-26 -B experiments/2026-11-26/build -G "Visual Studio 17 2022" -A x64
cmake --build experiments/2026-11-26/build --config Release --parallel 4
python experiments/2026-11-26/run_study.py --frames 1000 --repeats 3
python experiments/2026-11-26/analyze_study.py</pre>
<p>원시 실행은 experiments/2026-11-26/results에 저장된다. 이 보고서의 실험결과/raw는 배포용 복사본이다. 각 방식별 metrics.csv, stages.csv, conditions.json, run.log와 input·initialized·frame_1·frame_2·frame_3·최종 프레임 NPY를 열어 확인할 수 있다. run_metadata.json에는 실제 실행 명령과 바이너리 해시가 있다.</p></html>'''
(dest/'실행결과_보고서.html').write_text(doc,encoding='utf8')
print(dest/'실행결과_보고서.html')
