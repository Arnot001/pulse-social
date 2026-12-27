@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" pulse_social_launcher.py
) else (
    py pulse_social_launcher.py
)
pause
