@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if errorlevel 1 goto try_python
py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul
if not errorlevel 1 goto use_py

:try_python
where python >nul 2>nul
if errorlevel 1 goto missing_python
python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul
if not errorlevel 1 goto use_python

:missing_python
echo Unity Asset Doctor requires Python 3.10 or newer on PATH.
exit /b 2

:use_py
if "%~1"=="" (
  py -3 -m unity_asset_doctor --demo
) else (
  py -3 -m unity_asset_doctor --ui %*
)
exit /b %errorlevel%

:use_python
if "%~1"=="" (
  python -m unity_asset_doctor --demo
) else (
  python -m unity_asset_doctor --ui %*
)
exit /b %errorlevel%
