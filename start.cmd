@echo off
setlocal
cd /d "%~dp0" || exit /b 1
where py.exe >nul 2>&1
if errorlevel 1 (
    echo Python 3.10 64-bit with the Windows Python launcher is required.
    echo https://www.python.org/downloads/
    pause
    exit /b 1
)
py -3.10 -c "import struct; assert struct.calcsize('P') == 8" >nul 2>&1
if errorlevel 1 (
    echo Install 64-bit Python 3.10 and enable the Windows Python launcher.
    pause
    exit /b 1
)
set "PYTHONIOENCODING=utf-8"
py -3.10 -u "%~dp0bootstrap.py" %*
set "STATUS=%ERRORLEVEL%"
if not "%STATUS%"=="0" pause
exit /b %STATUS%
