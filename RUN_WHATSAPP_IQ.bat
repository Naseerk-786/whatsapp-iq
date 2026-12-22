@echo off
title WhatsApp IQ - Launcher
cd /d "%~dp0"
echo Starting WhatsApp IQ (Backend + Web App + WhatsApp Right-Edge Auto-Snip Sidebar)...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_app.ps1"
pause
*