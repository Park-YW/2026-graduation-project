@echo off
setlocal
cd /d "%~dp0"
bin\mesh2yarns_projection.exe --scene=3 --physics-sequence=16-1-5 --sequence-start=1 --force=3 --iterations=25 %*
