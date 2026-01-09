#!/usr/bin/env python3
"""Cross-platform launcher for Media-Flayer."""
import sys
import subprocess
from pathlib import Path

def main():
    """Launch Media-Flayer with proper environment."""
    project_root = Path(__file__).parent

    # Check if venv exists
    venv_python = project_root / "venv" / "bin" / "python"
    if not venv_python.exists():
        venv_python = project_root / "venv" / "Scripts" / "python.exe"

    if not venv_python.exists():
        print("[ERROR] Virtual environment not found.")
        print("Please run setup first:")
        print("  Windows: setup.bat")
        print("  Mac/Linux: ./setup.sh")
        sys.exit(1)

    # Launch the application
    main_script = project_root / "src" / "main.py"
    subprocess.run([str(venv_python), str(main_script)] + sys.argv[1:])

if __name__ == "__main__":
    main()
