@echo off
cd /d "%~dp0"
bin\mesh2yarns_projection.exe --physics-sequence=16-1 --sequence-start=343 --force=3 --iterations=25
