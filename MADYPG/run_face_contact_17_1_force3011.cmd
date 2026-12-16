@echo off
setlocal
cd /d "%~dp0"
set OMP_NUM_THREADS=4
bin\mesh2yarns_projection.exe --scene=3 --physics-sequence=17-1 --sequence-start=1 --force=3.011 --iterations=25 %*
