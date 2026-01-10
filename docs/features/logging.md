# Verbose Logging Quick Start

## Problem You're Solving
When processing videos, you may encounter issues like:
- Screenshots not being extracted
- Export failures
- Unexpected behavior in the processing pipeline

Verbose logging helps you see exactly what's happening at each step.

## How to Enable

### Option 1: Command Line (Recommended for debugging)
```bash
# From Media-Flayer directory
run.bat --verbose

# Or directly with Python
python src/main.py --verbose
```

### Option 2: Programmatically (In your code)
```python
from core.export import configure_logging
import logging

# Call this early in your app startup
configure_logging(verbose=True)

# Now all logger calls will output at DEBUG level
logger = logging.getLogger(__name__)
logger.debug("This debug message will now appear")
```

## What You'll See

When verbose mode is enabled, you get DEBUG-level messages like:

```
2026-01-08 15:30:45 [DEBUG] core.processor: [video_id] Article generated: <headline>
2026-01-08 15:30:46 [DEBUG] core.export_obsidian: Output file: C:\Users\...\vault\file.md
2026-01-08 15:30:46 [DEBUG] core.export_obsidian: Copied article screenshot: video_id_article_000_00012.jpg
2026-01-08 15:30:47 [DEBUG] core.export_helpers: Image validation passed for: /path/to/image.jpg
```

## Logs Location

All logs are saved to: `data/logs/media_flayer_YYYYMMDD.log`

Find today's log file and search for ERROR, WARNING, or DEBUG entries.

## Troubleshooting with Verbose Logs

### Issue: "Screenshot extraction failing"
**Look for:**
```
[DEBUG] core.processor: Failed to extract screenshot at 12.5s: ...
```
Check if `ffmpeg` and `yt-dlp` are installed and in your PATH.

### Issue: "Images not showing in exports"
**Look for:**
```
[DEBUG] core.export_obsidian: Skipping invalid section screenshot: /path/to/file.jpg
```
Check if the file path exists and is a valid image format.

### Issue: "Obsidian export not showing article"
**Look for:**
```
[DEBUG] core.export_obsidian: Output file: ...
[DEBUG] core.export_markdown: Article content being rendered
```
If "Article content" appears, the article was found. If not, check metadata.json.

## Disabling Verbose Mode

Just run normally without the `--verbose` flag:
```bash
run.bat
```

Logs will be at INFO level (only warnings and errors).

## Next Steps

1. Reproduce your issue with `--verbose` enabled
2. Check the log file at `data/logs/media_flayer_YYYYMMDD.log`
3. Search for ERROR or WARNING entries first
4. Include relevant log snippets when reporting issues
