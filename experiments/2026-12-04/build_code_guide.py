"""Build a local Korean code-reading document from a verified source snapshot."""
from pathlib import Path
import html,json,hashlib,re,csv
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'docs/2026-12-04/code-guide';(OUT/'source').mkdir(parents=True,exist_ok=True)
SRC=ROOT/'MADYPG/src'
OWN=sorted(p for p in SRC.rglob('*') if p.suffix in ('.h','.cpp') and 'dependencies' not in p.parts)
DEP=['dependencies/PositionBasedDynamics/Simulation/TimeStepController.cpp','dependencies/PositionBasedDynamics/Simulation/SimulationModel.cpp','dependencies/PositionBasedDynamics/Simulation/Constraints.cpp','dependencies/PositionBasedDynamics/Simulation/CubicSDFCollisionDetection.cpp','dependencies/PositionBasedDynamics/PositionBasedDynamics/TimeIntegration.cpp','dependencies/PositionBasedDynamics/PositionBasedDynamics/PositionBasedDynamics.cpp','dependencies/PositionBasedDynamics/Simulation/ParticleData.h']
FILES=OWN+[SRC/p for p in DEP]
CSS='*{box-sizing:border-box}body{margin:0;color:#203044;background:#f4f6f8;font:16px/1.8 "Malgun Gothic",sans-serif}main{max-width:1100px;margin:36px auto;padding:36px;background:white;border-radius:12px}h1{font-size:30px}h2{margin-top:50px;border-bottom:2px solid #b5cfda;padding-bottom:10px}h3{margin-top:28px}a{color:#05639b}table{width:100%;border-collapse:collapse;margin:18px 0}th,td{border:1px solid #d9e0e7;padding:10px;vertical-align:top}th{background:#eaf1f7}pre{overflow:auto;background:#132434;color:#eaf2f7;padding:16px;font:13px/1.7 Consolas,monospace;tab-size:2;max-height:680px}pre a{color:#86b4d1;text-decoration:none;display:inline-block;width:44px;user-select:none}.note{border-left:5px solid #3296b3;background:#eff8fa;padding:16px}details{border:1px solid #d8e1e7;padding:12px;margin:14px 0}summary{cursor:pointer;font-weight:bold}nav{background:#edf3f7;padding:16px;columns:2}section{scroll-margin-top:18px}code{font-family:Consolas,monospace}pre code{background:none}small{color:#566b7c}.line:target{background:#41536a;display:block}.answer{background:#f1f5e9;padding:12px}@media print{body{background:white}main{margin:0;padding:0}pre{max-height:none;white-space:pre-wrap}nav{display:none}details{break-inside:avoid}h2{break-before:page}}'
def esc(s):return html.escape(str(s))
def key(path):return path.replace('/','__')+'.html'
def source_link(path,line=1,label=None):return f'<a href="source/{key(path)}#L{line}">{esc(label or path)}:{line}</a>'
def code(path,a,b):
 lines=(SRC/path).read_text(encoding='utf8',errors='replace').splitlines()
 assert 1<=a<=b<=len(lines),(path,a,b,len(lines))
 return '<p>'+source_link(path,a)+'</p><pre>'+''.join(f'<span><a href="source/{key(path)}#L{i}">{i}</a>{esc(lines[i-1])}</span>\n' for i in range(a,b+1))+'</pre>'
def block(title,body):return '<h3>'+title+'</h3>'+body
def para(s):return '<p>'+s+'</p>'
def table(headers,rows):return '<table><tr>'+''.join('<th>'+esc(x)+'</th>' for x in headers)+'</tr>'+''.join('<tr>'+''.join('<td>'+str(x)+'</td>' for x in row)+'</tr>' for row in rows)+'</table>'
manifest=[]
for p in FILES:
 rel=p.relative_to(SRC).as_posix();text=p.read_text(encoding='utf8',errors='replace');lines=text.splitlines()
 page=f'<!doctype html><html lang="ko"><meta charset="utf-8"><title>{esc(rel)}</title><style>{CSS}</style><main><a href="../index.html">해설로 돌아가기</a><h1>{esc(rel)}</h1><p>2026-12-04 소스 스냅샷 · {len(lines)}줄. 줄 번호를 누르면 해당 줄 주소로 이동합니다.</p><pre>'+''.join(f'<span class="line" id="L{i}"><a href="#L{i}">{i}</a>{esc(s)}</span>\n' for i,s in enumerate(lines,1))+'</pre></main></html>'
 (OUT/'source'/key(rel)).write_text(page,encoding='utf8')
 manifest.append({'path':rel,'lines':len(lines),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'external':'dependencies' in p.parts})
(OUT/'source_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
sections=[]
def add(id,title,body):sections.append((id,title,body))
add('scope','0. 이 자료를 읽는 방법',para('목표는 코드를 외우는 것이 아니라, 입력이 어디서 들어와 어떤 순서로 위치와 속도를 바꾸는지 설명할 수 있게 되는 것이다. 먼저 1~3절로 용어와 문법을 잡고, 4~8절의 실제 코드를 읽는다. 9절은 걸림 원인, 10절은 GPU 전환이다.')+para('해설 범위: 16-1의 전체 충돌 클래스와 호출 경로, 여기에 연결되는 물리 계산·C++ 문법·GPU 경계. 프로젝트 자체 C++ 74개 파일(10,835줄)은 마지막에 원문 탐색기로 제공한다. UI·렌더링·파일 입출력 전체를 줄마다 해설했다는 뜻은 아니다. 외부 라이브러리는 실제 경로에 필요한 7개 파일을 추가했다.')+para('줄 번호는 현재 소스에서 직접 추출했다. 이 자료의 원문은 스냅샷이므로 앞으로 코드가 바뀌면 build_code_guide.py로 다시 생성해야 한다. 생산 코드에는 해설이나 GPU 실험을 끼워 넣지 않았다.'))
add('big','1. 먼저 이해할 그림: 천을 움직이고, 실 모양을 입힌다',para('실처럼 보이는 가닥 하나하나가 모두 발과 충돌하는 구조가 아니다. 먼저 삼각형으로 된 천의 베이스 메시를 물리 계산으로 움직인다. 그 위에 촘촘한 실 모양을 배치·변형해 화면에 그린다. 베이스 메시의 한 점이 걸리면 그 위의 실 모양도 따라 늘어난다.')+table(['단계','쉽게 말하면','대표 코드'],[
['사용자 입력','16-1, 시작 프레임, 힘을 정하고 새 실험 시작',source_link('MainApplication.cpp',1597)],
['베이스 메시 물리','천 정점의 위치·속도를 계산',source_link('mesh/PBDSimulation.cpp',554)],
['추가 면 충돌','천 삼각형이 발을 통과하지 않도록 이동을 보정',source_link('mesh/SweptFaceContact.h',134)],
['실 형태 계산','베이스 메시 변형에 맞춰 실 좌표를 만듦',source_link('yarns/YarnMapper.cpp',145)],
['화면 표시','GPU가 삼각형과 실을 그림',source_link('render/YarnDrawable.h',1)]])+ '<pre>설정 적용 → 초기 상태 생성\n반복: 힘 → 위치 예측 → [천 형태 보정 + 필요한 때 면 충돌 보정] ×25\n      → 속도 재계산 → 기존 SDF 접촉·속도 보정\n      → 베이스 메시 동기화 → 실 변형·매핑 → 렌더링</pre>'+para('16-1은 위 흐름 전체를 교체하지 않는다. 원래 물리 계산 도중에 면 충돌 함수를 5회 끼워 넣는다. 기존 SDF 처리도 남아 있다.'))
add('syntax','2. 이 코드에서 쓰는 C++ 문법',table(['문법','읽는 방법','이 프로젝트에서 중요한 이유'],[
['<code>float / Real / int / bool</code>','실수 / 프로젝트가 정의한 실수형 / 정수 / 참·거짓','좌표·시간·거리에는 단위가 따로 저장되지 않는다. 0.0002m = 0.2mm.'],
['<code>Vector3r</code>','x,y,z를 가진 3차원 벡터','점의 위치, 이동량, 방향에 같은 자료형을 써도 의미는 다르다.'],
['<code>auto x = ...</code>','오른쪽에서 자료형을 추론하고 값을 받음','객체 종류에 따라 복사가 생길 수 있다.'],
['<code>auto&amp; x = pd.getPosition(i)</code>','실제 위치 저장소에 별명을 붙임','x를 바꾸면 입자 위치가 바뀐다. 이번 걸림 코드의 핵심.'],
['<code>const auto&amp;</code>','복사하지 않고 읽기만 하는 참조','발 삼각형을 읽을 때 쓰며, 이 참조로 수정하지 못한다.'],
['<code>T* / p-&gt;f()</code>','객체 주소 / 그 주소의 함수 호출','<code>ts-&gt;step()</code>은 물리 컨트롤러의 함수를 실행한다.'],
['<code>std::vector&lt;T&gt;</code>','길이가 늘어날 수 있는 배열','정점·삼각형·후보 목록을 보관한다. 인덱스는 0부터.'],
['<code>std::array&lt;V,3&gt;</code>','항상 세 벡터인 배열','삼각형의 세 꼭짓점.'],
['<code>class / struct / public / private</code>','데이터와 함수를 묶고 접근 범위를 정함','SweptFaceContact가 발·천·이전 위치·검색 트리를 기억한다.'],
['<code>using Tri = ...</code>','자료형에 짧은 이름을 붙임','다른 데이터를 만드는 코드가 아니라 이름을 정하는 코드.'],
['<code>std::unique_ptr / make_unique</code>','객체 수명을 한 소유자가 관리','faceContact를 처음 필요할 때 만들고 이후 재사용한다.'],
['<code>[&amp;](unsigned iteration){...}</code>','주변 변수를 참조하는 작은 함수(람다)','물리 반복 도중 호출할 충돌 처리를 전달한다.'],
['<code>for(auto&amp; f:cloth)</code>','천의 각 면을 하나씩 참조','f 안의 후보 캐시를 실제로 바꾼다.'],
['<code>continue / return</code>','현재 반복 건너뛰기 / 함수 종료','검사를 통과한 후보를 빠르게 제외한다.'],
['<code>static / constexpr</code>','객체별 상태 없이 호출 가능 / 컴파일 때 정해지는 상수','needsContact는 입력으로 계산하고 skin은 고정 여유 거리.'],
['<code>condition ? A : B</code>','조건이 맞으면 A, 아니면 B','시작 프레임 전에는 mode=0.'],
['<code>++n / n % 5</code>','먼저 1 증가 / 5로 나눈 나머지','프레임 카운트와 5회마다 실행하는 조건.'],
['<code>static_cast&lt;T&gt;</code>','명시적으로 자료형을 변환','컨트롤러의 실제 형식을 알고 확장 함수를 부른다.'],
['<code>#include / #pragma once</code>','다른 선언을 불러옴 / 헤더 중복 포함 방지','프로그램 실행 순서와는 다른 컴파일 단계.'],
['<code>#pragma omp parallel</code>','CPU 스레드 병렬 실행 지시','GPU 실행이 아니다.'],
['<code>std::min / std::clamp</code>','작은 값 선택 / 일정 범위로 잘라냄','여러 면 중 가장 작은 이동 비율이 정점에 적용된다.']])+para('주의: 코드 주석도 틀릴 수 있다. applyForce의 <code>note setting, not adding</code> 주석과 달리 실제 연산자는 <code>+=</code>이므로 속도에 더한다. 설명은 실행되는 문장을 기준으로 한다.'))
add('data','3. 데이터와 수학을 먼저 구분한다',table(['이름','의미','혼동하지 말 것'],[
['<code>pd.getPosition(i)</code>','현재 보정 중인 정점 위치','최종 확정 위치가 아닐 수도 있다.'],
['<code>pd.getOldPosition(i)</code>','PBD가 프레임 적분 전에 저장한 위치','속도를 다시 계산할 때 쓰는 기준.'],
['<code>SweptFaceContact::old[i]</code>','마지막 면 충돌 처리에서 저장한 위치','위의 PBD oldPosition과 서로 다른 배열이다.'],
['<code>a / b / o.p</code>','이전 천 삼각형 / 이동하려는 천 삼각형 / 발 삼각형','old 삼각형과 새 삼각형을 함께 검사한다.'],
['<code>n / level</code>','평면의 단위 법선 / 평면 위치','n·x=level인 무한 평면. 발 삼각형 그 자체가 아니다.'],
['<code>skin</code>','삼각형 보정용 여유 거리 0.2mm','기존 SDF 접촉 허용거리 5mm와 다르다.'],
['<code>fraction[i]</code>','이번 이동을 허용할 비율 0~1','속도·힘·질량이 아니다.'],
['<code>getInvMass(i)</code>','1/질량. 0이면 고정 정점 취급','값이 양수여도 충돌 로직 때문에 움직임이 취소될 수 있다.']])+para('<code>dot(n,x)</code>는 점 x가 방향 n에서 얼마나 떨어져 있는지 나타내는 투영값이다. <code>cross(e1,e2)</code>는 두 변에 수직인 방향을 만든다. <code>norm()</code>은 벡터 길이, <code>normalized()</code>는 길이 1인 방향이다. 평면 방향 거리 <code>dot(n,x)-level</code>과 SDF는 다른 계산이다.')+para('<code>x_new=old+fraction*(proposed-old)</code>에서 fraction=1이면 원하는 곳까지, 0.5면 절반, 0이면 이전 위치에 남는다. 벡터 전체에 곱하므로 표면을 따라 옆으로 가는 성분도 줄어든다.'))
add('entry','4. UI 선택부터 한 프레임 시작까지',block('4-1. 선택과 적용은 다르다',para('Combo는 임시 선택값 draft만 바꾼다. 적용 버튼을 눌러야 실제 설정으로 복사하고 reset_simulation을 호출한다. 시작 프레임 기본값은 1이지만 실행 인자로 343을 넘겼다면 그 값이 유지된다. 16-1 선택 자체가 시작 프레임을 1로 바꾸지는 않는다.')+code('MainApplication.h',85,86)+code('MainApplication.cpp',1595,1616))+block('4-2. 초기화와 실행',para('reset_simulation은 기존 YarnMapper 목록을 비우고 새 객체를 만든다. 새 PBD 객체의 completedFrames는 0이다. drawEvent에서는 힘을 한 번 적용한 뒤 ym->step()으로 진행한다. YarnMapper의 첫 초기화 단계와 실제 물리 update는 구분된다.')+code('MainApplication.cpp',148,169)+code('MainApplication.cpp',433,448))+block('4-3. 힘은 속도에 먼저 더한다',para('선택 정점 수로 힘을 나누고, 역질량과 시간 간격을 곱해 각 정점의 속도에 더한다. 힘 3이라는 UI 숫자는 drawEvent에서 (9,1.5,0) 벡터로 전달된다. 무작정 모든 정점에 같은 위치 이동을 주는 코드가 아니다.')+code('mesh/PBDSimulation.cpp',612,633)))
add('schedule','5. 원본·16번·16-1이 갈라지는 지점',para('update가 호출될 때 completedFrames를 먼저 1 증가시킨다. 시작 프레임 전이면 mode=0으로 원래 ts->step을 호출한다. 16/17이면 첫 진입에서 faceContact를 만들고 발·천의 삼각형을 등록한다. 이 구현은 첫 번째 발 장애물을 복사해 쓰므로 움직이는 발·여러 장애물 전체 처리로 일반화하지 않는다.')+code('mesh/PBDSimulation.cpp',554,610)+para('내부 mode 17이 화면의 16-1이다. 원본 컨트롤러는 위치 예측 뒤 hook(0), 각 제약 반복 뒤 hook(1)~hook(25)를 호출한다. 16번은 26번 모두, 16-1은 5·10·15·20·25에서만 호출한다. 5프레임마다라는 뜻이 아니다. 반복 횟수를 5의 배수가 아닌 값으로 바꾸면 마지막 반복에서 검사를 안 할 수 있으므로 이번 비교의 반복 수 25를 유지해야 한다.')+code('mesh/FaceContactSchedule.h',1,6))
T='dependencies/PositionBasedDynamics/Simulation/TimeStepController.cpp'
add('physics','6. 원래 물리 계산: 위치·형태·속도',block('6-1. 위치 예측',para('가속도를 속도에 더하고, 갱신된 속도로 위치를 움직인다. 이 예상 위치는 아직 충돌이나 천의 모양을 만족하지 않을 수 있다.')+code('dependencies/PositionBasedDynamics/PositionBasedDynamics/TimeIntegration.cpp',7,19))+block('6-2. 형태 보정 25회',para('변형 제약과 굽힘 제약으로 천의 모양을 보정한다. 같은 그룹의 제약은 정점을 공유하지 않도록 묶었고 CPU OpenMP로 처리한다. 그룹끼리는 순서가 있다. 각 반복이 끝난 뒤 hook을 호출하므로 16-1 충돌 처리가 그 위치를 다시 바꿀 수 있다.')+code(T,234,279))+block('6-3. 주변에 영향이 전달되는 실제 코드',para('UVStrainTriangleConstraint는 세 정점의 위치를 참조로 가져와 보정량 corr1~3을 계산하고 각 위치에 더한다. 한 정점을 붙잡으면 다음 계산의 입력이 바뀌어 연결된 다른 점의 보정도 달라진다. 굽힘 제약은 인접 삼각형의 네 정점을 함께 사용한다.')+code('mesh/PBDConstraints.cpp',279,314))+block('6-4. 속도 재계산과 SDF',para('위치를 보정한 뒤 프레임 시작 위치와의 차이를 dt로 나눠 속도를 계산한다. 그 다음 SDF 충돌 검출과 속도 접촉 보정이 추가된다. 따라서 최종 위치가 정지해도 뒤의 접촉 처리 때문에 저장된 속도는 0이 아닐 수 있다. 이번에 확인한 고정을 “속도 변수가 항상 0”이라고 설명하면 틀린다.')+code('dependencies/PositionBasedDynamics/PositionBasedDynamics/TimeIntegration.cpp',42,51)+code(T,176,184)+para('SDF 검사는 저장된 거리장에서 값을 조회하고 접촉 허용거리를 뺀다. 이 추가 검사 경로 자체가 면 내부 전체를 샘플링하는 것은 아니다.')+code('dependencies/PositionBasedDynamics/Simulation/CubicSDFCollisionDetection.cpp',66,94))+para('전체 프레임 코드 원문: '+source_link(T,70)+' · 제약 그룹 생성 원문: '+source_link('dependencies/PositionBasedDynamics/Simulation/SimulationModel.cpp',698)+' · 접촉 속도 보정 원문: '+source_link('dependencies/PositionBasedDynamics/Simulation/Constraints.cpp',1846)))
H='mesh/SweptFaceContact.h'
chunks=[
(1,8,'준비','헤더를 한 번만 포함하고 PBD 자료형·배열·알고리즘을 불러온다. 주석은 정적인 발과 움직이는 천을 대상으로 한다고 명시한다.'),
(9,23,'기억할 데이터','V는 3D 벡터, Tri는 벡터 3개, Box는 축 정렬 경계상자다. Obstacle은 발 삼각형과 법선·상자, Face는 천 정점 번호와 후보 캐시다. Node는 공간 탐색 트리의 구간과 자식 번호다. old와 fraction은 정점별 상태다.'),
(24,37,'build: 발을 공간별로 묶는다','begin~end는 order 배열의 일부 구간이다. 삼각형 상자를 합친 다음 8개보다 많으면 가장 긴 축의 중심값으로 반씩 나눈다. nth_element는 전체 정렬 대신 가운데를 기준으로 분할한다. 재귀 호출이 두 자식 노드를 만든다. 이미 BVH가 있으므로 매번 모든 발 삼각형을 검사한다고 말하면 안 된다.'),
(38,42,'query: 근처 후보를 찾는다','노드 상자와 천의 검색 범위가 안 겹치면 바로 종료한다. 내부 노드는 자식으로 내려가고, 잎에서는 실제 발 삼각형 상자와 겹치는 것의 번호만 nearby에 넣는다. 아직 실제 면 충돌 판정은 아니다.'),
(43,45,'low / high: 방향으로 투영한다','세 점을 n과 내적한 결과 중 최솟값·최댓값을 구한다. 삼각형을 특정 방향에서 봤을 때 차지하는 구간의 양 끝이다.'),
(46,48,'needsContact의 질문','“진짜 교차했나?”보다 “이전·이후 천 삼각형을 같은 평면으로 안전하게 분리할 수 있나?”를 묻는다. 반환 true는 보정 후보이며, 정확한 충돌 시각을 구하는 CCD 함수는 아니다.'),
(49,61,'test 람다: 한 방향에서 분리 확인','best는 이전 천 삼각형과 발 사이에서 찾은 가장 큰 간격이다. 길이가 거의 0인 축은 버린다. 방향을 정규화하고 양쪽 방향을 확인한다. 이전과 이후 천 삼각형 모두 같은 평면 바깥에 skin의 99% 이상 떨어져 있으면 분리를 확인한다. 그렇지 않으면 이전 상태에서 간격이 가장 큰 평면을 기억한다. test의 true는 분리 성공이어서 needsContact의 false로 연결된다.'),
(62,68,'어떤 방향들을 검사하는가','발 면 법선 1개, 이전 천 면 법선 1개, 양쪽 변의 외적 9개를 검사한다. 퇴화 축은 건너뛴다. 어느 축에서도 분리를 못 확인하면 보정 대상으로 삼는다. 이전 상태의 최대 간격마저 음수면 발 면 법선 방향의 평면을 쓴다. 이 평면 선택이 모든 상황의 최단 복구 방향을 보장하지는 않는다.'),
(69,77,'pass의 앞부분: 이전·현재 위치와 후보','각 천 면의 세 점을 old에서 a로, 현재 입자 위치에서 b로 복사한다. 두 상태를 포함한 상자를 skin만큼 넓힌다. 기존 캐시 범위를 벗어났을 때만 다시 검색하고, 범위에 4mm 여유를 추가해 다음 호출에서 재사용한다.'),
(78,81,'후보별 검사와 정점 선택','상자가 겹치는 발 면만 needsContact로 넘긴다. 보정 대상이면 세 정점을 살핀다. 역질량 0인 고정점은 건너뛴다. 선택한 평면 바깥 skin 이상인 점도 건너뛴다.'),
(82,89,'두 가지 처리: 위치 투영 또는 이동 비율 계산','clip=false이면 부족한 간격만큼 법선 방향으로 위치를 밀어낸다. b와 실제 pd 위치를 즉시 바꾸므로 다음 후보와 다음 천 면은 달라진 상태를 읽을 수 있다. clip=true이면 위치를 바꾸지 않고 fraction의 최솟값을 기록한다. start>0 및 end<start일 때만 계산하며, start가 skin*0.9보다 작으면 분자가 음수가 되어 0으로 잘린다.'),
(90,94,'반복 종료와 진단 함수 시작','모든 후보·면을 처리하고 pass가 끝난다. 아래 pierces는 실제 이동 보정이 아니라 report에서 쓰는 진단용 함수다.'),
(95,103,'pierces: 선분이 면 내부를 관통하는지','선분과 삼각형의 교차를 double로 계산한다. 모서리·꼭짓점·선분 끝 근처는 조건에서 제외한다. 평행한 경우도 false다. 따라서 이것 하나가 모든 퇴화·공면·자기 교차를 검증하는 완전한 판정기는 아니다.'),
(104,120,'report: 화면 보정과 별도인 진단','현재 천 면과 주변 발 면의 변을 서로 교차 검사해 통계 값을 출력한다. report가 호출되지 않아도 실제 충돌 보정은 실행된다. report의 toe 수치나 최소 x 보조 지표를 SDF 또는 정확한 모든 관통 판정과 혼동하지 않는다.'),
(121,127,'삼각형 등록','발 삼각형은 외적으로 법선을 만들고 퇴화면은 버린다. 그 뒤 삼각형·단위 법선·상자를 저장한다. 천은 세 정점 번호만 등록한다. 천의 실제 위치는 pass마다 pd에서 읽는다.'),
(128,133,'initialize: 처음 5번 복구','발 BVH를 만들고 이전 위치 배열을 준비한다. 위치를 밀어내는 pass(false)를 5회 수행하며, 매회 old를 갱신한다. 이것은 위치 보정 25회와 별개의 초기 복구이며, 적용 시 순간적인 형태 변화가 생길 수 있다.'),
(134,142,'limitMotion: 실제 호출되는 진입점','먼저 위치를 밀어낸다. fraction을 모두 1로 초기화한 뒤 clip 검사로 제한 비율을 구한다. 마지막에 현재 위치를 old와의 선분 위로 되돌리고 그 위치를 다음 호출의 old로 저장한다. 16-1에서는 이 호출 사이에 형태 보정이 5번 진행된다. old는 프레임 시작에 매번 리셋되는 값이 아니다.')]
body=para('아래는 이 파일의 모든 줄을 순서대로 포함한다. 각 블록에서 ①무엇을 읽는지 ②무엇을 쓰는지 ③언제 빠져나오는지를 확인하면 된다.')
for a,b,title,desc in chunks:body+=block(title,para(desc)+code(H,a,b))
assert [n for a,b,_,_ in chunks for n in range(a,b+1)]==list(range(1,len((SRC/H).read_text().splitlines())+1))
add('contact','7. SweptFaceContact.h 전체 읽기',body)
add('gpu-existing','8. 이미 GPU에서 계산하는 부분',para('YarnMapper의 gpu_compute 조건이 참이면 실의 변형과 월드 좌표 매핑을 Compute Shader로 처리한다. 베이스 메시 PBD가 GPU로 옮겨졌다는 뜻은 아니다. 먼저 CPU에서 베이스 메시와 일부 면·정점 데이터를 계산한 뒤 버퍼를 보낸다.')+code('yarns/YarnMapper.cpp',145,209)+para('DeformShader는 C++ 래퍼이고 실제 병렬 계산은 DeformShader.comp의 GLSL이다. GPU로 전환하면 C++이 버퍼·실행 순서를 관리하고 GLSL이 각 데이터의 계산을 수행하는 구조를 사용할 수 있다. 아래 bind는 입력/출력 버퍼 연결, dispatchCompute는 작업 묶음 실행이다. 128 등 작업 그룹 크기는 하드웨어·커널 특성에 따라 측정해서 고른다.')+code('yarns/shaders/DeformShader.cpp',34,61))
add('snag','9. 걸림을 이 코드로 설명하기',para('쉬운 설명: 천을 움직여도 충돌 계산이 한 점을 계속 제자리로 돌려놓아 압정처럼 만든다. 주변은 움직이므로 연결된 면이 늘어난다. “충돌이니 반드시 완전히 고정돼야 한다”는 뜻은 아니다.')+table(['실험','확인한 결과'],[
['343부터 16-1','정점 9는 343~1000에서 동일 위치. 선택 평면 start=0.070736mm < skin*0.9=0.18mm라 비율이 0으로 제한됨.'],
['처음부터 16-1','정점 1622가 간헐적으로 멈춘 뒤 215~1000에서 동일 위치. 이웃 모서리는 초기의 약 2.88배.'],
['단일 정점 대조','500부터 정점9의 마지막 제한만 풀면 600에서 2401개 정점의 위치가 0.01mm 넘게 달라짐.'],
['주의','면담 영상의 면 번호 동일성 및 모든 뒤집힘의 최초 원인은 별도 확인 필요. 제한 제거 자체는 해결책이 아님.']])+para('fraction=0이면 뒤에서 수행한 위치 복구도 old로 돌아갈 수 있다. 이 상태를 새 old로 저장하고 다음 호출에서도 같은 제한이 반복되면 붙잡힌다. GPU로 똑같은 수식을 빠르게 돌려도 이 동작은 그대로다. 안정성 수정과 속도 개선은 별도 검증해야 한다.')+para('<a href="../../../experiments/2026-12-04/snag/report.html">걸림 원인 실험</a> · <a href="../../../experiments/2026-12-04/snag/from_start_report.html">처음부터 적용 실험</a>'))
bench=list(csv.DictReader((ROOT/'experiments/2026-12-04/gpu_probe/benchmark.csv').open()))
rows=[[r['pairs'],f"{float(r['cpu_ms']):.4f}",f"{float(r['gpu_kernel_ms']):.4f}",f"{float(r['gpu_upload_dispatch_readback_ms']):.4f}",r['flag_mismatches']] for r in bench]
add('gpu','10. GPU 전환 가능성: 실제 측정 결과',para('RTX 3070 8GB / 드라이버 610.88 / OpenGL 4.6. 처음부터 16-1을 실행한 35·100·500프레임의 실제 needsContact 입력을 기록했다. 총 133,511쌍 중 보정 후보 1,054쌍, 분리 판정 132,457쌍이다. 입력 기록을 추가한 1~500프레임 위치가 기존 실행과 정확히 일치했다.')+table(['입력 쌍 수','C++ CPU(ms)','GPU 계산만(ms)','GPU 전송·계산·회수(ms)','판정 불일치'],rows)+para('31회 측정 중앙값, GPU 예열 5회. CPU는 단일 스레드이며 입력 해석·결과 쓰기를 포함한다. GPU 계산만은 GPU 타이머, 왕복 시간은 CPU 벽시계로 업로드·실행·메모리 동기화·동기식 결과 읽기를 포함한다. 작은 묶음은 큰 자료의 앞부분이므로 충돌 비율을 맞춘 독립 표본은 아니다.')+para('<strong>판정: 큰 고정 입력 묶음은 GPU 전환 효과가 확인됐다. 작은 묶음은 전송 비용 때문에 느리다. 전체 시뮬레이터 FPS 개선은 아직 확인하지 않았다.</strong> 133,511쌍은 여러 프레임·호출의 입력을 모은 자료이므로 이 속도를 프레임 속도로 환산하면 안 된다. 판정은 모두 같았지만 부동소수점 평면 성분에는 작은 차이가 있었으며 모든 경계 조건의 동일성을 증명하지 않는다.')+block('왜 그대로 바꿀 수 없는가',para('실제 pass(false)는 검사하면서 정점 위치를 바로 바꾼다. 다른 후보와 인접 면이 변경된 위치를 읽는다. 이번 GPU 실험은 이미 저장된 입력을 독립적으로 계산했으므로 이 순차 의존성을 해결한 실험은 아니다. 단순히 모든 면을 동시에 수정하면 같은 정점에 쓰기 충돌이 생기고 결과도 달라질 수 있다.'))+table(['대상','가능성','필요한 작업'],[
['고정 입력 needsContact','GPU 실행 및 일치 확인 완료','충분히 큰 묶음을 만들고 반복 전송을 줄일 것.'],
['위치 투영 pass(false)','설계 변경 필요','정점 공유가 없는 그룹 또는 보정량 분리·집계. 계산 순서 변화 검증.'],
['fraction 최솟값','병렬 축약 가능성 있음','정점별 후보를 모아 최소값 계산. 부동소수점 atomic 지원을 가정하지 말고 집계 방식 검토.'],
['위치/속도 적분','정점별 독립이라 비교적 단순','단독 이동은 왕복 비용으로 손해일 수 있으므로 데이터 상주 설계.'],
['PBD 변형·굽힘','기존 제약 그룹 재사용 가능성','C++ 가상함수 객체 대신 유형별 연속 배열로 정리, 그룹 순서 유지.'],
['BVH 탐색','GPU로 구현 가능','재귀를 그대로 복사하기보다 배열·스택/반복 탐색으로 변경. 먼저 탐색 비용 측정.'],
['실 변형·매핑','이미 GPU 경로 있음','기존 경로를 재사용하고 기존 시간과 구별.']])+block('권장 구현 순서',para('① 걸림 수식과 정상적인 미끄러짐의 기준을 정한다. ② 현재 CPU에서 탐색·판정·투영·클립·기본 물리 시간을 분리 측정한다. ③ 고정 입력 GPU 판정기를 실제 후보 생성과 연결한다. ④ 정점 공유 문제를 해결한 보정 단계를 시험한다. ⑤ CPU↔GPU 왕복을 줄이도록 한 스텝의 데이터를 GPU에 유지한다. 각 단계에서 같은 초기 상태·힘·시작 시점으로 품질과 전체 시간을 비교한다. 이번 결과만으로 2배 FPS를 약속하지 않는다.'))+para('공식 참고: <a href="https://docs.nvidia.com/cuda/cuda-c-best-practices-guide/index.html">NVIDIA 전송 최소화 지침</a> · <a href="https://registry.khronos.org/OpenGL/specs/gl/GLSLangSpec.4.60.html">Khronos GLSL 메모리·동기화 규칙</a> · <a href="https://mfratarcangeli.github.io/publication/eg2015/">정점 공유를 피하는 PBD 분할 연구</a>')+para('실험 코드와 수치: <a href="../../../experiments/2026-12-04/gpu_probe/benchmark.csv">CSV</a> · <a href="../../../experiments/2026-12-04/gpu_probe/probe.cpp">C++ 측정기</a> · <a href="../../../experiments/2026-12-04/gpu_probe/sat.comp">GLSL 판정기</a>'))
questions=[('16-1을 선택하면 즉시 바뀌는가?','아니다. draft를 바꾸는 선택과 실제 적용+초기화를 구분한다.'),('5회마다 검사한다는 것은 5프레임마다인가?','아니다. 한 스텝 안의 위치 제약 반복 5·10·15·20·25 뒤다.'),('needsContact=true이면 반드시 실제 교차인가?','아니다. 사용한 축에서 안전한 분리 평면을 확인하지 못해 보정 대상으로 넘긴 것이다.'),('a와 b와 pd의 oldPosition은 같은가?','a는 충돌 객체의 old에서 복사한 삼각형, b는 현재 위치 삼각형이다. PBD oldPosition은 별도 프레임 기준이다.'),('왜 auto& x의 대입이 실제 천을 바꾸는가?','x가 현재 위치 저장소의 참조이기 때문이다.'),('왜 fraction=0이 미끄러짐도 막는가?','법선 성분만이 아니라 proposed-old 전체 벡터에 0을 곱하기 때문이다.'),('SDF 양수인데도 면 검사에서 보정할 수 있는가?','그렇다. 정점 거리장 조회와 면의 이동 구간/평면 검사는 서로 다른 질문이다.'),('GPU만 옮기면 걸림도 해결되는가?','아니다. 같은 수식을 유지하면 같은 문제가 남는다.'),('GPU 실험에서 왜 256쌍은 느렸는가?','계산이 작아 업로드·실행·결과 회수 비용이 이득보다 컸다.'),('133,511쌍의 약 2배 개선은 전체 속도 2배인가?','아니다. 고정 입력 판정 묶음만 측정했고 실제 보정 의존성과 다른 물리·렌더링은 포함하지 않았다.')]
add('quiz','11. 코드를 이해했는지 확인하는 질문',''.join('<details><summary>'+q+'</summary><p class="answer">'+a+'</p></details>' for q,a in questions))
roles={'MainApplication':'앱 실행·UI·프레임 진행','EigenDefinitions':'벡터/행렬 자료형','VectorBuffer':'CPU 배열과 GPU 버퍼','SweptFaceContact':'추가 면 충돌','FaceContactSchedule':'16/16-1 호출 간격','PBDSimulation':'베이스 메시 물리 연결','PBDConstraints':'사용자 정의 변형 제약','SequenceProjection':'기존 SDF 실험용 보정','YarnMapper':'베이스 메시에서 실 좌표 계산','YarnSoup':'여러 실 가닥 데이터','PeriodicYarnPattern':'주기적 실 패턴','Model':'사전 계산된 변형 모델','Grid':'UV 공간 타일링','Mesh':'메시·면/정점 파생 데이터','AbstractMeshProvider':'메시 제공 방식의 공통 인터페이스','Frame':'프레임 데이터','Trafo':'좌표 변환','BinSeqAnimation':'저장된 이진 메시 재생','ObjSeqAnimation':'OBJ 메시 시퀀스 재생','diagnostics':'진단 실행기','collision_probe':'충돌 단계 기록','obj2bin':'OBJ→이진 변환'}
def purpose(rel):
 name=Path(rel).stem
 if name in roles:return roles[name]
 if rel.startswith('arcball/'):return '카메라 회전·이동'
 if rel.startswith('io/'):return '파일 입출력·직렬화'
 if rel.startswith('utils/'):return '로그·시간·CPU 스레드 보조'
 if rel.startswith('render/'):return '화면 렌더링·셰이더 연결'
 if 'shaders/' in rel:return 'GPU 계산 셰이더의 C++ 연결'
 return '관련 데이터·지원 코드'
add('inventory','12. 프로젝트 C++ 전체 원문 탐색',para('다음 74개는 프로젝트 자체 C++ 파일이다. 원문을 생략하지 않고 줄 번호와 함께 저장했다. 역할 표는 읽는 순서를 잡기 위한 안내이며, 모든 파일을 줄별로 해설한 표는 아니다. 먼저 위 핵심 경로를 이해한 후 UI·렌더링·입출력으로 넓히면 된다.')+table(['파일','줄 수','역할'],[[source_link(m['path']),m['lines'],purpose(m['path'])] for m in manifest if not m['external']])+block('이번 흐름에 연결되는 외부 라이브러리 원문',table(['파일','줄 수'],[[source_link(m['path']),m['lines']] for m in manifest if m['external']])))
nav='<nav>'+''.join(f'<div><a href="#{i}">{t}</a></div>' for i,t,_ in sections)+'</nav>'
page=f'<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>16-1 C++ 코드 읽기와 GPU 실험</title><style>{CSS}</style><main><h1>16-1 C++ 코드 읽기와 GPU 실험</h1><p>2026-12-04 · 실제 소스 기반 · 쉬운 설명 → 실제 코드 → 확인 질문</p><p class="note">처음 읽을 때는 1~3절부터. 충돌 코드만 보고 싶으면 7절, GPU 측정은 10절로 이동하세요.</p>{nav}'+''.join(f'<section id="{i}"><h2>{t}</h2>{b}</section>' for i,t,b in sections)+'</main></html>'
# The guide is three directories below repository root, so experiment links need ../../../.
(OUT/'index.html').write_text(page,encoding='utf8')
print(json.dumps({'guide':str(OUT/'index.html'),'own_files':len(OWN),'external_files':len(DEP),'contact_lines_covered':sum(b-a+1 for a,b,_,_ in chunks),'source_files':len(manifest)},ensure_ascii=False))
