$ErrorActionPreference = 'Stop'
$sourceRoot = $PSScriptRoot
$dependencyRoot = Join-Path (Split-Path $sourceRoot) 'MADYPG/vcpkg'
$buildShell = (Get-Command pwsh.exe).Source
cmake "-D_VCPKG_PWSH_PATH:FILEPATH=$buildShell" "-D_VCPKG_POWERSHELL_PATH:INTERNAL=$buildShell" -DFETCHCONTENT_UPDATES_DISCONNECTED=ON -S "$sourceRoot/src" -B "$sourceRoot/build_maintenance" -G 'Visual Studio 17 2022' -A x64 "-DCMAKE_TOOLCHAIN_FILE=$dependencyRoot/scripts/buildsystems/vcpkg.cmake" -DVCPKG_TARGET_TRIPLET=x64-windows
if ($LASTEXITCODE -ne 0) { throw 'Configure failed' }
cmake --build "$sourceRoot/build_maintenance" --config Release --target mesh2yarns -- /m:1 /nr:false /p:TrackFileAccess=false
if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
Copy-Item -LiteralPath "$sourceRoot/build_maintenance/Release/mesh2yarns.exe" -Destination "$sourceRoot/bin/mesh2yarns_debug.exe"

Copy-Item -LiteralPath "$sourceRoot/build_maintenance/Release/mesh2yarns.exe" -Destination "$sourceRoot/bin/mesh2yarns_projection.exe"
Copy-Item -LiteralPath "$sourceRoot/build_maintenance/Release/mesh2yarns.exe" -Destination "$sourceRoot/bin/mesh2yarns.exe"


