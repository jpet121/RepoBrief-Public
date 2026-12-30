@echo off
setlocal DisableDelayedExpansion
pushd "%~dp0" || exit /b 2
python -I -B -c "import sys;sys.exit(sys.version_info < (3,10))" >nul 2>&1
if not errorlevel 1 goto python
py -3 -I -B -c "import sys;sys.exit(sys.version_info < (3,10))" >nul 2>&1
if not errorlevel 1 goto launcher
echo RepoBrief needs Python 3.10 or newer.
echo Install Python from python.org, enable Add Python to PATH and reopen Run.cmd.
set "result=2"
goto finish
:python
python -I -B -X utf8 guided.py
goto ended
:launcher
py -3 -I -B -X utf8 guided.py
:ended
set "result=%errorlevel%"
:finish
popd
pause
exit /b %result%
