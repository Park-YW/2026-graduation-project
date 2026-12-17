from pathlib import Path
import json,statistics,html,hashlib
r=Path(__file__).resolve().parents[3];out=Path(__file__).parent/'results';u=Path(__file__).resolve().parents[3]/'research-output/현재 연구';u.mkdir(parents=True, exist_ok=True)
checks=json.loads((out/'start1_checks.json').read_text());coords=json.loads((out/'previous_positions_check.json').read_text());perf=json.loads((out/'gather_summary.json').read_text())
def avg(start,backend,key):return statistics.mean(x[key] for x in perf if x['start']==start and x['backend']==backend)
def table(head,rows):return '<table><tr>'+''.join('<th>'+html.escape(str(x))+'</th>' for x in head)+'</tr>'+''.join('<tr>'+''.join('<td>'+html.escape(str(x))+'</td>' for x in row)+'</tr>' for row in rows)+'</table>'
body='''<h1>처음부터 적용 재검수와 GPU 공유 비용</h1><p>2026-12-10 재검수. 생산 물리 코드·셰이더·기존 바로가기 설정은 변경하지 않았다. 별도 실험 실행 파일에서만 세부 시간을 계측했다.</p>
<h2>1. 처음부터 적용하는 설정 재검수</h2><p>기존 프로그램의 실제 실행 파일에서 각 모드를 시작1·힘3·dt0.001·반복25·마찰0.1·CPU1스레드로 5프레임 실행했다. FPS의 적용 여부뿐 아니라, 실제 면 보정 경로가 출력하는 FACE16 로그도 확인했다. 16-2는 NVIDIA GPU 백엔드 시작 로그를 확인했다.</p>'''
body+=table(['설정','시작값','실제 면 보정 경로 로그','기존 좌표 대조'],[(x['mode'],1,'1·2·3·4·5프레임','0·1·5프레임 비트 일치') for x in checks])
body+='''<p>11개 설정 × 3개 상태 = 33개 좌표 배열이 기존 결과와 모두 비트 단위로 같았다. <b>이번 재실행은 시작 동작 검수 5프레임</b>이며, 각 모드의 장기 안정성을 새로1,000프레임 검증한 것은 아니다. 기존 시작1의1,000프레임 결과에서는16-1-7이 교차·장기고정0인 유력 대안이다.</p>
<h2>2. 수동으로 실행해도 처음부터인가?</h2><p><b>적용된 시작값이1이면 그렇다. 모드 선택만으로 시작값이1로 바뀌지는 않는다.</b></p><ol><li>실행 파일을 직접 시작하면 기본 시작값은1이다.</li><li>모드 목록에서 원하는 설정을 선택한다.</li><li>‘시퀀스 시작 프레임’이1인지 확인한다.</li><li>‘설정 적용 + 초기화’를 누른다. 위쪽 ‘현재 물리 시퀀스’가 선택한 모드로 바뀌어야 한다.</li><li>계속 또는 한 프레임 실행을 누른다.</li></ol>
<p>실제 창에서16-1-7을 수동 선택하고, 시작1 상태로 적용·초기화한 뒤 한 프레임을 실행했다. 설정 파일은 physics_sequence=25(16-1-7), sequence_start=1이었고, 로그는 FACE16,1부터 나왔다. 목록만 바꾸고 적용을 누르기 전에는 현재 모드는 원본00으로 남아 있는 것도 화면에서 확인했다.</p>
<p><b>예외:</b> 기존 run_face_contact_16_1.cmd는 시작343이다. 이 바로가기로 열고 모드만 변경하면343이 유지된다. run_face_contact_16_1_from_start.cmd 및16-1-1~8·16-2·16-3 바로가기는 기본 시작1이다. 인수로 시작값을 별도 덮어쓰는 경우에는 그 값이 우선한다. 재현용343 바로가기를 임의 변경하지 않았다.</p>
<h2>3. GPU의 정점끼리 정보를 공유하느라 느린가?</h2><p><b>현재 구현은 GPU 정점 스레드끼리 정보를 교환하며 기다리는 방식이 아니다.</b> GPU 작업 단위는 정점 하나가 아니라 천 삼각형 면 하나다.</p>
<pre>CPU: 주변 발 면 후보와 정점 좌표 준비
  ↓ 업로드
GPU: 천 면마다 독립 계산
     공통 정점 좌표는 읽기만 함
     각 면의 세 모서리 결과는 자기 전용 공간에 기록
  ↓ GPU 완료 대기 + 결과 읽기
CPU: 같은 정점을 공유하는 면들의 결과를 모음
CPU: 다음 위치 제약 반복으로 진행</pre>
<p>생산 셰이더에는 스레드 간 shared 메모리, atomic 갱신, 셰이더 내부 barrier가 없다. 대신 CPU의 glMemoryBarrier와 동기식 glGetBufferSubData가 GPU 결과 완료를 보장한다. 이는 정점끼리의 잠금 경쟁과 다른 비용이다.</p>
<h2>4. CPU와 같은 구조로 다시 비교</h2><p>모두16-2와 같은26회 보정·면별 계산 후 정점별 모음 구조로 비교했다. CPU는1/4스레드, GPU 경로의 CPU 부분은1스레드다. 같은 입력과 힘3 조건에서 렌더링·진단·좌표 저장을 끄고 순차 실행했다. 각 조건2회, 두 번째는 실행 순서를 뒤집었다.</p>'''
body+=table(['실험 구간','CPU1스레드','CPU4스레드','GPU'],[(label,*[f'{avg(start,b,"step_median_ms"):.2f}ms' for b in ['cpu1','cpu4','gpu']]) for start,label in [(1,'처음부터: 1~21 실행, 6~21 측정'),(343,'원본342에서 분기: 343~363 실행, 348~363 측정')]])
body+='''<p>전체 물리 스텝은 초기5회 제외16스텝 중앙값을 구한 뒤2회 값을 평균했다. FPS나 전체1,000프레임 평균이 아니다. 초기에는 접촉 상황이 달라 GPU 비용도343 이후보다 작다.</p>'''
body+=table(['공유 정점 결과 모으기 / 프레임','CPU1','CPU4','GPU경로의 CPU'],[(f'시작{start}',*[f'{avg(start,b,"vertex_gather_mean_ms"):.3f}ms' for b in ['cpu1','cpu4','gpu']]) for start in [1,343]])
body+='''<p>모으기 시간은 초기 준비를 포함한 전체21스텝 누적값÷21이다. 위 전체 스텝 중앙값과 표본·통계가 다르므로 정확한 비중으로 나누지는 않는다. 그래도 GPU경로의 약0.65~0.68ms는69~265ms의 전체 시간보다 훨씬 작아, 모으기 작업 자체가 큰 병목이라는 가설은 이번 결과로 지지되지 않는다.</p>
<h2>5. 실제로 큰 비용</h2><ul><li>GPU는 매 프레임26회 보정마다 밀어내기·이동 제한의2패스를 실행한다. 총52회 GPU 실행·CPU 읽기 동기화가 발생한다.</li><li>343 이후 구간의 GPU 계산은 패스당 약4.26ms, 읽기·대기는 약4.38ms다. 이 두 시간은 겹치므로 더하면 안 된다. 업로드는 약0.04ms로 훨씬 작다.</li><li>앞선 고정 입력 실험에서 나눗셈·제곱근의double 경로를float로 바꾸면2.49ms→0.56ms로 빨라졌지만 출력72개 성분이 달랐다. 정확도를 맞추기 위한 연산 비용이 원인 하나임은 확인됐으나, 그 커널을 검증된 시뮬레이션 대안으로 채택하지 않았다.</li></ul>
<p><b>결론:</b> 현재 메시 크기·정밀도·알고리즘에서는 CPU4스레드가 더 빠르다. GPU의 계산 비용과 반복적인CPU↔GPU 동기화가 크며, ‘정점끼리GPU정보 공유가 필요해서 느리다’는 설명은 현재 코드 구조와 맞지 않는다. GPU의 일반적인 성능이 CPU보다 낮다는 뜻은 아니다.</p>
<p>GPU 개선을 계속한다면 정점 모으기만 옮기는 것보다, 정밀도 유지 방법과 위치 제약까지 포함한 큰 계산 묶음을 GPU에 남기는 설계를 검토해야 한다. 메모리 접근·분기·레지스터 점유율의 세부 영향은 GPU 하드웨어 프로파일러로 따로 측정하지 않았으므로 단정하지 않는다.</p>
<h2>근거 파일</h2><p>experiments/2026-12-10/recheck/results의 start1_checks.json, previous_positions_check.json, manual_ui2.log, manual_ui2/run_0001/run_config.json, gather_summary.json. 별도 ProfiledFaceContact.h는 생산 헤더를 복사해 CPU 면 검사·정점 모으기에 타이머만 붙였다. 기존 생산 실행 파일은 변경하지 않았다.</p>'''
style='<style>body{font:17px/1.8 "Malgun Gothic",sans-serif;max-width:1100px;margin:40px auto;padding:20px;color:#111}table{border-collapse:collapse;width:100%}th,td{border:1px solid #bbb;padding:9px;text-align:left}h2{margin-top:36px}pre{background:#f3f3f3;padding:18px}</style>'
page='<!doctype html><html lang="ko"><meta charset="utf-8">'+style+body+'</html>'
name='처음부터_재검수와_GPU공유비용.html'
(u/'06_설정과변인통제').mkdir(exist_ok=True)
(u/'06_설정과변인통제'/name).write_text(page,encoding='utf-8');(r/'docs/2026-12-10'/name).write_text(page,encoding='utf-8')
p=u/'00_현재상황.html';s=p.read_text(encoding='utf-8') if p.exists() else '';label='처음부터 재검수·수동 실행·GPU 정보 공유 비용'
if s and label not in s:s=s.replace('<h2>12월 10일 추가 확인</h2>','<h2>12월 10일 추가 확인</h2><p><a href="06_설정과변인통제/'+name+'">'+label+'</a></p>');p.write_text(s,encoding='utf-8')
manifest=json.loads((r/'experiments/2026-12-10/results/validated_manifest.json').read_text());same={k:hashlib.sha256((r/k).read_bytes()).hexdigest()==v for k,v in manifest.items()}
(out/'production_unchanged.json').write_text(json.dumps(same,indent=2));assert all(same.values())
print('Report saved; production source and binary hashes unchanged')
