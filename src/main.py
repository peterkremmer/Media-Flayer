"""Media Flayer - Main entry point."""

import sys
import logging
import argparse
from pathlib import Path
from datetime import datetime

# Add src to path for imports BEFORE any local imports
src_dir = Path(__file__).parent
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

from gui.main_window import MainWindow


def setup_logging(data_dir: Path, verbose: bool = False) -> None:
    """Configure logging for the application.
    
    Args:
        data_dir: Directory for log files
        verbose: If True, enable DEBUG-level logging; else INFO level
    """
    logs_dir = data_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)

    # Create log file with date
    log_file = logs_dir / f"media_flayer_{datetime.now().strftime('%Y%m%d')}.log"

    # Configure root logger
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )

    # Reduce noise from third-party libraries
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("requests").setLevel(logging.WARNING)

    logging.info(f"Logging initialized. Log file: {log_file}")
    if verbose:
        logging.debug("VERBOSE MODE ENABLED - Debug-level logging active")



def get_app_dirs() -> tuple[Path, Path]:
    """Get the config and data directories."""
    # Use app directory for portable installation
    app_dir = Path(__file__).parent.parent

    config_dir = app_dir / "config"
    data_dir = app_dir / "data"

    # Create directories if they don't exist
    config_dir.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "videos").mkdir(exist_ok=True)

    return config_dir, data_dir


def main():
    """Main application entry point."""
    # Parse command-line arguments
    parser = argparse.ArgumentParser(
        description="Media Flayer - YouTube video processor with AI summarization"
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose (DEBUG-level) logging for troubleshooting"
    )
    args = parser.parse_args()

    # Enable high DPI scaling
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("Media Flayer")
    app.setOrganizationName("Media Flayer")

    # Get directories
    config_dir, data_dir = get_app_dirs()

    # Setup logging with verbose flag
    setup_logging(data_dir, verbose=args.verbose)

    # Create and show main window
    window = MainWindow(config_dir=config_dir, data_dir=data_dir)
    window.show()

    sys.exit(app.exec())



if __name__ == "__main__":
    main()
