from pathlib import Path
import json,statistics,html,csv,hashlib
r=Path(__file__).resolve().parents[2];out=r/'experiments/2026-12-10/results'
u=Path(__file__).resolve().parents[2]/'research-output/현재 연구';u.mkdir(parents=True, exist_ok=True);docs=r/'docs/2026-12-10';docs.mkdir(parents=True,exist_ok=True)
style='''<style>body{font:17px/1.8 'Malgun Gothic',sans-serif;color:#111;max-width:1150px;margin:35px auto;padding:25px}table{border-collapse:collapse;width:100%;margin:20px 0}th,td{border:1px solid #bbb;padding:9px;text-align:left}h2{margin-top:36px}code{font-family:Consolas,monospace}a{color:#165b91}</style>'''
def table(head,rows):return '<table><tr>'+''.join('<th>'+html.escape(str(x))+'</th>' for x in head)+'</tr>'+''.join('<tr>'+''.join('<td>'+html.escape(str(x))+'</td>' for x in row)+'</tr>' for row in rows)+'</table>'
def save(folder,name,body):
 dest=u/folder;dest.mkdir(exist_ok=True)
 s='<!doctype html><html lang="ko"><meta charset="utf-8">'+style+body+'</html>'
 (dest/name).write_text(s,encoding='utf-8');(docs/name).write_text(s,encoding='utf-8')
modes=[('16','예측 직후 + 1~25','26','순차','이동 전체 제한'),('16-1','5·10·15·20·25','5','순차','이동 전체 제한'),('16-1-1','3·6·9·12·15·18·21·24','8','순차','이동 전체 제한'),('16-1-2','2·4·…·24','12','순차','이동 전체 제한'),('16-1-3','3·6·…·24 + 25','9','순차','이동 전체 제한'),('16-1-4','2·4·…·24 + 25','13','순차','이동 전체 제한'),('16-1-5','25만','1','순차','이동 전체 제한'),('16-1-6','5·10·15·20·25','5','순차','접선 이동 유지'),('16-1-7','5·10·15·20·25','5','면별 계산 → 정점별 모음 / CPU','이동 전체 제한'),('16-1-8','3·6·…·24 + 25','9','면별 계산 → 정점별 모음 / CPU','이동 전체 제한'),('16-2','예측 직후 + 1~25','26','면별 계산 GPU → 정점별 모음 CPU','이동 전체 제한'),('16-3','예측 직후 + 1~25','26','순차','접선 이동 유지')]
body='<h1>16-1 이후 설정과 변인 통제 재점검</h1><p>2026-12-10 · 현재 코드와 저장 데이터 대조. 이전의 Linux 결과 대신 Windows 재실행 결과를 기준으로 한다.</p><h2>1. 설정 목록</h2><p>아래 숫자는 <b>한 프레임 안에서 위치 제약을 25회 푸는 동안의 반복 번호</b>다. 시뮬레이션의 시작 프레임 1·343과 다르다. 호출 수는 limitMotion 호출 횟수이며 내부 면별 계산 횟수와 같지 않다.</p>'+table(['설정','면 보정 시점','프레임당 호출','계산 구조','걸림 제한'],modes)
body+='''<p>순차 구조는 처리된 결과를 다음 계산이 볼 수 있다. 병렬 구조는 각 면을 계산한 뒤 공유 정점의 결과를 모은다. 따라서 16-1-7은 스레드 수만 바뀐 16-1이 아니다. GUI의 16-2는 실제 GPU를 쓰지만, 기존 lab의 prod=16-2는 CPU 대조군이다. GPU 실험은 gpu_face_replay의 gpu=1로 실행한다.</p>
<h2>2. 처음부터 적용 / 중간부터 적용</h2>'''+table(['통제 항목','처음부터 적용','343프레임부터 적용'],[
('GUI 시작 프레임','1','343'),('공통 출발점','초기화 직후 프레임 0','원본 방식으로 계산한 프레임 342'),('모드 적용 전','없음: 첫 물리 갱신부터 선택 모드','1~342는 원본 모드 0'),('모드 적용 구간','1~1,000 / 1,000회 갱신','343~1,000 / 658회 갱신'),('저장 상태 수','초기 상태 포함 1,001','분기 상태 포함 659'),('위치 대조','12개 실행 모두 첫 좌표 비트 일치','11개 실행 모두 분기 좌표 비트 일치'),('실험 질문','관통이 생기기 전부터 예방할 수 있나?','원본으로 진행한 상태에서 전환하면 복구·걸림이 어떤가?'),('현재 유력 대안','16-1-7','16-3')])
body+='''<p><b>코드의 판정:</b> PBDSimulation은 갱신 때 내부 프레임을 1 증가시킨 뒤, 시작 프레임 이상이면 선택 모드를 쓴다. 따라서 343은 342번까지 원본을 계산하고 343번째 갱신에 전환한다. 초기화의 YarnMapper::step은 물리 update를 호출하지 않아 표시 0프레임을 물리 1프레임으로 세지 않는다.</p>
<p>12월 10일 실제 프로그램을 344프레임 실행한 FPS 기록에서도 contact_active가 1~342는 0, 343~344는 1임을 확인했다. 이는 실행 경로의 적용 조건 기록이며, 그 자체가 관통 해결 검증은 아니다.</p>
<p><b>주의:</b> 기존 run_face_contact_16_1.cmd는 재현용으로 시작343이다. run_face_contact_16_1_from_start.cmd는 시작1이다. 프로그램에서 모드를 선택하는 것만으로 시작 프레임이 자동 변경되지는 않는다. 적용된 모드와 시작 프레임을 함께 확인해야 한다.</p>
<h2>3. 무엇을 같게 유지했나?</h2>'''+table(['항목','통제 상태'],[
('장면·입력','같은 천/발 메시, 질량·초기 속도·힘 적용 정점·SDF 입력'),('물리 설정','힘 배율3, dt0.001초, 반복25, 마찰0.1, 중력(0,-25,0), substep1'),('재질','늘어남 강성 0.1/0.1/0.1, 굽힘 0.05, 접촉 강성3000'),('대안의 정확성 비교','모든 대안 실험은 CPU threads=1; 여러 프로세스가 병행 실행돼 시간은 성능 비교에 쓰지 않음'),('GUI 별도 확인','16-1-7의 GUI4스레드 최종 좌표와 물리 재현1스레드가 일치'),('속도 비교','같은 원본342에서 분기, 저장·진단 끄기, 프로세스를 순차 실행, 초반5프레임 제외'),('속도 비교의 범위','CPU1 대 CPU4는 스레드 수 비교; 같은 병렬 구조 CPU 대 GPU가 백엔드 비교'),('시작 상태 검사 범위','위치는 저장 배열로 직접 확인. 중간 속도 배열은 별도 저장돼 있지 않아 독립 파일 비교는 못함; 같은 원본 루프·입력·1스레드 코드로 생성됨')])
body+='''<h2>4. 한 변수의 효과를 볼 수 있는 비교</h2>'''+table(['쌍','분리해서 보는 차이'],[
('16-1-1 ↔ 16-1-3','3회 주기는 같고 마지막25회 검사 추가 여부'),('16-1-2 ↔ 16-1-4','2회 주기는 같고 마지막25회 검사 추가 여부'),('16-1 ↔ 16-1-6','5회 주기는 같고 접선 이동 유지 여부'),('16 ↔ 16-3','매회 검사는 같고 접선 이동 유지 여부'),('16-1 ↔ 16-1-7','호출 시점은 같고 순차 반영 ↔ 면별 계산·정점별 모음 구조'),('16-1-3 ↔ 16-1-8','3회+25 검사는 같고 결과 반영 구조'),('병렬 CPU ↔ 실제 GPU','같은 결과 반영 구조·검사 시점에서 백엔드 변경')])
body+='''<p>16-1 ↔ 16-1-2는 주기가 달라지면서 마지막25 검사도 사라진다. ‘횟수만 늘린 실험’으로 단순 해석하면 안 된다. 16 ↔ 16-2도 결과 반영 구조와 장치가 함께 바뀌므로 순수 GPU 가속 비교가 아니다. 처음부터와 중간부터는 출발 상태·적용 기간이 달라 같은 표에서 승패를 섞어 판단하지 않는다.</p>
<h2>5. 결과는 두 실험군 안에서 따로 읽기</h2>'''
metrics=json.loads((r/'experiments/2026-12-04/review/alternative_metrics.json').read_text())
for start in [1,343]:
 body+=f'<h3>시작 {start}</h3>'+table(['모드','교차 면 최대 / 끝','장기 고정 정점','마지막 최대 변 배율'],[(x['mode'],f"{x['cross_max']} / {x['cross_end']}",x['frozen50'],f"{x['edge_ratio_max_end']:.2f}") for x in metrics if x['start']==start])
body+='''<p>장기 고정은 움직일 수 있는 점이 50회 이상 연속 갱신에서 정확히 같은 위치였다는 기준이다. 한 장면·한 힘 조건의 결과이며 자기 교차·뒤집힘·모든 연속 교차는 완전 검증하지 않았다. 정확성 대안 실험을 여러 시드·여러 장면으로 반복한 결과도 아니다.</p><p>근거: FaceContactSchedule.h, PBDSimulation.cpp, run_alternatives.py, lab.cpp, alternative_metrics.json, results/control_audit.json. 기존 동작 실험은 재실행하지 않고 저장 좌표와 코드·로그를 재점검했다.</p>'''
save('06_설정과변인통제','설정_목록과_변인통제.html',body)

timing=json.loads((out/'gpu_profile_summary.json').read_text());precision=json.loads((out/'precision_summary.json').read_text())
def mean_case(name,key):return statistics.mean(x[key] for x in timing if x['case'].rsplit('_',1)[0]==name)
profiles=[x for x in timing if x['case'].startswith('gpu_profile')]
phases={k:statistics.mean(x['mean_call'][k] for x in profiles) for k in profiles[0]['mean_call']}
strict=statistics.mean(x['median_ms'] for x in precision['timing'] if x['kind']=='strict');fast=statistics.mean(x['median_ms'] for x in precision['timing'] if x['kind']=='fp32')
body='''<h1>GPU가 느린 이유: 단계별 실측</h1><p>2026-12-10 · RTX3070 / 현재 Windows 실행 파일. GPU 전송만의 문제라는 이전 추정에서 더 나아가, 실제 실행 시간과 정밀도 대조 실험으로 확인했다.</p><h2>1. 전체 물리 스텝 재측정</h2>'''+table(['같은 병렬 구조','스텝 중앙값 평균(ms)'],[(n,f'{mean_case(n,"step_median_ms"):.3f}') for n in ['cpu1','cpu4','gpu','gpu_profile']])
body+='''<p>각 조건 2회 순차 실행. 원본342에서 분기해343~378의36스텝을 실행하고 처음5개를 제외한31개의 중앙값을 구한 뒤 두 실행값을 평균했다. gpu는 측정 장치가 꺼진 실제 경로, gpu_profile은 단계별 측정을 켠 경로다. 렌더링·저장·진단 제외. CPU와 GPU는 같은 병렬 갱신 구조다.</p><h2>2. 호출 한 번의 시간</h2>'''+table(['구간','평균 ms'],[(n,f'{phases[k]:.4f}') for n,k in [('CPU 후보·입력 준비','prepare_ms'),('GPU 컨텍스트 전환','context_ms'),('업로드/설정','upload_ms'),('명령 발행','dispatch_ms'),('결과 읽기 + GPU 완료 대기','readback_wait_ms'),('GPU 실제 실행 구간','gpu_elapsed_ms'),('컨텍스트 복귀','restore_ms')]])
body+=f'''<p><b>GPU 실행 약 {phases['gpu_elapsed_ms']:.2f}ms가 결과 읽기 대기 약 {phases['readback_wait_ms']:.2f}ms의 대부분과 겹친다.</b> 업로드는 약 {phases['upload_ms']:.2f}ms다. 따라서 큰 지연을 단순 복사 비용으로 설명할 수 없다. 동기식 읽기에서 GPU 연산 완료를 기다리는 구조다. GPU 실행 시간과 CPU의 기다린 시간을 더하면 이중 계산이므로 합산하지 않았다.</p>
<p>16-2의 limitMotion은 한 프레임26회이고, 매 호출마다 밀어내기와 이동 제한의 두 GPU 패스가 있어 <b>프레임당52회</b> GPU 실행·읽기 동기화가 일어난다. 초기화에는 추가5회가 있다. 이번 계측은 각 실행에서 초기5회와 첫5프레임을 제외한1,612호출을 분석했다.</p>
<h2>3. 배정밀도 연산의 영향: 같은 입력 A/B</h2><p>생산 셰이더는 CPU 결과와 맞추기 위해 나눗셈과 제곱근을 double로 계산한 뒤 float로 반올림한다. 이 두 경로만 float 연산으로 바꾼 별도 실험 실행 파일을 만들었다. 원본343 상태에서 캡처한 동일한 입력·면 후보를 고정하고, 초기10회 제외100회씩 두 번 측정했다. 두 번째 실행에서는 순서를 뒤집었다.</p>'''+table(['고정 입력 GPU 백엔드','호출 중앙값 평균'],[('기존 정밀 연산',f'{strict:.3f}ms'),('실험용 float 연산',f'{fast:.3f}ms'),('차이',f'{strict/fast:.2f}배')])
body+=f'''<p>출력 성분 {precision['output_different_components']}개가 달랐고, 최대 차이는 {precision['max_output_difference']:.9g}였다. 이 입력은 밀어내기 패스이므로 차이의 단위는 m다. 이 결과로 정밀 연산이 느려지는 원인 하나임을 확인했다. 단일 고정 입력의 백엔드 측정이므로 전체 시뮬레이션이 {strict/fast:.2f}배 빨라진다는 뜻은 아니다.</p><p><b>실험용 float 커널은 기존16-2에 적용하지 않았다.</b> 단일 입력의 오차가 작아도 충돌 경계 선택과 누적 궤적까지 안전하다는 근거는 아니다. 원래 엄격한 정밀도를 유지한 GPU 계약 테스트는 변경 후에도 통과했다.</p>
<h2>4. 다음 개선 방향</h2><p>정밀 연산의 선택적 사용을 검토하려면 경계에서 CPU와 결과가 달라지는지 다시 검사해야 한다. CPU와GPU를52회 왕복하는 구조를 줄이려면 후보 준비·정점 결과 모으기를 포함한 더 큰 계산 묶음을 GPU에 남기는 변경도 필요하다. 현재 실용적인 기준은 CPU4스레드 경로다.</p><p>근거: results/gpu_profile_summary.json, precision_summary.json, gpu_contract.log. 프로파일러는 MADYPG_GPU_PROFILE 환경변수를 설정한 경우만 켜진다. 정상 실행에서 계측용 GPU 쿼리는 추가하지 않는다.</p>'''
save('04_GPU','2026-12-10_GPU_병목측정.html',body)

body='''<h1>FPS 표시와 실행별 자동 저장</h1><p>2026-12-10 · 기존 mesh2yarns / mesh2yarns_debug / mesh2yarns_projection 실행 파일에 반영했다.</p>
<h2>사용 방법</h2><ol><li>기존 바로가기로 시뮬레이션을 실행한다.</li><li>작업실 상단에서 FPS와 CSV 저장 경로를 확인한다.</li><li>새로 시작하려면 ‘같은 설정으로 초기화’ 또는 ‘설정 적용 + 초기화’를 누르고 실행한다. 매번 새 파일이 만들어진다.</li></ol><p>일시정지 후 계속, 한 프레임 실행, N프레임 실행은 같은 실험이므로 같은 파일에 이어 쓴다. 초기화만 하고 실행하지 않으면 빈 실행 기록은 만들지 않는다.</p>
<h2>저장 위치</h2><p>기본은 실행 작업 폴더의 <code>fps_logs/run_고유번호/</code>다. 제공된 바로가기는 MADYPG 폴더에서 실행하므로 <code>./MADYPG/fps_logs</code>에 저장된다. 프로그램에서 표시하는 경로가 실제 경로다.</p><p><code>fps.csv</code>에는 프레임마다 한 행, <code>config.json</code>에는 모드·시작 프레임·힘·dt·마찰·반복·스레드 수·초기 렌더링 설정이 들어간다. 경로를 바꾸려면 <code>--fps-outputdir=경로</code>를 사용한다.</p>
<h2>숫자의 뜻</h2>'''+table(['열','의미'],[
('simulation_frame','표시된 시뮬레이션 프레임'),('interval_ms / fps','연속된 시뮬레이션 프레임 완료 사이 시간 / 그 역수'),('fps_mean_60','최근 최대60구간의 총 프레임 수 ÷ 총 시간. 개별FPS의 산술평균이 아님'),('frame_work_ms','현재 drawEvent 시작부터 완료까지. 루프 대기는 제외'),('update_ms','YarnMapper 갱신·메시 갱신 시간. 물리 계산만의 시간이 아님'),('rendered','화면 렌더링 경로면1, 숨김 실행이면0'),('auto_capture / loop_limit_ms','자동 상태 저장 설정 / 최소 루프 간격'),('contact_active','현재 프레임이 선택한 비원본 시퀀스 적용 구간인지 여부'),('run_elapsed_s','파일 시작 후 벽시계 시간. 일시정지 포함')])
body+='''<p>FPS는 렌더링·상태 저장·루프 대기를 포함한 실행 처리량이다. GPU 작업만을 측정한 시간이 아니다. 기본16ms 루프 제한 때문에 가벼운 장면은 약62.5FPS 부근에서 제한될 수 있다. 정확한 속도 비교에는 해상도·렌더링·자동 저장·루프 제한·스레드 수·시작 프레임을 같게 유지해야 한다. 실행 중 렌더링 설정 변경은 별도 실험으로 다시 시작하는 것이 좋다.</p>
<p>일시정지 구간은 FPS에서 제외한다. 시작·재개 직후 첫 행은 비교할 이전 완료 시점이 없어 interval/fps 칸을 비워 둔다. 연속 실행하지 않는 단일 스텝도 처리 시간은 저장하지만 FPS는 비어 있을 수 있다. 정지 상태에서 화면만 새로 그리는 프레임은 CSV에 넣지 않는다.</p>
<p>60행마다 버퍼를 디스크에 쓰고, 정지·초기화·정상 종료 시에도 반영한다. 강제 종료 시 마지막 버퍼 일부는 남지 않을 수 있다. 이전 기록을 덮어쓰지 않도록 실행마다 고유 폴더를 만든다. 저장 실패는 작업실에 표시한다.</p>
<h2>검증한 범위</h2><ul><li>기록기: FPS 간격, 정지 시간 제외, 재시작 파일 분리, 기존 파일 보존, flush, 쓰기 실패 검사 통과.</li><li>실제 프로그램: CPU8프레임, GPU6프레임, 시작343의344프레임 각각 행 수·프레임·적용 여부·설정 확인.</li><li>화면 렌더링 포함4프레임 실행: rendered=1의 CSV 확인. UI 픽셀을 별도 자동 캡처해 확인한 것은 아님.</li><li>Release 빌드와 기존 GPU 계약 검사 통과. 기존 Model.cpp 경고는 남아 있으나 새 빌드 오류는 없음.</li></ul><p>기존 12월4일 코드 해설은 당시 코드 스냅샷이다. 이번 추가분은 MainApplication.cpp / MainApplication.h와 utils/FpsRecorder.h를 읽으면 된다. Git 커밋·푸시는 하지 않았다.</p>'''
save('07_FPS','FPS_사용법.html',body)

landing=u/'00_현재상황.html';s=landing.read_text(encoding='utf-8') if landing.exists() else '';marker='<h2>12월 10일 추가 확인</h2>'
if s and marker not in s:
 s=s.replace('<h2>1. 코드 해설 읽기</h2>',marker+'<p><a href="06_설정과변인통제/설정_목록과_변인통제.html">설정 목록·시작1/343 변인 통제</a> / <a href="04_GPU/2026-12-10_GPU_병목측정.html">GPU 병목 실측</a> / <a href="07_FPS/FPS_사용법.html">FPS 표시·자동 저장 사용법</a></p><h2>1. 코드 해설 읽기</h2>')
 landing.write_text(s,encoding='utf-8')
rendered=list((out/'rendered_fps').glob('*/fps.csv'));assert len(rendered)==1
rr=list(csv.DictReader(rendered[0].open()));assert len(rr)==4 and all(x['rendered']=='1' for x in rr)
assert all(x['contact_active']=='1' for x in rr)
manifest={str(p.relative_to(r)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [r/'MADYPG/src/MainApplication.cpp',r/'MADYPG/src/MainApplication.h',r/'MADYPG/src/utils/FpsRecorder.h',r/'MADYPG/src/mesh/FaceContactGpu.cpp',r/'MADYPG/src/mesh/FaceContactGpuShader.h',r/'MADYPG/bin/mesh2yarns_projection.exe']}
(out/'validated_manifest.json').write_text(json.dumps(manifest,indent=2))
print('Created three reports; rendered FPS CSV validated; build/source hashes saved')
