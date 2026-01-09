#!/bin/bash

echo "Starting Media Flayer..."
echo

# Show help if requested
if [ "$1" = "-h" ] || [ "$1" = "--help" ]; then
    echo "Usage: ./run.sh [OPTIONS]"
    echo
    echo "Options:"
    echo "  -v, --verbose  Enable verbose DEBUG-level logging for troubleshooting"
    echo "  -h, --help     Show this help message"
    echo
    echo "Examples:"
    echo "  ./run.sh"
    echo "  ./run.sh --verbose"
    exit 0
fi

# Activate virtual environment
if [ -f "venv/bin/activate" ]; then
    source venv/bin/activate
else
    echo "[ERROR] Virtual environment not found. Please run ./setup.sh first."
    exit 1
fi

# Run the application, passing all arguments
python src/main.py "$@"

# Exit with the same code as the Python script
exit $?
