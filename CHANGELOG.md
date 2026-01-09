# Changelog

## 2026-01-09 - Processor module modularization

- Refactor large `src/core/processor.py` (~1,469 lines) into focused, single-responsibility modules:
  - `src/core/queue.py` – Queue management (ProcessingQueue, ProcessingStage enum, QueueItem dataclass)
    - Thread-safe queue with signal-based progress updates
    - Lazy imports ProcessingWorker to avoid circular dependencies
    - ~260 lines of focused queue logic
  - `src/core/worker.py` – Worker thread orchestration (ProcessingWorker class)
    - Handles video processing pipeline (metadata → transcript → summary/article → screenshots → save)
    - Contains generation helpers (_generate_article, _generate_summary, _identify_key_moments, etc.)
    - ~1,100 lines of worker-specific logic
  - `src/core/processor.py` – Thin compatibility shim
    - Re-exports ProcessingQueue, ProcessingWorker, ProcessingStage, QueueItem
    - Maintains backward compatibility for all existing imports
- Benefits:
  - Improved code organization and maintainability
  - Easier to test individual components (queue vs. worker)
  - Single file focused on one concern instead of 1,469 lines of mixed logic
  - Clear separation: queue management vs. video processing orchestration
- All 10 tests pass with no behavioral changes.

## 2026-01-08 - Modularization and logging enhancements

- Refactor `src/core/export.py` into focused modules for maintainability:
  - `src/core/export_markdown.py` – Markdown and clipboard exporters
  - `src/core/export_obsidian.py` – Obsidian vault exporter
  - `src/core/export_pdf.py` – PDF exporter
  - `src/core/export_helpers.py` – Shared helpers (image validation, string utilities)
  - `src/core/logging_config.py` – Logging configuration helper
- Replace original `src/core/export.py` with a thin compatibility shim that re-exports all classes.
  - Existing imports like `from core.export import ObsidianExporter` continue to work.
- Add global `configure_logging(verbose: bool)` helper:
  - Enables DEBUG-level logging when `verbose=True` (default: INFO).
  - Useful for troubleshooting processing pipeline issues, screenshot extraction, and export operations.
  - Can be integrated into CLI flags or GUI settings for runtime control.
- Example usage: `from core.export import configure_logging; configure_logging(verbose=True)`
- All tests pass; no behavioral changes.

## 2026-01-07 - Image validation enhancements

- Add image validation helper to `src/core/export.py`:
  - Checks file existence, size, and allowed extensions.
  - Optional Pillow-based verification (`img.verify()`), used when Pillow is installed.
  - Falls back to extension/size checks when Pillow is unavailable.
- Integrate validation into:
  - `MarkdownExporter` (thumbnail and section/moment screenshots)
  - `PDFExporter` (embed images only when valid)
  - `ObsidianExporter` (copy only valid images to vault)
- Add warnings/logging for skipped/invalid images to avoid broken references.
- Update tests: `tests/test_image_validation.py` to create valid test PNGs via Pillow when available.

Signed-off-by: Media Flayer Agent
