# run_0007 관통 증거와 Python 재현

수집일: 2026-11-13. 정점 번호는 모두 배열과 같은 **0부터 시작하는 ID**입니다.

## 결론부터

**최초로 관측한 관통은 정점 1298의 적분 직후입니다.** 이 정점은 이후 천의 형태를 맞추는 계산 중 밖으로 돌아옵니다. 프레임 끝에 남는 관통은 정점 1432, 1440, 1460, 1463이며, 그중 처음 들어가는 정점이 1463입니다. 따라서 “1463이 최초 관통 정점”이라는 설명은 **위치 제약 계산 중 발생한 진입에 한정**해야 맞습니다. 저장된 프레임 두 장만 비교하면 1298의 일시적인 관통을 놓칩니다.

SDF는 발 표면까지의 부호 있는 거리입니다. 이 자료에서 +는 밖, 0은 표면, −는 안입니다. 표와 그래프에서는 m 대신 **mm**를 사용합니다. 접촉 허용거리 5 mm를 뺀 충돌 검사값과 혼동하지 않도록, 아래의 SDF는 모두 **허용거리를 빼기 전 거리**입니다.

| 사건 | 정점 ID | 직전 SDF (mm) | 직후 SDF (mm) | 의미 |
|---|---:|---:|---:|---|
| 외력 적용 후 위치 적분 | 1298 | +0.280380 | −0.347782 | 수집 구간에서 최초로 내부가 관측됨 |
| 위치 반복 3회차, 그룹 7, 제약 3481 | 1298 | −0.042192 | +0.009524 | 다시 밖으로 나옴 |
| 위치 반복 13회차, 그룹 8, 제약 3653 | 1463 | +0.001835 | −0.034034 | 형태 보정이 새 관통을 만듦 |

반복/그룹은 읽기 쉽게 **1부터**, 정점/제약 ID는 **0부터** 표기했습니다. 원본 CSV의 `iteration0`, `group0`는 0부터입니다. `first_before`, `first_after` 파일명은 최초 **위치 제약 진입**인 1463 사건을 뜻하며 최초 전체 관통은 아닙니다.

## 무엇을, 어떤 조건으로 수집했나

원본: `debug/debug_runs/session_1793327022783/run_0007`.
입력 `snapshot_000001`은 물리 frame 0, t=0입니다. 비교 대상 `snapshot_000002`는 물리 frame 1, t=0.001 s입니다. snapshot 번호 자체가 물리 프레임 번호는 아닙니다. 원본 timeline도 포함했습니다.

| 항목 | 조건 |
|---|---|
| 충돌 검사 대상 | base mesh 정점 대 고정된 발의 cubic SDF |
| base 정점 / 외력 선택 정점 | 2409 / 231 |
| force 설정 | 3.32399988, 적용 벡터 `(3*force, 0.5*force, 0)` |
| dt / substeps | float32 약 0.001 s / 1 |
| 위치 반복 / 속도 반복 | 25 / 5 |
| 제약 / 독립 그룹 | 11908 / 28 |
| strain / bending 강성 | 0.1 / 0.05 |
| 중력 | (0, −25, 0) |
| 접촉 강성 / 허용거리 | 3000 / 0.005 m |
| 천 마찰 / 발 마찰 / 유효 마찰 | 0.1 / 0.2 / 약 0.3 |
| SDF 구성 | 200 samples/m, domain padding 0.01 m, 발 scale 1 |
| 물리 수치 타입 | float32; SDF 보간은 double |

현재 C++의 실제 strain/bending/접촉 커널을 사용하는 `collision_probe.cpp`를 추가했습니다. 초기 위치·속도·질량·UV·면·선택 정점을 읽고 원래 순서로 실행하며, 적분 직후와 각 위치 제약 전후 SDF를 조사했습니다. 부호가 바뀌는 진입/이탈은 `native/transitions.csv`에 기록했습니다. 매 반복 전체 좌표와 SDF, 5개 관심 정점의 매 그룹 상태도 저장했습니다.

같은 그룹의 제약들은 정점을 공유하지 않는지 검사했고 통과했습니다. 계측에서는 그룹 내부를 순서대로 실행하지만 독립성 때문에 계산 의존성을 바꾸지 않습니다. 별도로 초기 상태로 되돌린 뒤 **원본 `TimeStepController::step()` 자체를 호출**해서 비교했습니다. 계측 실행과 원본 controller의 최종 위치·속도·SDF가 모두 비트 단위로 동일하며, 기존 저장 snapshot과도 동일했습니다. 새 GUI 실행을 관찰한 기록이 아니라, 저장된 run을 원본 물리 코드로 재실행한 증거입니다.

## 뚫리는 코드 흐름

아래 경로는 `MADYPG_debug_copy` 기준입니다.

1. `src/MainApplication.cpp:437` → `src/mesh/PBDSimulation.cpp:494`: 선택 정점에 외력을 분배해 속도를 바꿉니다. 핵심은 `velocity += (1 / selected_count) * invMass * dt * force`입니다.
2. `src/dependencies/PositionBasedDynamics/Simulation/TimeStepController.cpp:105`: `semiImplicitEuler()`가 그 속도로 위치를 옮깁니다. 이 직후 1298이 발 내부입니다. 아직 이 단계에서는 이동 경로의 충돌 시점에 정점을 멈추지 않습니다.
3. 같은 파일 121, 228행: `positionConstraintProjection()`이 25회 동안 천의 늘어남/굽힘을 보정합니다. 260행에서 각 `solvePositionConstraint()`를 실행합니다. 1298은 밖으로 나오지만, 13회차의 strain 제약 3653이 정점 1463을 안으로 옮깁니다. 그 삼각형 정점은 `[1454, 1463, 1460]`입니다.
4. 같은 파일 169행: 위치 계산이 끝나고 `collisionDetection()`을 호출합니다. `CubicSDFCollisionDetection.cpp:75`의 `collisionTest()`가 SDF를 읽고 83행에서 `dist = SDF - tolerance`를 만듭니다. 즉 실제 표면 밖이어도 5 mm 이내면 접촉 후보가 될 수 있습니다. 이 실행에서는 접촉 85개가 만들어졌습니다.
5. `TimeStepController.cpp:173, 324` → `Constraints.cpp:1846`: particle–rigidbody 접촉을 속도 단계에서 풉니다. 1876행의 실제 갱신은 `pd.getVelocity(...) += corr_v1`입니다. 이 경로는 해당 프레임의 정점 위치를 표면 밖으로 옮기지 않습니다.

**이 실행의 원인은 위치 이동/형태 보정이 발 내부로 들어가는 것을 허용하고, 나중의 접촉 처리가 속도를 보정해도 이미 들어간 현재 위치는 되돌리지 않는 구조입니다.** 단순히 “충돌 검출이 정점을 못 찾았다”는 설명과 다릅니다. 접촉 전후 전체 위치 배열이 비트 단위로 같다는 데이터도 수집했습니다. 이것은 모든 충돌 종류에 대한 일반화가 아니라 이 천 정점–고정 발 접촉 경로의 관찰입니다.

| 프레임 끝 정점 ID | 최종 SDF (mm) |
|---|---:|
| 1432 | −0.248096 |
| 1440 | −0.985551 |
| 1460 | −0.508589 |
| 1463 | −1.715912 |

1298의 최종 SDF는 +0.608446 mm입니다. 위치 보정 중 진입 이벤트 7개는 서로 다른 정점 7개가 아니라, 이탈·재진입을 포함한 4개 정점의 이벤트입니다.

## ‘처음’이라는 말의 범위와 한계

- 초기 base mesh 내부 정점은 0개입니다. 이 초기 상태에서 첫 물리 스텝을 실행한 조사에서 최초 음수 SDF가 적분 직후 1298에 나타났습니다.
- 시간 연속적인 최초 접촉시각(TOI)을 계산한 것은 아닙니다. 적분 전후 및 각 제약 전후의 이산 상태를 검사했습니다. 두 샘플 사이에 들어갔다가 나오는 사건이나 edge–edge 관통 전체를 배제하는 증거는 아닙니다.
- 위치 반복 13회차는 물리시간 13/25 ms라는 뜻이 아닙니다. 모두 같은 1 ms 스텝을 해결하는 수치 반복입니다.
- 판정은 원래 시뮬레이터의 cubic SDF 기준입니다. 독립적인 정밀 삼각형 내부검사와 별도로 대조한 결과는 아닙니다.
- SDF 유효 정점은 초기 401개, 최종 410개입니다. 나머지 grid 바깥 sentinel 값을 유효한 양의 거리로 해석하지 않습니다.
- 1432의 첫 진입은 약 −3.43 nm여서 영점 부근 수치 민감성이 큽니다. 최종 −0.248 mm 침투와 구분해야 합니다. 1298의 최초 −0.348 mm는 이 극미세 사건과 다릅니다.
- yarn center 내부 수는 초기부터 359개입니다. base 정점 0개와 다른 집계입니다. 기존 GUI의 빨간 yarn 점을 base mesh의 최초 관통 증거로 쓰면 안 됩니다.

## 눈으로 확인하는 방법

### 수집된 중간 단계 보기

`evidence_viewer.html`을 브라우저로 엽니다. 네트워크 연결 없이 동작합니다. 정점 선택에서 1298을 고르고 초기→적분 직후→3회차를 비교하면 진입 후 이탈이 보입니다. 1463을 선택하고 최초 제약 진입 직전/직후를 비교하면 문제의 형태 보정이 보입니다. 마우스 드래그로 회전, 휠로 확대합니다. 단계별 SDF 숫자를 함께 보세요. 화면 좌표는 표시용으로 반올림했으며 원시 NPY는 원래 정밀도를 보존합니다.

`crossing_closeups.png`는 국소 단면에서 SDF=0 경계와 전후 위치를 확대합니다. 화살표는 저장된 두 상태를 연결한 것으로, 측정된 시간 연속 궤적은 아닙니다. `sdf_timeline.png`는 반복별 SDF 변화입니다.

### 현재 디버그 시뮬레이터에서 보기

1. `MADYPG_debug_copy/run_debug_gui.cmd`를 실행합니다.
2. Debug Workbench에서 force 3.324, dt 0.001, friction 0.1, position iterations 25를 맞추고 **Apply + reset**합니다. 원래 run과 같은 장면을 사용해야 합니다.
3. **M** 또는 Render Options의 천 메시 표시를 켭니다. Collision 표시에서 파랑은 SDF=0, 주황은 허용거리 5 mm입니다. 단면선은 근사 시각화이므로 수치 판정을 우선합니다.
4. 자동 저장을 켜고 매 1프레임 저장하도록 설정합니다. **S / Step**으로 한 스텝 진행합니다. 저장된 상태의 cloth inside가 0→4가 되는지 확인합니다. `Last saved state`는 저장 직후에만 갱신되는 값입니다.
5. yarn center collision overlay의 빨간색은 yarn 중심점입니다. 이번 base mesh 증거와 혼동하지 않도록 해당 표시를 끄고 천 메시를 봅니다.

현 GUI의 Step은 전체 물리 스텝 단위이므로 1298의 일시적인 관통이나 제약 3653 직전/직후에서 멈출 수 없습니다. 그 구간은 위의 오프라인 뷰어로 확인합니다. GUI 관련 구현은 `src/MainApplication.cpp:1543` 이후 Debug Workbench, 천 메시 표시는 1051행 부근입니다. 이번 실행 환경에서는 GUI가 시작 직후 종료되어 새 GUI 화면의 동작을 직접 확인하지 못했고, 위 조작법은 현재 코드에서 확인했습니다.

## Python 재현

이 폴더 전체를 유지한 상태에서 실행합니다.

```powershell
python -m pip install numpy
python reproduce.py
```

`reproduce.py`는 C++ 실행 파일을 호출하는 래퍼가 아닙니다. NumPy로 외력→적분→strain/bending 25회→SDF 접촉 생성→속도 접촉 5회를 계산합니다. 입력은 초기 snapshot, 원래 precomputation의 제약 rest 행렬·그룹, 발 cubic SDF 계수입니다. 최종 snapshot은 비교에만 사용합니다. 따라서 **런타임 스텝의 Python 재현**이며, SDF 생성과 rest 행렬 생성까지 Python으로 다시 구현한 것은 아닙니다.

| 검증 | 결과 |
|---|---|
| 계측 C++ ↔ 기존 최종 snapshot 위치/속도/SDF | 비트 단위 동일 |
| 계측 C++ ↔ 원본 controller 위치/속도/SDF | 비트 단위 동일 |
| Python 위치: 25회 각각 및 최종 | 최대 절대 오차 0 m |
| Python 최종 SDF | 최대 절대 오차 0 m |
| 접촉 정점 집합 | 85개 동일 |
| 위치 제약 진입 7건의 ID·전후 SDF | 동일 |
| Python 최종 속도 | 최대 절대 오차 0.00003910065 m/s |

속도는 완전 동일하지 않습니다. Python의 gradient/접촉 산술 구현이 C++과 동일한 연산 순서를 모두 보장하지 않으며, 단일 원인까지 확정하지 않았습니다. 검증 허용오차는 0.0001 m/s로 명시했습니다. `comparison.json`의 `all_checks_pass`가 true인지 확인하세요. float32 덧셈 순서가 달라지면 위치 누적 오차가 생기므로 Eigen의 벡터 내적 연산 순서도 재현했습니다.

보고서/그림을 다시 만들려면 `python -m pip install matplotlib` 후 `python analyze_evidence.py`를 실행합니다. 기존 `replay.py`는 C++ 실행 래퍼이므로 이번 `reproduce.py`와 다릅니다.

## 파일 안내

| 파일 | 쓰임 |
|---|---|
| `transitions_mm.csv` | 모든 관측 진입/이탈, mm, 반복 1부터 |
| `stage_values_mm.csv` | 5개 정점의 단계별 위치·SDF·속도 |
| `native/transitions.csv` | C++ 위치 제약 전후 원본 기록, m, ID 0부터 |
| `native/watched.csv` | 5개 정점의 각 그룹 종료 상태 |
| `native/*_position.npy`, `*_sdf.npy` | 전체 정점 원시 데이터 |
| `native/constraints.csv` | 제약 ID, 그룹, 정점, rest 계수 |
| `native/contacts.csv` | C++ 접촉 85개와 마찰/접촉 정보 |
| `python/` | Python이 직접 계산한 결과 |
| `comparison.json`, `evidence_summary.json` | 검증 결과 및 핵심 사건 |
| `source/collision_probe.cpp` | 수집에 사용한 C++ 소스 사본 |
| `manifest.json` | 파일 SHA-256 및 수집 환경 |

C++ probe는 기존 프로젝트 의존성이 필요합니다. debug copy의 CMake에 `MADYPG_COLLISION_PROBE=ON` 옵션을 추가했으며 target은 `collision_probe`입니다. 물리 커널 자체는 수정하지 않았습니다. 소스 사본과 사용한 핵심 물리 소스의 해시를 남겼습니다. 본 패키지의 Python 재현에는 C++ 빌드가 필요하지 않습니다.
