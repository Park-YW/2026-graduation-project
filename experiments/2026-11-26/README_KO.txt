11월 26일 재현 실험

저장소 루트에서 실행:
  python experiments/2026-11-26/generate_replay.py
  cmake -S experiments/2026-11-26 -B experiments/2026-11-26/build -G "Visual Studio 17 2022" -A x64
  cmake --build experiments/2026-11-26/build --config Release --parallel 4
  python experiments/2026-11-26/run_study.py --frames 20 --repeats 3

필요 환경: VS2022 C++, CMake, Python. MADYPG/vcpkg/installed/x64-windows의 기존 Eigen 및 zlib 환경 사용.
실험 위치: experiments/2026-11-26/results. 기본 실행은 같은 결과 경로를 다시 생성한다.
원시 입력: MADYPG/collision_evidence_20261113. 기존 입력은 수정하지 않는다.

synthetic_contact는 이식한 SweptFaceContact.h를 직접 호출한다.
native_replay는 기존 collision_probe.cpp의 모델 구성을 재사용하고 원본 TimeStepController 및 16번 헤더를 새로 컴파일한다.
원본 GUI 실행 전체를 녹화 재생하는 실험은 아니다. 2026-11-13 frame 0 저장 자료로 공통 모델을 재구성한 CPU 대조 실험이다.
original / vertex26 / face26 / face6 / face2 모두 같은 입력. 천 제약 25회 고정. OpenMP 1 스레드 고정.
face 계열 초기화의 위치 보정은 initialized 파일에 별도 저장한다. 입력 상태 파일의 SHA256으로 분기 전 동일성을 검증한다.
step_ms에는 후크 계측 오버헤드가 포함된다. 진단과 파일 쓰기는 제외한다. GUI FPS로 해석하지 않는다.
FACE16 교차 검사는 변이 삼각형의 열린 내부를 관통하는 경우만 세므로 공면·경계 접촉과 내부 완전 포함을 보증하지 않는다.

전체 앱 재빌드: MADYPG/build_debug.ps1. 이전 경로의 CMakeCache 충돌을 피하도록 새 build_maintenance를 사용한다.
