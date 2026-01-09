@echo off
echo Starting Media Flayer...
echo.
if "%1"=="/h" (
    echo Usage: run.bat [OPTIONS]
    echo.
    echo Options:
    echo   -v, --verbose  Enable verbose DEBUG-level logging for troubleshooting
    echo   -h, --help     Show this help message
    echo.
    echo Examples:
    echo   run.bat
    echo   run.bat --verbose
    exit /b 0
)

REM Activate virtual environment
if exist "venv\Scripts\activate.bat" (
    call venv\Scripts\activate.bat
) else (
    echo [ERROR] Virtual environment not found. Please run setup.bat first.
    pause
    exit /b 1
)

REM Run the application, passing all arguments (e.g., --verbose)
python src/main.py %*

REM Keep window open if there was an error
if errorlevel 1 (
    echo.
    echo [ERROR] Application exited with an error.
    pause
)
