@echo off
cd /d "%~dp0"
bin\mesh2yarns_debug.exe --debug --hidden --force=3 --dt=0.0005 --frames=2000 --save-every=100 --outputdir=debug_runs/smaller_dt_%RANDOM%
