"""
Example: Using verbose logging in Media-Flayer.

This demonstrates how to enable debug-level logging across the app.
"""

from core.export import configure_logging
from core.export import MarkdownExporter, ObsidianExporter
from core.models import Video
from pathlib import Path

# Enable verbose/debug logging (INFO level is default)
configure_logging(verbose=True)

# Now all loggers in the app will output DEBUG messages
# Example: when exporting, you'll see detailed logs like:
#   DEBUG core.export_obsidian: Copying article screenshot: <name>
#   DEBUG core.export_obsidian: Output file: <path>
#   DEBUG core.export_markdown: Skipping invalid screenshot for section '<title>': <path>

# This is useful for troubleshooting issues like:
# - Screenshot extraction failures (now logged at DEBUG level)
# - File copy operations in Obsidian exporter
# - Image validation checks
# - Transcript grouping and section generation

if __name__ == '__main__':
    print("Verbose logging enabled. All DEBUG-level messages will now be shown.")
    print("\nTo use in your app:")
    print("  from core.export import configure_logging")
    print("  configure_logging(verbose=True)  # Enable debug logging")
    print("\nOr hook it to a command-line flag or GUI setting.")
