param([switch]$SkipInstall, [switch]$SkipVerify)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    throw 'Missing .venv. Run: py -3.12 -m venv .venv'
}
Push-Location -LiteralPath $projectRoot
try {
    if (-not $SkipInstall) {
        & $python -m pip --disable-pip-version-check --keyring-provider disabled install -r requirements-build.txt
        if ($LASTEXITCODE -ne 0) { throw 'Build dependency installation failed.' }
    }
    & $python -m PyInstaller --noconfirm --clean LineDogPet.spec
    if ($LASTEXITCODE -ne 0) { throw 'EXE build failed.' }
    if (-not $SkipVerify) {
        & $python tests\exe_smoke.py dist\LineDogPet.exe
        if ($LASTEXITCODE -ne 0) { throw 'EXE verification failed.' }
    }
    Write-Host ('Ready: ' + (Join-Path $projectRoot 'dist\LineDogPet.exe'))
} finally {
    Pop-Location
}
