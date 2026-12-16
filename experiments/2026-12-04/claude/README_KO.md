# 2026-12-04 실험 (Claude)

물리만 다시 돌리는 실행 파일 `lab`과 그 결과다. GUI, 실 매핑, 렌더링은 포함하지 않는다.

## 무엇이 들어 있나

| 파일 | 내용 |
|---|---|
| `FaceContactLab.h` | `MADYPG/src/mesh/SweptFaceContact.h`의 실험용 복사본. 옵션(풀이 방식, 이동 제한 방식, 검사 시점)과 계측을 붙였다. 기본 옵션에서는 원본과 같은 계산을 한다 |
| `lab.cpp` | 0프레임 상태에서 출발해 FORK 프레임까지 원본으로 진행한 뒤, 지정한 방식으로 HORIZON 프레임을 더 계산한다 |
| `runs.txt`, `run_all.py` | 문서에 쓴 실행 목록과 일괄 실행 |
| `scripts/` | 결과 분석과 그림. `geom.py`는 C++과 따로 작성한 교차 판정(검증용) |
| `gpu/face_kernel.comp` | 16-2의 면 단계를 OpenGL 컴퓨트 셰이더로 옮긴 것 |
| `gpu/verify_kernel.py` | 셰이더 결과를 C++ 결과와 비교 |
| `results/` | 실행별 `frames.csv` (프레임별 지표). 위치 배열은 용량 때문에 넣지 않았다. Git에서는 제외되는 폴더 |

## 빌드와 실행 (Windows)

저장소 루트에서:

```powershell
cmake -S experiments/2026-11-26 -B experiments/2026-11-26/build -G "Visual Studio 17 2022" -A x64
cmake --build experiments/2026-11-26/build --config Release --target lab
python experiments/2026-12-04/claude/run_all.py experiments/2026-11-26/build/Release/lab.exe
python experiments/2026-12-04/claude/scripts/fig3.py
python experiments/2026-12-04/claude/scripts/fig5.py
python experiments/2026-12-04/claude/scripts/metrics.py z_16 z_161 z_162
```

한 건만 실행:

```powershell
lab.exe MADYPG/collision_evidence_20261113 OUT 0 1000 prod=16-2 threads=4
```

`prod=이름`은 GUI와 같은 `SweptFaceContact`와 `FaceContactSchedule.h`를 쓴다. 이름: 16, 16-1, 16-2, 16-3, 16-1-1 ~ 16-1-8.
`prod` 없이 `mode= period= hook0= last= solver= combine= sort= clip=`을 주면 `FaceContactLab`으로 임의 조합을 돌린다 (`lab.cpp` 맨 위 설명).

## 셰이더 확인

```powershell
lab.exe MADYPG/collision_evidence_20261113 OUT 342 30 solver=1 combine=1 sort=1 dump=360:13
pip install moderngl numpy
python experiments/2026-12-04/claude/gpu/verify_kernel.py OUT/dump MADYPG/collision_evidence_20261113
```

## 이 결과가 만들어진 환경

- Linux, GCC 13.3, `-O3`(CMake Release), 2코어 컨테이너. Windows/MSVC가 아니다.
- 원본(0번) 물리는 이 환경에서도 Windows 저장 결과와 비트 단위로 같았다 (342프레임 상태, 543프레임 위치).
- 16번 계열은 같지 않았다. 342에서 16번을 켠 뒤 343프레임에서 이미 최대 6.0 mm 차이가 난다. `SweptFaceContact::build`의 `std::nth_element`가 컴파일러마다 다른 순서를 내고, 16번은 발 삼각형을 처리하는 순서에 따라 결과가 달라지기 때문이다. 따라서 16번 계열의 수치는 Windows에서 다시 돌리면 조금 달라진다. 걸리는 정점(정점 9)과 원인은 Windows 쪽 분석(`../snag`)과 일치했다.
- 16-2, 16-1-7, 16-1-8은 발 삼각형 목록을 번호순으로 정렬하므로 이 순서 문제는 없다. 다만 Windows에서 같은 값이 나오는지는 확인하지 못했다.
- GUI 프로그램(`mesh2yarns_projection.exe`)은 빌드하지 못했다. `PBDSimulation.cpp`는 문법 검사만 통과시켰고 `MainApplication.cpp`는 컴파일하지 못했다.
- 시간 측정값은 이 컨테이너 기준이다. 방식 간 비율만 참고한다.
