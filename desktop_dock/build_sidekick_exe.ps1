param(
    [string]$ApiUrl = "",
    [string]$DashboardUrl = "",
    [switch]$Clean
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$VenvDir = Join-Path $RepoRoot ".venv_sidekick_build"
$DistDir = Join-Path $RepoRoot "dist_sidekick"
$BuildDir = Join-Path $RepoRoot "build_sidekick"
$SpecDir = Join-Path $BuildDir "spec"
$ConfigPath = Join-Path $PSScriptRoot "sidekick_config.json"

Write-Host "Building standalone WhatsApp_IQ_Sidekick.exe (zero Python/ML dependencies required on target PC)..." -ForegroundColor Cyan

if ($Clean -and (Test-Path $VenvDir)) {
    Remove-Item -Recurse -Force $VenvDir
}

if (-not (Test-Path (Join-Path $VenvDir "Scripts\python.exe"))) {
    Write-Host "Creating isolated lightweight build environment (.venv_sidekick_build)..." -ForegroundColor Yellow
    $basePy = Join-Path $RepoRoot "backend\.venv\Scripts\python.exe"
    if (Test-Path $basePy) {
        $sysPy = & $basePy -c "import sys; print(sys._base_executable)"
    } else {
        $sysPy = (Get-Command python).Source
    }
    & $sysPy -m venv $VenvDir
    if ($LASTEXITCODE -ne 0) { throw "Failed to create .venv_sidekick_build" }
}

$VenvPy = Join-Path $VenvDir "Scripts\python.exe"
$VenvPip = Join-Path $VenvDir "Scripts\pip.exe"

Write-Host "Installing minimal Sidekick packages (PySide6, httpx, pynput, pyinstaller)..." -ForegroundColor Yellow
& $VenvPy -m pip install --quiet --upgrade pip
& $VenvPy -m pip install --quiet "PySide6>=6.7.0" "httpx>=0.27.0" "pynput>=1.7.7" "pyinstaller>=6.10.0"
if ($LASTEXITCODE -ne 0) { throw "pip install failed in .venv_sidekick_build" }

# Optional: bake deployed backend & dashboard URLs directly into the standalone .exe
$addDataArgs = @()
$createdTempConfig = $false
if ($ApiUrl -or $DashboardUrl) {
    $cfgObj = @{
        api_url       = $ApiUrl.Trim().TrimEnd("/")
        dashboard_url = $DashboardUrl.Trim().TrimEnd("/")
    }
    $cfgObj | ConvertTo-Json | Set-Content -Path $ConfigPath -Encoding UTF8
    $addDataArgs = @("--add-data", "$ConfigPath;.")
    $createdTempConfig = $true
    Write-Host "Embedded default URLs -> API: $($cfgObj.api_url) | Dashboard: $($cfgObj.dashboard_url)" -ForegroundColor Green
} elseif (Test-Path $ConfigPath) {
    $addDataArgs = @("--add-data", "$ConfigPath;.")
}

New-Item -ItemType Directory -Force -Path $DistDir, $BuildDir, $SpecDir | Out-Null

$pyiArgs = @(
    "-m", "PyInstaller",
    "--noconfirm",
    "--clean",
    "--onefile",
    "--windowed",
    "--name", "WhatsApp_IQ_Sidekick",
    "--distpath", $DistDir,
    "--workpath", $BuildDir,
    "--specpath", $SpecDir,
    "--exclude-module", "torch",
    "--exclude-module", "transformers",
    "--exclude-module", "numpy",
    "--exclude-module", "scipy",
    "--exclude-module", "matplotlib",
    "--exclude-module", "tkinter"
) + $addDataArgs + @(
    (Join-Path $PSScriptRoot "whatsapp_iq_dock.py")
)

try {
    & $VenvPy @pyiArgs
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed with exit code $LASTEXITCODE" }
} finally {
    if ($createdTempConfig -and (Test-Path $ConfigPath)) {
        Remove-Item -Force $ConfigPath
    }
}

$exePath = Join-Path $DistDir "WhatsApp_IQ_Sidekick.exe"
if (Test-Path $exePath) {
    $mb = [math]::Round((Get-Item $exePath).Length / 1MB, 1)
    Write-Host ""
    Write-Host "Built successfully: $exePath ($mb MB)" -ForegroundColor Green
    Write-Host "Copy this single .exe to any Windows PC and double-click to launch the floating sidebar." -ForegroundColor Cyan
} else {
    throw "Expected executable not found at $exePath"
}
