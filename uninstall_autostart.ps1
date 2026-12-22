$StartupDir = [Environment]::GetFolderPath("Startup")
$ShortcutPath = Join-Path $StartupDir "WhatsApp_IQ_Sidebar.lnk"

if (Test-Path $ShortcutPath) {
    Remove-Item -Force $ShortcutPath
    Write-Host "[WhatsApp IQ] Removed Windows Startup shortcut." -ForegroundColor Yellow
} else {
    Write-Host "[WhatsApp IQ] No Windows Startup shortcut found." -ForegroundColor Gray
}
