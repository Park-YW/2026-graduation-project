@echo off
cd /d "%~dp0"
bin\mesh2yarns_debug.exe --debug --hidden --force=2.2 --frames=1000 --save-every=50 --outputdir=debug_runs/manual_%RANDOM%
