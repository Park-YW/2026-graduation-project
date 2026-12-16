@echo off
setlocal
set OMP_NUM_THREADS=1
cd /d "%~dp0"
bin\mesh2yarns_projection.exe --scene=3 --physics-sequence=16-3 --sequence-start=343 --force=3 --iterations=25 %*
