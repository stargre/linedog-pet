param([switch]$SkipInstall, [switch]$SkipVerify, [string]$OutputDirectory='dist')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
$distribution = [IO.Path]::GetFullPath((Join-Path $projectRoot $OutputDirectory))
if (-not $distribution.StartsWith($projectRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'OutputDirectory must stay inside the project.'
}
$env:PYINSTALLER_CONFIG_DIR = Join-Path $projectRoot 'build\pyinstaller-cache'
if (-not (Test-Path -LiteralPath $python)) {
    throw 'Missing .venv. Run: py -3.12 -m venv .venv'
}
Push-Location -LiteralPath $projectRoot
try {
    if (-not $SkipInstall) {
        & $python -m pip --disable-pip-version-check --keyring-provider disabled install -r requirements-build.txt
        if ($LASTEXITCODE -ne 0) { throw 'Build dependency installation failed.' }
    }
    # Build into a staging folder; keep the familiar dist\LineDogPet.exe path.
    $staging = Join-Path $projectRoot 'build\package'
    & $python -m PyInstaller --noconfirm --clean --distpath $staging LineDogPet.spec
    if ($LASTEXITCODE -ne 0) { throw 'EXE build failed.' }
    $bundle = Join-Path $staging 'LineDogPet'
    New-Item -ItemType Directory -Path $distribution -Force | Out-Null
    Copy-Item -LiteralPath (Join-Path $bundle '_internal') -Destination $distribution -Recurse -Force
    Copy-Item -LiteralPath (Join-Path $bundle 'LineDogPet.exe') -Destination (Join-Path $distribution 'LineDogPet.exe') -Force
    if (-not $SkipVerify) {
        & $python tests\exe_smoke.py (Join-Path $distribution 'LineDogPet.exe')
        if ($LASTEXITCODE -ne 0) { throw 'EXE verification failed.' }
    }
    Write-Host ('Ready: ' + (Join-Path $distribution 'LineDogPet.exe'))
} finally {
    Pop-Location
}
