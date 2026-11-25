# 2026 졸업 프로젝트

현재 유지보수 작업은 이 저장소의 `MADYPG`에서 진행합니다.
`MADYPG_debug`(이전 copy-p)를 이식한 기준 커밋은 `e141e4a`입니다.

- 코드와 기본 실행 스크립트: `MADYPG/`
- 11월 26일 CPU 대조 실험: `experiments/2026-11-26/README_KO.txt`
- 분석 보고서 입구: `docs/2026-11-26/먼저_읽기.html`
- 전체 복사 검증: `docs/2026-11-26/import_summary.json`
- 원시 실행과 측정 범위: `docs/2026-11-26/실험결과/raw/run_metadata.json`

실험은 원본 C++ 코드를 새로 컴파일해 수행합니다. 전체 GUI와 GPU 성능을 검증한 결과는 아닙니다.
대형 debug_runs, bin, build 캐시는 로컬에 보존하며 Git에서 제외합니다.
기존 빌드 캐시에는 이전 경로가 있으므로 앱 재빌드는 `MADYPG/build_debug.ps1`의 새 `build_maintenance`를 사용합니다.
