# Adds a standard Windows Startup shortcut (current user only, no admin/registry hacks)
# so WhatsApp IQ backend + WhatsApp-aware Right-Edge Sidebar start automatically on sign-in.
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$StartupDir = [Environment]::GetFolderPath("Startup")
$ShortcutPath = Join-Path $StartupDir "WhatsApp_IQ_Sidebar.lnk"
$StartScript = Join-Path $RepoRoot "start_app.ps1"

$WshShell = New-Object -ComObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath = "powershell.exe"
$Shortcut.Arguments = "-WindowStyle Minimized -ExecutionPolicy Bypass -File `"$StartScript`""
$Shortcut.WorkingDirectory = $RepoRoot
$Shortcut.Description = "WhatsApp IQ Backend + Right-Edge WhatsApp Auto-Snip Sidebar"
$Shortcut.Save()

Write-Host "[WhatsApp IQ] Installed Windows Startup shortcut at:" -ForegroundColor Green
Write-Host "  $ShortcutPath" -ForegroundColor Cyan
Write-Host "To remove later, run: .\uninstall_autostart.ps1" -ForegroundColor Gray
