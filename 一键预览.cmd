@echo off
setlocal DisableDelayedExpansion
chcp 65001 >nul
cd /d "%~dp0"
if not exist "work" mkdir "work"
set "TEMP=%~dp0work"
set "TMP=%~dp0work"
set "PYTHONPATH="
set "RUNTIME="
set "PY=python.exe"
if exist "%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\selected-framework" set /p RUNTIME=<"%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\selected-framework"
if exist "%RUNTIME%\dependencies\python\python.exe" set "PY=%RUNTIME%\dependencies\python\python.exe"
"%PY%" -X utf8 -B "%~dp0launch.py" %*
if errorlevel 1 (
  echo 启动失败，请查看上方提示。
  pause
  exit /b 1
)

