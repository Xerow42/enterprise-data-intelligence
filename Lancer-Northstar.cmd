@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    python -c "import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) else 1)"
    if errorlevel 1 (
        echo Python 3.12 doit etre disponible via la commande python.
        goto :failed
    )
    python -m venv .venv
    if errorlevel 1 goto :failed
)
".venv\Scripts\python.exe" -m scripts.start_dashboard %*
if errorlevel 1 goto :failed
exit /b 0

:failed
echo Le lancement a echoue. Le message ci-dessus indique l'etape concernee.
pause
exit /b 1
