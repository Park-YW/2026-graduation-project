@echo off
cd /d "%~dp0"
bin\mesh2yarns_projection.exe --physics-sequence=16-1-7 --sequence-start=1 --force=3 --iterations=25
