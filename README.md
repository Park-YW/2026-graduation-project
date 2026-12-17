# 니트 시뮬레이션의 관통과 걸림 개선

2026 졸업 프로젝트 및 독립심화학습 연구입니다. 양말을 발에 당겨 신기는 장면에서 베이스 메시의 정점이 발 바깥에 있어도 삼각형 내부가 발과 교차하는 문제를 조사했습니다. 충돌 검사 시점과 위치 보정 방식을 바꿔 관통, 걸림, 진동, 이탈 및 연산 시간을 비교합니다.

## 원본 연구와 라이선스

Georg Sperl, Rahul Narain, Chris Wojtan의 [*Mechanics-Aware Deformation of Yarn Pattern Geometry*](https://visualcomputing.ist.ac.at/publications/2021/MADYPG/) (ACM Transactions on Graphics, 40(4), 2021)와 [공개 구현 MADYPG](https://git.ist.ac.at/gsperl/MADYPG)를 기반으로 합니다.

- 원저작권 표기와 MIT 이용 조건은 [원본 LICENSE.txt](MADYPG/LICENSE.txt)에 보존했습니다. [원본 README](MADYPG/README.md)에 논문 인용 정보와 데이터 설명이 있습니다.
- [PositionBasedDynamics](https://github.com/InteractiveComputerGraphics/PositionBasedDynamics) 등 외부 라이브러리에는 [해당 라이선스](MADYPG/src/dependencies/PositionBasedDynamics/LICENSE)와 각 소스의 고지가 적용됩니다.
- 이 저장소에서 초기 예제를 가져온 커밋은 `69a3837`, 작업 중인 디버그 구현과 충돌 기록을 이식한 커밋은 `e141e4a`입니다. 두 번호는 이 프로젝트 내부의 이력입니다.

## 원본에서 사용한 부분과 이 프로젝트의 변경 사항

| 영역 | 원본에서 사용 | 이 프로젝트에서 추가·수정 |
|---|---|---|
| 장면과 렌더링 | 양말·발 모델, 실 패턴의 선계산 변위, 실 매핑 및 렌더링 | 실 및 베이스 메시의 상태 기록과 관통 확인 도구 |
| 물리 계산 | PositionBasedDynamics 기반 천의 인장·전단·굽힘 제약과 발 접촉 | 위치·속도 보정 순서 비교, [물리 스텝](MADYPG/src/dependencies/PositionBasedDynamics/Simulation/TimeStepController.cpp) 안에서 면 검사 호출 |
| 면 충돌 | 기존 베이스 메시와 발의 삼각형 데이터 | [경계 상자 트리와 분리축 검사, 위치 보정](MADYPG/src/mesh/SweptFaceContact.h), [검사 주기와 모드 설정](MADYPG/src/mesh/FaceContactSchedule.h) |
| 성능과 검증 | 원본 장면 실행 경로 | CPU 병렬 처리, [GPU 비교 구현](MADYPG/src/mesh/FaceContactGpu.cpp), 실험 재생, [FPS 기록](MADYPG/src/utils/FpsRecorder.h) 및 분석 보고서 |

16-1-6은 충돌로 이동이 제한될 때 접선 방향 이동을 보존합니다. 16-1-7은 면별 보정량을 정점별로 모읍니다. 17은 두 방식을 결합하고, 17-1은 한 번에 정점을 밀어내는 거리를 최대 10 mm로 제한합니다. 면 교차 지표는 베이스 메시와 발 사이를 측정합니다. 개별 실 표면의 관통은 별도로 확인해야 합니다.

## 실행 및 연구 기록

- Windows에서 [빌드 안내](MADYPG/WINDOWS_BUILD.md)를 확인한 뒤 [빌드 스크립트](MADYPG/build_debug.ps1)와 [16-1-6 실행 스크립트](MADYPG/run_face_contact_16_1_6.cmd)를 사용합니다.
- [초기 CPU 실험](experiments/2026-11-26/README_KO.txt) · [분석 보고서](docs/2026-11-26/먼저_읽기.html) · [실행 조건](docs/2026-11-26/실험결과/raw/run_metadata.json) · [이식 검증 요약](docs/2026-11-26/import_summary.json)
- [면 충돌 재현 방법](experiments/2026-12-04/review/README_KO.txt) · [코드 해설](docs/2026-12-04/code-guide-v2/index.html) · [FPS 사용법](docs/2026-12-10/FPS_사용법.html)
- HTML은 저장소를 내려받아 브라우저에서 열 수 있습니다. 물리 스텝 시간과 렌더링을 포함하는 FPS는 측정 범위가 다릅니다. 빌드 산출물, 자동 로그 및 대용량 프레임 덤프는 별도로 관리합니다.

### 실험 경로

문서와 보관된 실행 기록의 상대 경로는 저장소 루트를 기준으로 합니다. 500프레임 비교 노트북을 저장소 밖에서 실행할 때는 환경 변수 MADYPG_REPO로 저장소 위치를 지정할 수 있습니다.

별도 배포용 보고서와 노트북은 research-output/ 아래에 생성됩니다. 과거 코드 해설을 다시 생성하는 build_reading.py에는 외부 원고 research-output/2_코드_설명.md가 필요합니다. 이미 생성된 해설은 원고 없이 열람할 수 있습니다. 일부 분석은 해당 실험을 먼저 실행해 로컬 결과를 생성해야 합니다.
