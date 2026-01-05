@echo off
REM ---------------------------------------
REM run.bat - Run main.py (Update MySQL DB)
REM ---------------------------------------

REM Load environment variables from .env
for /f "usebackq tokens=1,* delims==" %%A in (`findstr /r /v "^#^$" ".env"`) do set %%A=%%B

REM Change to project directory
cd /d %PROJECT_DIR%

REM Activate virtual environment
if exist "%VENV_NAME%\Scripts\activate.bat" (
    call "%VENV_NAME%\Scripts\activate.bat"
) else (
    echo Could not find virtual environment: %VENV_NAME%
    pause
    exit /b 1
)

REM Check MySQL service status
sc query %MYSQL_SERVICE% | find "RUNNING" >nul
if errorlevel 1 (
    echo Starting MySQL...
    net start %MYSQL_SERVICE%
) else (
    echo MySQL is already running
)

REM Run main.py
python main.py

echo Process finished
pause