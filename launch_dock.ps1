param(
    [string]$ApiUrl = "http://127.0.0.1:8000"
)

$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$VenvPythonw = Join-Path $RepoRoot "backend\.venv\Scripts\pythonw.exe"
$VenvPython = Join-Path $RepoRoot "backend\.venv\Scripts\python.exe"
$DockScript = Join-Path $RepoRoot "desktop_dock\whatsapp_iq_dock.py"

# Prevent duplicate floating pills by closing any prior dock instance cleanly
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*whatsapp_iq_dock.py*" } | ForEach-Object {
    Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
}

$env:WHATSAPP_IQ_API_URL = $ApiUrl
$PyExe = if (Test-Path $VenvPythonw) { $VenvPythonw } else { $VenvPython }

Write-Host "[WhatsApp IQ] Launching always-on-top PySide6 Sidekick Overlay..." -ForegroundColor Green
Start-Process -FilePath $PyExe -ArgumentList "`"$DockScript`"" -WorkingDirectory $RepoRoot
