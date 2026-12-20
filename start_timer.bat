@echo off
chcp 65001 >nul
set "DIR=%~dp0"

rem Prefer the windowed Python launcher (pythonw / pyw) so no console window appears.
where pythonw >nul 2>&1
if %errorlevel%==0 (
    start "" pythonw "%DIR%timer.pyw"
    exit /b 0
)

where pyw >nul 2>&1
if %errorlevel%==0 (
    start "" pyw "%DIR%timer.pyw"
    exit /b 0
)

where python >nul 2>&1
if %errorlevel%==0 (
    start "" python "%DIR%timer.pyw"
    exit /b 0
)

where py >nul 2>&1
if %errorlevel%==0 (
    start "" py "%DIR%timer.pyw"
    exit /b 0
)

echo Python not found in PATH. Please install Python 3.10+ from https://www.python.org/downloads/
echo Python не найден в PATH. Установите Python 3.10+ с https://www.python.org/downloads/
pause
exit /b 1
