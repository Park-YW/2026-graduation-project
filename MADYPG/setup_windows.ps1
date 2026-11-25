param([switch]$Build)
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
$previousVS = $env:VCPKG_VISUAL_STUDIO_PATH
$previousPkgConfig = $env:PKG_CONFIG
try {
    if (-not (Test-Path '.venv\Scripts\python.exe')) {
        python -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw 'Python venv creation failed.' }
    }
    & '.\.venv\Scripts\python.exe' -c 'import sys; print(sys.executable)'
    if ($LASTEXITCODE -ne 0) { throw 'Python venv verification failed.' }

    git submodule update --init --recursive
    if ($LASTEXITCODE -ne 0) { throw 'Submodule initialization failed.' }

    $vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
    if (-not (Test-Path $vswhere)) { throw 'Visual Studio Installer was not found.' }
    $vs = & $vswhere -latest -version '[17.0,18.0)' -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if (-not $vs) { throw 'Visual Studio 2022 C++ tools are required.' }
    $env:VCPKG_VISUAL_STUDIO_PATH = $vs

    # Keep the repository's 2021 ports, using a VS2022-capable tool separately.
    New-Item -ItemType Directory -Force build-tools | Out-Null
    $tool = Join-Path $PSScriptRoot 'build-tools\vcpkg.exe'
    if (-not (Test-Path $tool)) {
        Invoke-WebRequest 'https://github.com/microsoft/vcpkg-tool/releases/download/2022-02-24/vcpkg.exe' -OutFile $tool
    }
    $expectedHash = '893D9E95F35C8ACAF1079135DE1AE55383142D36F6CC933986A9C2780B564CCB'
    if ((Get-FileHash $tool -Algorithm SHA256).Hash -ne $expectedHash) {
        throw 'Unexpected vcpkg tool SHA256.'
    }
    $pkgConfig = Join-Path $PSScriptRoot 'build-tools\pkgconf\PFiles64\pkgconf-3.0.7\pkg-config.exe'
    if (-not (Test-Path $pkgConfig)) {
        $msi = Join-Path $PSScriptRoot 'build-tools\pkgconf.msi'
        Invoke-WebRequest 'https://github.com/pkgconf/pkgconf/releases/download/pkgconf-3.0.7/pkgconf-x64-3.0.7.msi' -OutFile $msi
        $extractDir = Join-Path $PSScriptRoot 'build-tools\pkgconf'
        $process = Start-Process msiexec.exe -ArgumentList @('/a', ('"' + $msi + '"'), '/qn', ('TARGETDIR="' + $extractDir + '"')) -Wait -PassThru -WindowStyle Hidden
        if ($process.ExitCode -ne 0) { throw 'pkgconf extraction failed.' }
    }
    $env:PKG_CONFIG = $pkgConfig
    & $pkgConfig --version
    if ($LASTEXITCODE -ne 0) { throw 'pkgconf verification failed.' }
    & $tool install eigen3 tbb `
        'magnum[core,gl,meshtools,shaders,scenegraph,trade,debugtools,sdl2application,primitives,anyimageimporter]' `
        'magnum-integration[imgui]' 'magnum-plugins[core,pngimporter,jpegimporter]' `
        --triplet x64-windows "--vcpkg-root=$PSScriptRoot\vcpkg" `
        "--overlay-ports=$PSScriptRoot\windows\ports" `
        "--overlay-triplets=$PSScriptRoot\windows\triplets" --disable-metrics
    if ($LASTEXITCODE -ne 0) { throw 'C++ dependency installation failed. See vcpkg/buildtrees logs.' }
    if ($Build) {
        & '.\.venv\Scripts\python.exe' exec.py mesh2yarns -r 0
        if ($LASTEXITCODE -ne 0) { throw 'MADYPG build failed.' }
    }
    Write-Host 'Preparation complete. Python: .venv\Scripts\python.exe'
} finally {
    $env:VCPKG_VISUAL_STUDIO_PATH = $previousVS
    $env:PKG_CONFIG = $previousPkgConfig
    Pop-Location
}
