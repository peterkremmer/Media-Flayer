@echo off
echo ========================================
echo Media Flayer - Setup
echo ========================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Please install Python 3.11+ from https://python.org
    echo Or run: winget install Python.Python.3.11
    pause
    exit /b 1
)

echo [OK] Python found
python --version

REM Check if FFmpeg is installed
ffmpeg -version >nul 2>&1
if errorlevel 1 (
    echo.
    echo [WARNING] FFmpeg is not installed or not in PATH.
    echo FFmpeg is required for screenshot extraction.
    echo Install with: winget install Gyan.FFmpeg
    echo Or download from: https://ffmpeg.org/download.html
    echo.
)

REM Check if Ollama is installed
ollama --version >nul 2>&1
if errorlevel 1 (
    echo.
    echo [WARNING] Ollama is not installed or not in PATH.
    echo Ollama is required for AI summarization.
    echo Install with: winget install Ollama.Ollama
    echo Or download from: https://ollama.com/download
    echo.
)

REM Create virtual environment if it doesn't exist
if not exist "venv" (
    echo.
    echo Creating virtual environment...
    python -m venv venv
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment
        pause
        exit /b 1
    )
    echo [OK] Virtual environment created
)

REM Activate virtual environment and install dependencies
echo.
echo Installing dependencies...
call venv\Scripts\activate.bat
pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Failed to install dependencies
    pause
    exit /b 1
)

REM Copy example config if config doesn't exist
if not exist "config\settings.json" (
    echo.
    echo Creating config\settings.json from template...
    copy config\settings.example.json config\settings.json
    if errorlevel 1 (
        echo [ERROR] Failed to create configuration file
        pause
        exit /b 1
    )
    echo [OK] Configuration file created
)

echo.
echo ========================================
echo Setup Complete!
echo ========================================
echo.
echo Next steps:
echo 1. Make sure Ollama is running: ollama serve
echo 2. Pull required models:
echo    ollama pull llama3.1:8b        (text summarization)
echo    ollama pull minicpm-v           (vision/screenshot analysis)
echo    ollama pull whisper             (audio transcription - for podcasts/audio files)
echo 3. Run the application: run.bat
echo.
echo For audio/podcast support, the Whisper model is optional but recommended.
echo If not installed, only YouTube video summarization will work.
echo.
pause
