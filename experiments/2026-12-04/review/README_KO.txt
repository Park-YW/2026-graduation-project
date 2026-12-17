2026-12-04 Windows 후속 검증
저장소: F:/GIT - Graduation Project/2026-graduation-project
사용자 결과: D:/경희대/4-2/독립심화학습/12월 4일
초기 수정 전 소스 사본은 이전 커밋 2d67848의 before_gpu에서 확인할 수 있습니다. 실행 파일은 아래 명령으로 빌드합니다.

빌드 (PowerShell, 저장소 루트):
cmake --build experiments/2026-11-26/build --config Release --target lab gpu_face_replay gpu_face_contract face_schedule_contract -- /m:1 /nodeReuse:false
MADYPG/build_debug.ps1  (vcpkg PowerShell 경로를 현재 pwsh.exe로 설정하는 기존 스크립트)

원인 검증: lab DATA OUT 0 543 mode=orig / mode=sdf period=1 hook0=1 / prod=16
GPU 검증: gpu_face_replay DATA OUT 0 1000 prod=16-2 gpu=1 verify_gpu=1 threads=1
CPU 대조: gpu_face_replay DATA OUT 0 1000 prod=16-2 threads=1
DATA = MADYPG/collision_evidence_20261113
생산 코드의 GPU 런타임은 FaceContactGpu.cpp, FaceContactGpuShader.h. 원래 Claude의 lab은 GPU를 연결하지 않은 CPU 기준으로 유지.

검증 스크립트:
verify_cause.py / run_alternatives.py / analyze_alternatives.py / verify_final_geometry.py
benchmark.py: 3회 중 GUI 빌드와 겹친 trial0은 제외하고 trial1,2만 report_gpu.py에서 사용.
build_reading.py: 현재 C++ 77개 + 셰이더17개를 다시 문서화.
viewer_template.html + viewer_payload.json: 사용자의 시뮬레이션 다시보기 HTML. float32 원본 위치를 gzip 압축해 포함. 주로25프레임 간격, 양쪽에 공통인 실제 저장 프레임만 재생.

검증 결과:
gpu_validation.json: GPU 52,005회 정확성 및 전체 상태 일치, 실측 시간.
alternative_metrics.json: 23건의 Windows 시뮬레이션.
snag_validation.json: 이전 원인 실험과 현재 기준의1,658상태 일치, 정점9 단일 개입 재확인.
independent_final_checks.json: 별도 평면 교차/Gram 계산으로28건 확인.
gui_replay_check.json: GUI16-1-7(4스레드) 최종 좌표와 재현(1스레드) 일치.
schedules_verified.txt: 모든 모드 이름과 실제 호출 반복 번호 확인.

최종 판단:
처음부터는16-1-7, 중간343부터는16-3이 이번 조건에서 관통·장기고정0.
GPU16-2는 정확성 검증을 통과했지만 전체 스텝이 더 느려 가속용 권장안이 아님.
브라우저 file:// 정책 때문에 비교 HTML의 직접 UI 검증은 수행하지 못함. 우회하지 않음.
