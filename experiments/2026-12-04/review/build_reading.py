from pathlib import Path
import html,re,json,hashlib,shutil
ROOT=Path(__file__).resolve().parents[3]; SRC=ROOT/'MADYPG/src'
OUT=ROOT/'docs/2026-12-04/code-guide-v2';(OUT/'source').mkdir(parents=True,exist_ok=True)
USER=Path(__file__).resolve().parents[3]/'research-output/12월 4일';USER.mkdir(parents=True, exist_ok=True)
CSS='body{font:17px/1.9 "Malgun Gothic",sans-serif;color:#111;background:white;max-width:1050px;margin:40px auto;padding:25px}h1{font-size:30px}h2{margin-top:60px;border-bottom:1px solid #aaa}h3{margin-top:32px}pre{background:#f3f3f3;padding:18px;overflow:auto;font:14px/1.7 Consolas,monospace}table{border-collapse:collapse;width:100%}td,th{border:1px solid #bbb;padding:9px;text-align:left}a{color:#17497b}details{border:1px solid #ddd;padding:12px;margin:12px 0}summary{cursor:pointer}nav{border:1px solid #aaa;padding:20px}code{font-family:Consolas,monospace}.line:target{background:#ffe9a8}small{color:#555}'
esc=html.escape
roles={
'FaceContactGpu':'실제 GPU 계산을 실행하는 Windows OpenGL 백엔드다. 숨겨진 별도 컨텍스트를 만들고 입력 버퍼 전달 → 셰이더 실행 → 결과 읽기를 수행한다. GUI와 검증 실행 파일이 같은 코드를 사용한다.',
'FaceContactGpuShader':'천 면 하나당 GPU 작업 하나를 실행한다. 공유 정점을 직접 쓰지 않고 면의 세 모서리 출력만 기록한다. 역질량 0인 점은 보정하지 않는다. 내적 합산 순서와 나눗셈 정밀도를 맞춰 경계 판정 차이를 줄인다.',
'MainApplication':'창·설정·입력·실행 순서를 연결한다. drawEvent에서 힘을 주고 YarnMapper를 갱신한 뒤 화면을 그린다. drawDebugWorkbench는 선택값을 임시로 보관하고 적용 시 시뮬레이션을 다시 만든다.',
'AbstractMeshProvider':'메시를 공급하는 공통 인터페이스다. update()는 순수 가상 함수이며 실제 계산 또는 저장 프레임 재생이 이를 구현한다.',
'PBDSimulation':'천 입자·제약·발 충돌체를 만든다. applyForce는 속도를 더하고 update는 선택한 계산 순서를 실행해 결과를 Mesh에 복사한다.',
'PBDConstraints':'UV 기준 변형률과 탄성·굽힘 제약의 초기값과 위치 보정식을 구현한다. 이번 설정은 UVStrainTriangleConstraint를 사용한다.',
'SweptFaceContact':'천 면과 발 면의 접촉 후보를 찾고 위치를 보정한다. BVH → 분리 평면 검사 → 밀어내기 → 이동 제한 순서다. 아래 상세 해설을 참조한다.',
'FaceContactSchedule':'화면 이름과 내부 번호, 반복 주기와 마지막 호출 여부를 한 표에서 관리한다. 25회는 프레임 수가 아니라 한 프레임 내부의 제약 반복 수다.',
'SequenceProjection':'SDF 값을 이용해 점을 표면 쪽으로 투영하는 보조 함수다. 면 전체의 교차를 직접 검사하지 않는다.',
'Mesh':'정점·삼각형·UV와 CPU/GPU 버퍼를 보유한다. compute_invDm은 기준 UV 행렬의 역행렬, compute_face_data는 면의 변형, compute_vertex_normals/strains는 정점에 모은 정보를 계산한다.',
'Trafo':'이동·회전·크기 변환을 보관하고 점·방향을 좌표계 사이에서 바꾼다. 충돌체 로컬 좌표와 화면 월드 좌표를 혼동하지 않는다.',
'Frame':'저장된 한 프레임의 천 위치·면·UV와 장애물 데이터 묶음이다. 물리 계산 자체를 하지 않는다.',
'BinSeqAnimation':'이진 파일에서 저장 프레임을 읽어 순서대로 메시를 공급한다. PBD 재계산과 다르다.',
'ObjSeqAnimation':'OBJ 파일 시퀀스로 메시를 재생한다. 바뀐 정점·면 정보가 이후 실 매핑으로 전달된다.',
'YarnMapper':'베이스 메시 갱신과 실 갱신을 연결하는 중심 클래스다. 초기화 시 패턴을 타일링하고, 매 스텝 변형률에서 실 변위를 구한 뒤 shell_map으로 월드 좌표에 옮긴다.',
'YarnSoup':'반복 패턴을 UV 격자에 복사해 의상 전체의 실을 만든다. assign_triangles는 각 실 정점이 속한 천 면과 무게중심 좌표를 찾는다. cut_outside는 의상 밖 실을 제외한다.',
'PeriodicYarnPattern':'한 주기 실 패턴의 점·연결·주기 이동량·기준 길이를 읽는다. 주기 경계를 넘는 변은 이웃 타일로 연결된다.',
'Grid':'UV 평면을 패턴 크기의 칸으로 나누고 칸과 겹치는 천 삼각형을 보관한다. 실이 어느 면 위에 있는지 찾는 검색을 줄인다.',
'Model':'사전 계산된 실 변위와 샘플 축을 읽는다. displacement(strain,pix)는 변형률과 패턴 정점 번호로 실의 국소 변위를 조회·보간한다.',
'Model4D':'굽힘과 늘어남이 함께 들어간 4차원 사전 계산 데이터를 읽고 보간한다. 비교·분석용 경로의 사용 여부를 호출부에서 확인한다.',
'DeformShader':'실 정점의 국소 변형을 계산하는 Compute Shader의 C++ 래퍼다. 버퍼 연결·uniform·dispatch를 담당하고 실제 병렬 수식은 .comp에 있다.',
'ShellMapShader':'변형된 실을 베이스 메시의 월드 좌표로 옮기는 Compute Shader 래퍼다. 실 좌표·무게중심 좌표·메시 변형 행렬을 입력으로 받는다.',
'ShaderSettings':'실 계산 셰이더의 작업 그룹 크기를 정한다. 주석에 적힌 옛 FPS를 현재 장비 성능으로 사용하면 안 된다.',
'VectorBuffer':'CPU의 std::vector와 GPU의 GL::Buffer를 한 객체에 묶는다. cpu()로 수정한 뒤 bufferData()를 호출해야 GPU 쪽에 전달된다. getGPUData()는 읽어오기 때문에 대기가 생길 수 있다.',
'EigenDefinitions':'프로젝트의 행렬·벡터 별칭과 OpenGL 호환 저장 형식을 정의한다. Vector3s, MatrixGLf의 행/열 배치와 scalar=float를 확인한다.',
'ArcBall':'마우스 드래그·줌을 카메라 회전과 이동으로 바꾼다. 천 입자의 물리 위치를 수정하는 코드와 다르다.',
'ArcBallCamera':'ArcBall의 변환을 Magnum SceneGraph 카메라에 연결한다.',
'load_scene':'선택한 장면의 파일 경로와 물리·실·카메라 기본 설정을 조합한다.',
'objio':'OBJ의 v/vt/f를 읽어 정점·UV·면으로 변환한다. OBJ의 1 기반 번호와 프로그램의 0 기반 번호 변환을 확인한다.',
'framesio':'Frame 배열을 이진 형식으로 읽고 쓴다. 파일 재생용 데이터 입출력이다.',
'bitsery_eigen':'Eigen 행렬의 행수·열수·원소를 bitsery로 직렬화하는 어댑터다.',
'export_fbx':'정점·면·UV를 FBX 데이터로 만들어 외부 프로그램으로 내보낸다.',
'trafoio':'XML에 저장된 물체의 변환 설정을 읽는다.',
'obj2bin':'여러 OBJ 프레임을 빠르게 읽을 수 있는 이진 시퀀스로 변환하는 별도 실행 파일이다.',
'collision_probe':'저장된 상태를 읽어 충돌 수치와 결과 배열을 검사하는 별도 실험 실행 파일이다.',
'diagnostics':'OpenGL 실행 환경과 기능을 확인하는 별도 진단 프로그램이다.',
'MeshDrawable':'천 메시의 정점·면 버퍼와 MeshShader를 묶어 그린다.',
'ObsMeshDrawable':'발 등 장애물 메시와 변환을 그린다.',
'YarnDrawable':'실 좌표·연결 버퍼를 YarnShader와 연결해 그린다.',
'MeshShader':'천 메시 표면의 좌표·색·조명을 계산하는 그래픽 셰이더 래퍼다.',
'ObsMeshShader':'장애물 표면의 그래픽 셰이더 래퍼다.',
'YarnShader':'실을 화면의 가닥으로 표현하는 그래픽 셰이더 래퍼다. 충돌 위치를 수정하는 물리 계산이 아니다.',
'GroundShader':'바닥 평면을 그리는 셰이더다.',
'SsaoShader':'화면의 깊이·법선으로 주변 가림을 근사해 음영을 만든다. 충돌 판정과 무관하다.',
'SsaoApplyShader':'SSAO 결과를 최종 화면과 합성한다.',
'render_definitions':'렌더링에서 공유하는 자료형·상수다.',
'threadutils':'CPU 작업을 TBB 병렬 반복 등으로 실행하는 유틸리티다. GPU 실행이라는 뜻이 아니다.',
'debug_timer':'구간별 시간과 이동 평균을 측정한다.',
'debug_logging':'진단 메시지·경고·오류 출력을 묶는다.',
'debug_macros':'디버그용 매크로다. 전처리기에 의해 빌드 설정별로 동작이 달라질 수 있다.',
'debug_singleton':'디버그 상태를 공유하는 보조 저장소다.',
'debug_includes':'진단 관련 헤더를 한 번에 포함한다.'}
files=sorted(p for p in SRC.rglob('*') if p.suffix in ('.h','.cpp','.comp','.vert','.frag','.geom') and 'dependencies' not in p.parts)
manifest=[];catalog=''
for p in files:
 rel=p.relative_to(SRC).as_posix();t=p.read_text(encoding='utf-8-sig',errors='replace');lines=t.splitlines();name=rel.replace('/','__')+'.html'
 role=roles.get(p.stem,'셰이더 소스. 같은 이름의 C++ 래퍼에서 입력 버퍼와 호출 시점을 확인한다.')
 page=f'<html lang="ko"><meta charset="utf-8"><style>{CSS}</style><a href="../index.html#files">파일 목록</a><h1>{esc(rel)}</h1><p>{role}</p><pre>'+''.join(f'<span class="line" id="L{i}"><a href="#L{i}">{i:4}</a> {esc(s)}</span>\n' for i,s in enumerate(lines,1))+'</pre></html>'
 (OUT/'source'/name).write_text(page,encoding='utf8')
 funcs=[(i,s.strip()) for i,s in enumerate(lines,1) if re.search(r'^\s*(?:class |struct |(?:inline |static |virtual )*(?:void|bool|int|Real|Vector\w+|[\w]+::[\w~]+)\b).*',s) and ('(' in s or re.match(r'\s*(class|struct) ',s))]
 catalog+=f'<details><summary>{esc(rel)} — {len(lines)}줄</summary><p>{role}</p><p><a href="source/{name}">현재 원문 전체 보기</a></p>'+'<br>'.join(f'<a href="source/{name}#L{i}">{i}: {esc(s[:170])}</a>' for i,s in funcs[:50])+'</details>'
 manifest.append({'path':rel,'lines':len(lines),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
# Preserve Claude wording where supported; explicitly correct claims that exceed evidence.
t=(ROOT/'research-output/2_코드_설명.md').read_text(encoding='utf8')
t=t.replace('12월 4일 작업에서는 GUI를 빌드하지 못했다. 물리 전용 실행 파일로만 확인했다.','Claude 최초 작업에서는 GUI를 빌드하지 못했다. 후속 작업에서 Windows GUI 빌드와 실제 GPU 숨김 실행을 확인했다. 4번 검증 보고서를 함께 읽는다.')
t=t.replace('줄 번호는 11월 26일 커밋(`eef547b`) 기준이다. 12월 4일에 추가한 부분은 10장에 따로 적었다.','아래 기존 설명의 줄 번호는 제거했다. 현재 줄 번호는 마지막의 원문 탐색기에서 확인한다. 12월 4일 추가 구조는 10장에 설명한다.')
t=t.replace('142줄','현재 확장된 파일').replace('6줄짜리 파일','설정 표');t=re.sub(r'\s*\(?\d+줄\)?','',t)
t=t.replace('그리고 다음 프레임의 맨 앞에서 다시 힘이 더해져 바깥 방향 속도가 지워진다.','다음 프레임에도 힘이 속도에 더해진다. 힘이 기존 속도를 대입해서 지우는 코드는 아니다.')
t=t.replace('마지막으로 안전하다고 확인한 위치','직전 면 보정 호출이 끝난 위치: 완전한 안전 판정은 아님')
t=t.replace('이면 이동 전부터 이미 겹쳐 있었다는 뜻이므로','이면 시험한 축에서 이전 상태의 양의 분리를 찾지 못했다는 뜻이므로')
t=t.replace('시켜서 안전을 보장한다.','시키려는 처리다. 여러 제약의 충돌과 초기 겹침까지 모두 해결한다는 보장은 없다.')
t=t.replace('## 5. 왜 1~15번은 실패했나','## 5. 정점 검사에서 놓칠 수 있는 경우')
t=t.replace('그래서 투영의 순서와 횟수를 아무리 바꿔도(7~12번) 진동하다가 결국 뚫렸다.','이 관찰은 정점 검사만으로 면 교차를 놓칠 수 있음을 보여 준다. 모든 순서와 모든 SDF 알고리즘이 반드시 실패한다는 결론은 아니다.')
t=t.replace('검사 방식이다. 같은 자리(hook)에 SDF 투영을 넣은 7~12번은 뚫렸다. 16번과의 차이는 "정점 대 SDF"가 "삼각형 대 삼각형"으로 바뀐 것뿐이다. 근거 수치는 3번 문서.','같은 시점의 SDF 투영 대조군과 면 보정군을 따로 비교해야 한다. 면 보정은 검사뿐 아니라 skin·초기 복구·이동 제한도 다르므로, 모든 개선을 판정식 하나의 효과로 분리해 확정할 수는 없다. 다만 정점 양수와 면 교차가 공존하는 사례는 정점 검사의 빈틈을 직접 보여 준다.')
t=t.replace('한 번의 검사에서 분리 평면 판정까지 가는 쌍은 1.2만~1.4만 개로 전체 쌍의 약 0.06%다 (4번 문서).','실제로 검사하는 수는 프레임·캐시·보정 상태에 따라 달라진다. 전체 면 쌍을 매번 전부 검사하는 구조는 아니다.')
t=t.replace('원본 26.9 ms → 16번 66.3 ms (11/26 측정)','CPU/GPU, 초기화 포함 여부, 출력 여부가 같은 측정끼리 비교해야 함')
# Small renderer for supplied Markdown. Output is HTML, not a new Markdown deliverable.
def inline(s):
 s=esc(s);s=re.sub(r'`([^`]+)`',r'<code>\1</code>',s);s=re.sub(r'\*\*([^*]+)\*\*',r'<b>\1</b>',s);return s
parts=[];incode=False;intable=False
for line in t.splitlines():
 if line.startswith('```'):
  if intable:parts.append('</table>');intable=False
  parts.append('</pre>' if incode else '<pre>');incode=not incode;continue
 if incode:parts.append(esc(line)+'\n');continue
 if line.startswith('|'):
  if re.match(r'^\|[\s:|\-]+$',line):continue
  if not intable:parts.append('<table>');intable=True
  parts.append('<tr>'+''.join('<td>'+inline(x.strip())+'</td>' for x in line.strip('|').split('|'))+'</tr>');continue
 if intable:parts.append('</table>');intable=False
 m=re.match(r'^(#{1,4}) (.*)',line)
 if m:parts.append(f'<h{min(4,len(m[1])+1)}>{inline(m[2])}</h{min(4,len(m[1])+1)}>')
 elif line.strip() and line!='---':parts.append('<p>'+inline(line)+'</p>')
base=''.join(parts)
intro='''<h1>C++ 코드 읽기: 시작부터 화면 출력까지</h1><p>2026년 12월 4일 · 현재 작업 파일 기준. Claude의 해설과 구현을 이어서 정리하고, 보장할 수 없는 표현을 수정했다.</p>
<nav><a href="#start">1. 읽는 순서와 문법</a> / <a href="#data">2. 데이터가 지나가는 길</a> / <a href="#detail">3. 물리·충돌 상세</a> / <a href="#parallel">4. 병렬 계산 주의점</a> / <a href="#files">5. 모든 자체 소스 파일</a> / <a href="#quiz">6. 이해 확인</a></nav>
<h2 id="start">1. 먼저 이 순서로 읽는다</h2>
<p>먼저 “무엇이 움직이는가”를 이해한다. 천의 삼각형 메시가 물리 계산으로 움직이고, 실은 그 위에 배치된다. 화면의 실이 늘어나도 원인은 천 정점의 위치에 있을 수 있다. 첫날은 MainApplication → YarnMapper → PBDSimulation의 호출만 따라간다. 다음은 TimeStepController와 제약식, 마지막은 SweptFaceContact와 실 변형·렌더링을 읽는다.</p>
<p>.h는 자료형과 함수의 약속을, .cpp는 구현을 주로 담는다. 짧은 함수와 template 구현은 .h에도 있다. #include는 다른 파일을 읽어 들이는 전처리 지시다. class는 데이터와 동작을 묶고, public은 외부 호출, private은 내부 구현을 뜻한다. 생성자는 객체를 만들 때, 소멸자는 끝날 때 실행된다.</p>
<table><tr><th>표현</th><th>읽는 방법</th></tr><tr><td>Vector3r x</td><td>좌표 세 개를 가진 벡터. 위치·속도·방향에 같은 타입을 쓰므로 변수의 의미와 단위를 확인한다.</td></tr><tr><td>auto&amp; x = pd.getPosition(i)</td><td>복사본이 아니라 실제 저장된 위치에 붙인 별명이다. x를 바꾸면 입자 위치도 바뀐다.</td></tr><tr><td>const V&amp;</td><td>복사 없이 참조하되 이 참조로는 수정하지 않겠다는 뜻이다.</td></tr><tr><td>ptr-&gt;update(), obj.update()</td><td>포인터가 가리키는 객체 / 직접 보유한 객체의 함수를 부른다.</td></tr><tr><td>std::vector&lt;V&gt;</td><td>개수가 바뀔 수 있는 벡터 배열. size는 원소 수이고 reserve는 용량 확보다.</td></tr><tr><td>std::array&lt;V,3&gt;</td><td>세 개로 고정된 배열. 여기서는 삼각형의 세 점이다.</td></tr><tr><td>[&amp;](unsigned iteration){ ... }</td><td>주변 변수를 참조하는 작은 함수(람다)를 넘긴다. 물리 루프가 지정한 지점에서 이 함수를 호출한다.</td></tr><tr><td>virtual / override</td><td>공통 인터페이스를 실제 자식 클래스가 구현한다. update라는 같은 이름으로 PBD 또는 파일 재생을 선택한다.</td></tr><tr><td>unique_ptr / shared_ptr</td><td>객체의 수명을 관리하는 포인터. unique는 단독 소유, shared는 공동 소유다.</td></tr><tr><td>template / using</td><td>여러 타입에 쓰는 틀 / 타입의 별칭. VectorBuffer는 저장 원소 타입을 template로 받는다.</td></tr><tr><td>continue / return</td><td>이번 반복만 건너뜀 / 현재 함수를 끝냄. 충돌의 early return을 반대로 읽지 않는다.</td></tr><tr><td>dot / cross / normalized</td><td>방향 성분 계산 / 두 방향에 수직인 벡터 / 길이 1로 변환. 법선의 방향과 단위를 확인한다.</td></tr><tr><td>#pragma omp parallel for</td><td>CPU 여러 스레드에서 반복한다. GPU로 옮기는 명령이 아니다.</td></tr></table>
<h2 id="data">2. 데이터가 지나가는 길</h2>
<pre>장면 설정 / GUI 임시 선택
   ↓ 설정 적용·재시작
YarnMapper 생성 → MeshProvider 선택(PBD 또는 파일 재생)
   ↓ 매 스텝
힘 추가 → PBDSimulation.update → 천 정점 위치
   ↓
Mesh: 면·정점 변형과 법선 계산
   ↓
Model: 변형률에 맞는 실의 국소 변위 조회
   ↓
YarnSoup: 실 정점과 천 삼각형의 대응
   ↓
DeformShader → ShellMapShader → YarnDrawable → 화면</pre>
<p>UV는 천의 펼친 기준 좌표, 월드 좌표는 실제 공간의 좌표다. 무게중심 좌표 (a,b,c)는 한 실 정점이 천 삼각형의 어디에 놓였는지 나타낸다. a+b+c=1이고 월드 위치의 기본형은 a·p0+b·p1+c·p2이다. 높이와 굽힘 보정이 더해져 실이 표면 두께 위에 놓인다.</p>
<p>GPU는 CPU 배열을 자동으로 읽지 않는다. VectorBuffer에서 업로드해야 한다. Compute Shader는 좌표를 계산하고, 그래픽 셰이더는 픽셀을 만든다. 둘 다 GPU를 쓰지만 역할이 다르다.</p>
<p>GUI에서 16-1을 고른 것과 적용한 것은 다르다. 선택은 draft를 바꾸고, “적용·재시작”이 실제 설정을 복사한다. 시작 프레임 기본값은 1이다. 다만 시작 프레임을 343으로 바꿨거나 --sequence-start=343으로 실행했다면 그 전에는 원본을 쓴다. 16-1이라는 이름 자체에 343이 들어 있는 것은 아니다.</p>
<h2 id="detail">3. 물리와 충돌을 실제 코드로 읽는다</h2>'''
extra='''<h2 id="parallel">4. 현재 병렬 구현을 읽을 때</h2><p>순차 구현은 한 면이 위치를 수정하면 다음 면이 수정된 값을 읽는다. Claude의 kernelFaces는 같은 입력을 읽고 각 면의 세 모서리 칸에만 쓴다. kernelVertices는 한 정점이 공유한 면들의 결과 중 가장 큰 밀기 하나와 가장 작은 이동 비율을 고른다. 단순히 실행 장치만 바뀐 것이 아니라 수치 갱신 방법도 바뀐 것이다. 따라서 16과 16-2의 위치가 같을 필요는 없으며, 성능과 안정성을 각각 검증해야 한다.</p><p>16-2는 이제 FaceContactGpu를 통해 실제 GPU에서 면 계산을 실행한다. 16-1-7과 16-1-8은 CPU 병렬 경로다. Claude의 원래 lab 실행 파일은 CPU 대조군으로 남겼고 gpu_face_replay의 gpu=1이 GUI와 같은 GPU 백엔드를 호출한다. 이 구조에서 GPU로 옮긴 부분은 서로 독립인 면 계산이다. 후보 목록을 만드는 BVH와 정점별 모으기, CPU↔GPU 전송·대기 시간까지 측정해야 전체 이득을 알 수 있다. 실제 GPU 연결 및 검증 결과는 같은 날짜의 4번 보고서를 참조한다.</p><p>old는 두 종류다. PBD의 이전 위치는 속도를 다시 계산할 때 쓰는 프레임 기준이고, SweptFaceContact의 old는 직전 면 보정 호출 기준이다. 16-1에서는 한 프레임 안에서 면 보정 old가 다섯 번 갱신된다.</p>
<h2 id="files">5. 모든 자체 소스 파일과 원문</h2><p>아래는 dependencies 폴더를 제외한 자체 C++ 및 셰이더 파일 전부다. 파일의 역할과 실제 소스의 위치를 함께 제공한다. 외부 라이브러리 수만 줄을 모두 줄별 해설한 자료는 아니다. 외부 PBD에서는 Simulation/TimeStepController.cpp → Simulation/Constraints.cpp → PositionBasedDynamics/PositionBasedDynamics.cpp 순서로 내려가며 실제 사용 제약을 읽는다.</p>'''
quiz='''<h2 id="quiz">6. 이해했는지 확인하는 질문</h2><details><summary>힘을 주면 바로 위치가 바뀌는가?</summary>applyForce는 선택 정점의 속도에 더한다. 다음 적분 단계에서 위치에 반영된다.</details><details><summary>16-1은 언제 시작하고 언제 검사하는가?</summary>시작 프레임 설정부터 활성화된다. 활성화된 한 프레임의 반복 5,10,15,20,25 뒤에 검사한다. 초기 복구 5회는 별도다.</details><details><summary>SDF가 양수인데 왜 뚫릴 수 있는가?</summary>조회한 점은 바깥이어도 그 점들을 잇는 면 중간이 물체를 통과할 수 있다. 보간 오차도 별도 문제다.</details><details><summary>한 점이 걸리면 왜 주변도 달라지는가?</summary>그 점을 공유하는 삼각형과 굽힘 제약이 이웃 정점을 이동시킨다. 반복과 다음 프레임을 통해 영향이 퍼진다.</details><details><summary>parallel for를 붙이면 GPU인가?</summary>OpenMP는 CPU 스레드다. GPU에는 계산 셰이더와 버퍼 전달·동기화가 필요하다.</details><details><summary>16-1-3의 마지막 25는 25프레임 이후인가?</summary>아니다. 한 프레임 안에서 3회 주기 검사에 더해 마지막 25번째 제약 반복 직후에도 검사한다.</details>'''
page=f'<!doctype html><html lang="ko"><meta charset="utf-8"><title>C++ 전체 코드 안내</title><style>{CSS}</style>'+intro+base+extra+catalog+quiz+'</html>'
(OUT/'index.html').write_text(page,encoding='utf8');(OUT/'source_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
# A self-contained reading copy, with the same source folder next to it.
( USER/'2_코드_전체_해설.html').write_text(page,encoding='utf8');shutil.copytree(OUT/'source',USER/'source',dirs_exist_ok=True)
for copied in (USER/'source').glob('*.html'):
 copied.write_text(copied.read_text(encoding='utf8').replace('../index.html#files','../2_코드_전체_해설.html#files'),encoding='utf8')
(USER/'2_코드_전체_해설.txt').write_text(re.sub('<[^>]+>','',html.unescape(re.sub(r'</(?:p|h[1-4]|tr|summary|details)>','\n',intro+base+extra+quiz))),encoding='utf8')
print(json.dumps({'files':len(files),'cpp_files':sum(p.suffix in ('.h','.cpp') for p in files),'missing_cpp_roles':[p.stem for p in files if p.suffix in ('.h','.cpp') and p.stem not in roles]},ensure_ascii=False))
