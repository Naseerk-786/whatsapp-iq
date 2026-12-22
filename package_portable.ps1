<#
.SYNOPSIS
  Creates a clean, self-contained portable transfer folder/ZIP of WhatsApp IQ
  ready to copy to another Windows laptop (includes trained HingMBERT + LightGBM +
  FAISS artifacts AND pre-built React frontend\dist so Node.js is NOT needed!).
#>
param(
    [switch]$IncludeEnvKey,
    [switch]$Zip,
    [string]$OutDir = ""
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $OutDir) {
    $OutDir = Join-Path $RepoRoot "portable_export\WhatsApp_IQ_Portable"
}

Write-Host "`n[WhatsApp IQ] Packaging portable bundle for transfer to another laptop..." -ForegroundColor Cyan

# Ensure frontend/dist is fresh
$DistIndex = Join-Path $RepoRoot "frontend\dist\index.html"
if (-not (Test-Path $DistIndex)) {
    Write-Host "ERROR: frontend\dist not built yet. Run 'cd frontend; npm run build' first." -ForegroundColor Red
    exit 1
}

if (Test-Path $OutDir) {
    Remove-Item -Recurse -Force $OutDir
}
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

# Top-level scripts & docs
foreach ($f in @(
    "RUN_WHATSAPP_IQ.bat",
    "start_app.ps1",
    "setup_portable.ps1",
    "launch_dock.ps1",
    "install_autostart.ps1",
    "uninstall_autostart.ps1",
    "README.md",
    ".gitignore"
)) {
    $src = Join-Path $RepoRoot $f
    if (Test-Path $src) { Copy-Item $src (Join-Path $OutDir $f) }
}

# Copy folders cleanly excluding venv, node_modules, __pycache__, .env
function Copy-CleanTree([string]$RelPath) {
    $src = Join-Path $RepoRoot $RelPath
    $dst = Join-Path $OutDir $RelPath
    if (-not (Test-Path $src)) { return }
    New-Item -ItemType Directory -Force -Path $dst | Out-Null
    $null = robocopy $src $dst /E /XD .venv node_modules __pycache__ .pytest_cache /XF *.pyc *.tmp .env kaggle.json /NFL /NDL /NJH /NJS
}

Copy-CleanTree "backend\app"
Copy-CleanTree "backend\data"
Copy-CleanTree "backend\scripts"
Copy-CleanTree "backend\tests"
Copy-CleanTree "backend\artifacts"
Copy-CleanTree "desktop_dock"
Copy-CleanTree "docs"
Copy-CleanTree "notebooks"
Copy-CleanTree "frontend\dist"
Copy-CleanTree "frontend\src"

foreach ($bf in @("backend\requirements.txt", "backend\.env.example")) {
    Copy-Item (Join-Path $RepoRoot $bf) (Join-Path $OutDir $bf)
}
foreach ($ff in @("frontend\package.json", "frontend\index.html", "frontend\vite.config.ts", "frontend\tsconfig.json")) {
    Copy-Item (Join-Path $RepoRoot $ff) (Join-Path $OutDir $ff)
}

if ($IncludeEnvKey) {
    $envSrc = Join-Path $RepoRoot "backend\.env"
    if (Test-Path $envSrc) {
        Copy-Item $envSrc (Join-Path $OutDir "backend\.env")
        Write-Host "  Included backend\.env (keep this transfer private!)" -ForegroundColor Yellow
    }
} else {
    Write-Host "  Excluded backend\.env for security (target laptop will prompt once for GEMINI_API_KEY on first run)." -ForegroundColor Gray
}

Write-Host "Portable folder ready at: $OutDir" -ForegroundColor Green

if ($Zip) {
    $zipPath = "$OutDir.zip"
    if (Test-Path $zipPath) { Remove-Item -Force $zipPath }
    Write-Host "Compressing to $zipPath (may take ~30s due to HingMBERT weights)..." -ForegroundColor Cyan
    Compress-Archive -Path "$OutDir\*" -DestinationPath $zipPath -CompressionLevel Optimal
    $mb = [math]::Round((Get-Item $zipPath).Length / 1MB, 1)
    Write-Host "Portable ZIP ready: $zipPath ($mb MB)" -ForegroundColor Green
}

Write-Host "`nOn the other laptop:" -ForegroundColor Cyan
Write-Host "  1. Copy/extract the folder."
Write-Host "  2. Double-click RUN_WHATSAPP_IQ.bat (auto-installs Python deps + launches app + WhatsApp right-edge sidebar!)."
