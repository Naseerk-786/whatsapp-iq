param(
    [switch]$Dev,
    [switch]$Build,
    [switch]$NoDock,
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $RepoRoot "backend"
$FrontendDir = Join-Path $RepoRoot "frontend"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"
$DistIndex = Join-Path $FrontendDir "dist\index.html"
$SetupScript = Join-Path $RepoRoot "setup_portable.ps1"

# Portable self-check: if copied to another laptop (missing or stale venv), run first-time setup automatically!
$VenvHealthy = $false
if (Test-Path $VenvPython) {
    try {
        & $VenvPython -c "import fastapi, uvicorn, lightgbm, transformers, google.genai" 2>$null
        if ($LASTEXITCODE -eq 0) { $VenvHealthy = $true }
    } catch {}
}

if (-not $VenvHealthy) {
    Write-Host "`n[WhatsApp IQ] Virtual environment missing or copied from another laptop -> running portable setup..." -ForegroundColor Yellow
    & $SetupScript -ForceRecreate
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

if ($Build -or (-not $Dev -and -not (Test-Path $DistIndex))) {
    Write-Host "`n[WhatsApp IQ] Building React frontend bundle..." -ForegroundColor Cyan
    Push-Location $FrontendDir
    try {
        npm run build
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    } finally {
        Pop-Location
    }
}

Write-Host "`n===========================================================" -ForegroundColor Green
Write-Host "  WhatsApp IQ — India Misinformation Risk Scorer" -ForegroundColor Green
Write-Host "===========================================================" -ForegroundColor Green

if (-not $NoDock) {
    $DockLauncher = Join-Path $RepoRoot "launch_dock.ps1"
    if (Test-Path $DockLauncher) {
        & $DockLauncher -ApiUrl "http://127.0.0.1:$Port"
    }
}

if ($Dev) {
    Write-Host "  Mode:     DEV (Hot Reload + WhatsApp Auto-Snip Sidebar)" -ForegroundColor Yellow
    Write-Host "  Backend:  http://127.0.0.1:$Port  (Docs: /docs)" -ForegroundColor Cyan
    Write-Host "  Frontend: http://localhost:5173" -ForegroundColor Cyan
    Write-Host "`nStarting Vite dev server in a separate window..." -ForegroundColor Gray
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$FrontendDir'; npm run dev"
    Set-Location $BackendDir
    & $VenvPython -m uvicorn app.main:app --host 127.0.0.1 --port $Port --reload
} else {
    Write-Host "  Mode:     UNIFIED FULL-STACK + WHATSAPP RIGHT-EDGE SIDEBAR" -ForegroundColor Yellow
    Write-Host "  App URL:  http://127.0.0.1:$Port" -ForegroundColor Cyan
    Write-Host "  API Docs: http://127.0.0.1:$Port/docs" -ForegroundColor Cyan
    Write-Host "  Sidebar:  Auto-appears on right edge whenever WhatsApp Web/Desktop is active" -ForegroundColor Green
    Write-Host "`nPress Ctrl+C to stop.`n" -ForegroundColor Gray
    Set-Location $BackendDir
    & $VenvPython -m uvicorn app.main:app --host 127.0.0.1 --port $Port
}
