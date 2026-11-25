# Windows 빌드 준비

Visual Studio 2022 C++ 도구, Windows SDK, CMake 3.15 이상, Git, Python 3이 필요합니다.
Python은 프로젝트의 `.venv`를 사용합니다. 빌드 보조 스크립트에는 pip 패키지가 필요하지 않습니다.
C++ 라이브러리는 Python 가상환경과 별도로 `vcpkg/installed/x64-windows`에 설치됩니다.

저장소 루트에서 PowerShell로 실행합니다.

```powershell
.\setup_windows.ps1
# 의존성 준비 후 Release 빌드까지 수행하려면:
.\setup_windows.ps1 -Build
```

가상환경 활성화는 선택 사항입니다. 아래처럼 Python을 직접 지정하면 실행 정책 변경 없이 사용 가능합니다.

```powershell
.\.venv\Scripts\python.exe exec.py mesh2yarns -r 0
# 빌드된 프로그램으로 양말 예제 실행:
.\.venv\Scripts\python.exe exec.py -b 0 mesh2yarns 3
```

## 호환성 설정

- 원본 vcpkg 서브모듈의 라이브러리 버전은 유지합니다.
- VS2022를 인식하는 vcpkg-tool 2022-02-24를 `build-tools`에 별도로 설치합니다.
- `windows/ports/corrade`는 원본 Corrade 2020.06 포트에 `MSVC2019_COMPATIBILITY=ON`과 리소스 컴파일러의 Windows 유니코드 인수 처리를 추가한 오버레이입니다.
- `windows/ports/openal-soft`는 구버전 포트가 VS2022 환경에서 Ninja 생성기를 사용하도록 지정합니다.
- pkgconf 3.0.7의 공식 MSI를 `build-tools`에 추출하고 오버레이 triplet을 통해 연결합니다. 시스템 설치는 하지 않습니다.
- CMake의 GCC 전용 옵션을 분리하고 Windows용 빌드·실행 경로를 사용합니다.
- 실행 시 GPU 드라이버의 OpenGL 4.3 지원이 필요합니다. 스웨터 예제의 추가 데이터는 원본 README를 참고하세요.

의존성 설치 실패 시 `vcpkg/buildtrees/<패키지>/`의 로그를 확인합니다.

## 2026-09-23 확인 상태

- `.venv` 생성 및 Python 3.13 실행 확인 완료.
- 네 개의 Git 서브모듈을 원본에서 지정한 커밋으로 초기화 완료.
- 별도 vcpkg-tool의 VS2022 인식 및 Corrade Debug/Release 설치 완료.
- 사라진 MSYS2 pkg-config 다운로드 문제는 프로젝트 내부 pkgconf 연결로 해결.
- Eigen3, TBB, Magnum, ImGui 연동, PNG/JPEG 플러그인과 관련 C++ 의존성 설치 완료.
- 본체의 GCC 전용 배열·alloca 사용, 파일 경로의 암시적 문자열 변환, 불필요한 Boost 헤더, zlib 연결 및 Windows 동적 플러그인 로딩을 수정.
- MSVC Release 빌드 성공: `build/build-Release/Release/mesh2yarns.exe`.
- `.venv` Python으로 장면 3 실행 및 창 표시 확인. RTX 3070 / OpenGL 4.6, 실 정점 139,167개가 로드되고 관찰 시 UI는 60 FPS를 표시함.
- 시작 로그에 사용되지 않는 것으로 보이는 cloth 셰이더 uniform 3개(`tex_cloth`, `uv_scale`, `uv_offset`) 조회 경고가 있음. 실행은 계속되며 모든 예제의 시각적 정확성까지 검증한 것은 아님.

## 장면 3에서 실이 사라지는 현상

기본 force=0 상태로 시뮬레이션을 계속하면 양말 천이 중력으로 아래로 떨어진다.
Shell Map은 이동한 천의 위치로 실을 배치하므로 실도 화면 밖으로 내려간다.
Shell Map을 끄면 원점 근처의 패턴 좌표가 표시되어 실이 다시 보인다.
Shell Map 자체가 발에 실을 고정하는 기능은 아니다.

2026-09-23 숨겨진 OpenGL 컨텍스트 진단 결과:
- 초기 실의 y 범위: 약 -0.238 ~ 0.011.
- 1,000 프레임 후 실의 y 범위: 약 -10.976 ~ -10.723.
- 같은 시점 천의 y 범위: 약 -10.977 ~ -10.727.
- 점검한 0/1/10/100/1000 프레임에서 CPU/GPU의 Shell Map 좌표 범위가 일치하고,
  렌더링 대상 실 정점 139,167개의 위치와 법선에 비유한 값(NaN/Inf)은 없었다.
- 기본 중력은 y=-25이며, 천의 고정 정점 설정은 주석 처리되어 있다.

정적인 형상을 확인하려면 Shell Map을 켜고, 실행 중 P로 일시정지한 뒤 R로 초기화한다.
애니메이션 중 양말을 당기는 힘은 force 슬라이더로 조절한다.
이 진단은 화면을 조작하지 않았으며 기존 실행 앱과 시뮬레이션 설정을 변경하지 않았다.

재현 명령(저장소 루트, 기존 Windows 빌드 설정 필요):
```powershell
cmake -S src -B build/build-Release -DMADYPG_DIAGNOSTICS=ON
cmake --build build/build-Release --config Release --parallel 8 --target yarn_diagnostics
.venv\Scripts\python.exe exec.py -b 0 yarn_diagnostics
```
