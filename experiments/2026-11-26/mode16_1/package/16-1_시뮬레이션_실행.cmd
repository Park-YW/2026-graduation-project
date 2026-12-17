@echo off
pushd "%~dp0..\..\..\..\MADYPG" || exit /b 1
call run_face_contact_16_1.cmd
set "result=%errorlevel%"
popd
exit /b %result%
