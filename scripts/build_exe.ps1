param([switch]$SkipInstall, [switch]$SkipVerify, [string]$OutputDirectory='artifacts/release/LineDogPet')
$ErrorActionPreference = 'Stop'
$projectRoot = [IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
$distribution = [IO.Path]::GetFullPath((Join-Path $projectRoot $OutputDirectory))
if (-not $distribution.StartsWith($projectRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) { throw 'OutputDirectory must stay inside the project.' }
$env:PYINSTALLER_CONFIG_DIR = Join-Path $projectRoot 'artifacts\build\pyinstaller-cache'
if (-not (Test-Path -LiteralPath $python)) { throw 'Run setup.bat before building.' }
Push-Location -LiteralPath $projectRoot
try {
    if (-not $SkipInstall) {
        & $python -m pip --disable-pip-version-check --keyring-provider disabled install -r requirements/build.txt
        if ($LASTEXITCODE -ne 0) { throw 'Build dependency installation failed.' }
    }
    $staging = Join-Path $projectRoot 'artifacts\build\package'
    & $python -m PyInstaller --noconfirm --clean --workpath artifacts/build/pyinstaller --distpath $staging packaging/LineDogPet.spec
    if ($LASTEXITCODE -ne 0) { throw 'EXE build failed.' }
    $bundle = [IO.Path]::GetFullPath((Join-Path $staging 'LineDogPet'))
    if ($bundle -eq $distribution) { throw 'Output must differ from staging.' }
    # Replace complete bundles rather than merging deleted GIFs back in.
    if (Test-Path -LiteralPath $distribution) {
        if (-not (Test-Path -LiteralPath (Join-Path $distribution 'LineDogPet.exe'))) { throw 'Existing output is not a LineDogPet bundle; choose a new directory.' }
        $archive = [IO.Path]::GetFullPath((Join-Path $projectRoot ('artifacts\archive\release-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff'))))
        if (-not $archive.StartsWith($projectRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) { throw 'Archive is outside project.' }
        New-Item -ItemType Directory -Path (Split-Path -Parent $archive) -Force | Out-Null
        Move-Item -LiteralPath $distribution -Destination $archive
    }
    New-Item -ItemType Directory -Path (Split-Path -Parent $distribution) -Force | Out-Null
    Move-Item -LiteralPath $bundle -Destination $distribution
    if (-not $SkipVerify) {
        & $python tests/exe_smoke.py (Join-Path $distribution 'LineDogPet.exe')
        if ($LASTEXITCODE -ne 0) { throw 'EXE verification failed.' }
    }
    Write-Host ('Ready: ' + (Join-Path $distribution 'LineDogPet.exe'))
} finally { Pop-Location }
