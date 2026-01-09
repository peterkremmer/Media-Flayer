#!/bin/bash
set -e

echo "========================================"
echo "Media Flayer - Setup"
echo "========================================"
echo

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "[ERROR] Python 3 is not installed"
    echo "Please install Python 3.11+ from https://python.org"
    if [[ "$OSTYPE" == "darwin"* ]]; then
        echo "Or install via Homebrew: brew install python@3.11"
    fi
    exit 1
fi

echo "[OK] Python found"
python3 --version

# Check if FFmpeg is installed
if ! command -v ffmpeg &> /dev/null; then
    echo
    echo "[WARNING] FFmpeg is not installed"
    echo "FFmpeg is required for screenshot extraction."
    if [[ "$OSTYPE" == "darwin"* ]]; then
        echo "Install with: brew install ffmpeg"
    else
        echo "Install with: sudo apt-get install ffmpeg (Ubuntu/Debian)"
        echo "Or download from: https://ffmpeg.org/download.html"
    fi
    echo
fi

# Check if Ollama is installed
if ! command -v ollama &> /dev/null; then
    echo
    echo "[WARNING] Ollama is not installed"
    echo "Ollama is required for AI summarization."
    if [[ "$OSTYPE" == "darwin"* ]]; then
        echo "Install with: brew install ollama"
    fi
    echo "Or download from: https://ollama.com/download"
    echo
fi

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo
    echo "Creating virtual environment..."
    python3 -m venv venv
    echo "[OK] Virtual environment created"
fi

# Activate virtual environment and install dependencies
echo
echo "Installing dependencies..."
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# Copy example config if config doesn't exist
if [ ! -f "config/settings.json" ]; then
    echo
    echo "Creating config/settings.json from template..."
    cp config/settings.example.json config/settings.json
    echo "[OK] Configuration file created"
fi

echo
echo "========================================"
echo "Setup Complete!"
echo "========================================"
echo
echo "Next steps:"
echo "1. Make sure Ollama is running: ollama serve"
echo "2. Pull required models:"
echo "   ollama pull llama3.1:8b"
echo "   ollama pull minicpm-v"
echo "3. Run the application: ./run.sh"
echo
