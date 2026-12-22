<#
.SYNOPSIS
  First-time portable setup for WhatsApp IQ on ANY Windows laptop (GPU or CPU-only, no Node.js required!).
#>
param(
    [switch]$ForceRecreate,
    [switch]$CpuOnly
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $RepoRoot "backend"
$VenvDir = Join-Path $BackendDir ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
$ReqFile = Join-Path $BackendDir "requirements.txt"
$EnvFile = Join-Path $BackendDir ".env"
$EnvExample = Join-Path $BackendDir ".env.example"

Write-Host "`n===========================================================" -ForegroundColor Cyan
Write-Host "  WhatsApp IQ — Portable First-Time Laptop Setup" -ForegroundColor Cyan
Write-Host "===========================================================`n" -ForegroundColor Cyan

# 1. Locate compatible Python (3.12 / 3.11 / 3.10)
$BasePython = $null
foreach ($candidate in @(
    @("py", "-3.12"),
    @("py", "-3.11"),
    @("py", "-3.10"),
    @("python", "")
)) {
    try {
        if ($candidate[1]) {
            $ver = & $candidate[0] $candidate[1] --version 2>$null
        } else {
            $ver = & $candidate[0] --version 2>$null
        }
        if ($LASTEXITCODE -eq 0 -and $ver -match "Python 3\.(10|11|12)") {
            $BasePython = $candidate
            Write-Host "[1/4] Found $ver" -ForegroundColor Green
            break
        }
    } catch {}
}

if (-not $BasePython) {
    Write-Host "ERROR: Python 3.10, 3.11, or 3.12 is required on this laptop." -ForegroundColor Red
    Write-Host "Install Python 3.12 from https://www.python.org/downloads/ (check 'Add python.exe to PATH') and re-run." -ForegroundColor Yellow
    exit 1
}

# 2. Create a clean local virtual environment (replaces any stale venv copied from another PC)
if ($ForceRecreate -and (Test-Path $VenvDir)) {
    Write-Host "[2/4] Removing stale virtual environment..." -ForegroundColor Yellow
    Remove-Item -Recurse -Force $VenvDir
}

if (-not (Test-Path $VenvPython)) {
    Write-Host "[2/4] Creating fresh local virtual environment in backend\.venv..." -ForegroundColor Cyan
    if ($BasePython[1]) {
        & $BasePython[0] $BasePython[1] -m venv $VenvDir
    } else {
        & $BasePython[0] -m venv $VenvDir
    }
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

& $VenvPython -m pip install --upgrade pip --quiet

# 3. Install PyTorch matching this laptop's hardware (NVIDIA CUDA vs lightweight CPU)
$HasNvidia = $false
if (-not $CpuOnly) {
    try {
        $gpu = & nvidia-smi --query-gpu=name --format=csv,noheader 2>$null
        if ($LASTEXITCODE -eq 0 -and $gpu) {
            $HasNvidia = $true
            Write-Host "[3/4] Detected NVIDIA GPU ($($gpu.Trim())) -> installing CUDA PyTorch..." -ForegroundColor Green
        }
    } catch {}
}

$TorchOk = $false
try {
    & $VenvPython -c "import torch" 2>$null
    if ($LASTEXITCODE -eq 0) { $TorchOk = $true }
} catch {}

if (-not $TorchOk) {
    if ($HasNvidia) {
        & $VenvPython -m pip install torch --index-url https://download.pytorch.org/whl/cu121
    } else {
        Write-Host "[3/4] No NVIDIA GPU detected -> installing fast CPU PyTorch (works on any laptop)..." -ForegroundColor Yellow
        & $VenvPython -m pip install torch --index-url https://download.pytorch.org/whl/cpu
    }
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

Write-Host "[3/4] Installing WhatsApp IQ Python dependencies..." -ForegroundColor Cyan
& $VenvPython -m pip install -r $ReqFile
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

# 4. Ensure backend/.env exists
if (-not (Test-Path $EnvFile) -and (Test-Path $EnvExample)) {
    Copy-Item $EnvExample $EnvFile
    Write-Host "`n[4/4] Created backend\.env from template." -ForegroundColor Yellow
    Write-Host "Paste your Gemini API key below (or press Enter to run offline Stage 1 + FAISS mode):" -ForegroundColor Cyan
    $keyInput = Read-Host "GEMINI_API_KEY"
    if ($keyInput -and $keyInput.Trim().Length -gt 8) {
        $content = Get-Content $EnvFile -Raw
        $content = $content -replace "(?m)^GEMINI_API_KEY=.*$", ("GEMINI_API_KEY=" + $keyInput.Trim())
        Set-Content -Path $EnvFile -Value $content -Encoding UTF8
        Write-Host "Saved GEMINI_API_KEY to backend\.env." -ForegroundColor Green
    } else {
        Write-Host "Skipped key for now — you can edit backend\.env anytime." -ForegroundColor Gray
    }
} else {
    Write-Host "[4/4] Found existing backend\.env." -ForegroundColor Green
}

# Check trained artifacts
$ArtDir = Join-Path $BackendDir "artifacts"
if (-not (Test-Path (Join-Path $ArtDir "lgbm_fe_model.joblib"))) {
    Write-Host "`nNOTE: Trained artifacts not found in backend\artifacts\." -ForegroundColor Yellow
    Write-Host "Run: backend\.venv\Scripts\python.exe backend\scripts\train_local_pipeline.py" -ForegroundColor Cyan
}

Write-Host "`nSetup complete! Launch anytime by double-clicking RUN_WHATSAPP_IQ.bat or running .\start_app.ps1" -ForegroundColor Green
