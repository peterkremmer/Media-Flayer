"""Processing queue management for video pipeline."""

import logging
from typing import Optional
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from PySide6.QtCore import QObject, Signal, QMutex, QMutexLocker

from core.models import Video, ProcessingStatus
from core.prompt_provider import PromptProvider
from llm.ollama_client import OllamaClient

logger = logging.getLogger(__name__)


class ProcessingStage(Enum):
    """Processing stages for a video."""
    PENDING = "pending"
    FETCHING_METADATA = "fetching_metadata"
    EXTRACTING_TRANSCRIPT = "extracting_transcript"
    SUMMARIZING = "summarizing"
    GROUPING_TRANSCRIPT = "grouping_transcript"
    IDENTIFYING_MOMENTS = "identifying_moments"
    EXTRACTING_SCREENSHOTS = "extracting_screenshots"
    ANALYZING_SCREENSHOTS = "analyzing_screenshots"
    SAVING = "saving"
    COMPLETE = "complete"
    ERROR = "error"
    CANCELLED = "cancelled"


@dataclass
class QueueItem:
    """An item in the processing queue."""
    url: str
    video_id: str
    priority: int = 0
    retry_count: int = 0
    max_retries: int = 3
    status: ProcessingStage = ProcessingStage.PENDING
    error_message: Optional[str] = None
    video: Optional[Video] = None
    added_at: datetime = field(default_factory=datetime.now)

    def can_retry(self) -> bool:
        return self.retry_count < self.max_retries


class ProcessingQueue(QObject):
    """Manages a queue of videos to process."""

    # Signals
    queue_updated = Signal()
    item_started = Signal(str)
    item_title = Signal(str, str)
    item_progress = Signal(str, ProcessingStage, float, str)
    item_completed = Signal(str, Video)
    item_failed = Signal(str, str)
    queue_finished = Signal()

    def __init__(
        self,
        llm_client: OllamaClient,
        prompts: dict,
        data_dir: Path,
        max_concurrent: int = 1,
        settings: dict = None,
    ):
        super().__init__()
        self.llm_client = llm_client
        self.prompts = prompts
        self.data_dir = data_dir
        self.max_concurrent = max_concurrent
        self.settings = settings or {}

        self._queue: list[QueueItem] = []
        self._active_workers: dict[str, "ProcessingWorker"] = {}  # type: ignore
        self._mutex = QMutex()
        self._paused = False

        # YouTube cookie settings
        yt_settings = self.settings.get("youtube", {})
        self.cookies_from_browser = yt_settings.get("cookies_from_browser", "") or None
        self.cookies_file = yt_settings.get("cookies_file", "") or None

        # Processing settings
        proc_settings = self.settings.get("processing", {})
        self.detail_level = proc_settings.get("detail_level", "standard")
        self.output_mode = proc_settings.get("output_mode", "article")
        self.enable_screenshots = proc_settings.get("enable_screenshots", True)
        self.enable_vision = proc_settings.get("enable_vision_analysis", False)
        self.enable_key_moments = proc_settings.get("enable_key_moments", False)

        # Create PromptProvider with Fabric support
        self.prompt_provider = PromptProvider.from_settings(prompts, self.settings)

    def add(self, url: str, video_id: str, priority: int = 0, force: bool = False) -> bool:
        """Add a video to the queue."""
        with QMutexLocker(self._mutex):
            if not force:
                for item in self._queue:
                    if item.video_id == video_id:
                        return False

            if video_id in self._active_workers:
                return False

            item = QueueItem(url=url, video_id=video_id, priority=priority)
            self._queue.append(item)
            self._queue.sort(key=lambda x: (-x.priority, x.added_at))

        self.queue_updated.emit()
        self._process_next()
        return True

    def add_multiple(self, items: list[tuple[str, str]]) -> int:
        """Add multiple videos. Returns count of actually added items."""
        added = 0
        for url, video_id in items:
            if self.add(url, video_id):
                added += 1
        return added

    def remove(self, video_id: str) -> bool:
        """Remove a video from the queue (if not yet processing)."""
        with QMutexLocker(self._mutex):
            for i, item in enumerate(self._queue):
                if item.video_id == video_id and item.status == ProcessingStage.PENDING:
                    self._queue.pop(i)
                    self.queue_updated.emit()
                    return True
        return False

    def cancel(self, video_id: str) -> bool:
        """Cancel processing of a video."""
        with QMutexLocker(self._mutex):
            if video_id in self._active_workers:
                self._active_workers[video_id].cancel()
                return True
            return self.remove(video_id)

    def cancel_all(self):
        """Cancel all processing."""
        with QMutexLocker(self._mutex):
            for worker in self._active_workers.values():
                worker.cancel()
            self._queue.clear()

        self.queue_updated.emit()

    def pause(self):
        """Pause processing (current items continue, no new items start)."""
        self._paused = True

    def resume(self):
        """Resume processing."""
        self._paused = False
        self._process_next()

    def retry(self, video_id: str) -> bool:
        """Retry a failed video."""
        with QMutexLocker(self._mutex):
            for item in self._queue:
                if item.video_id == video_id and item.status == ProcessingStage.ERROR:
                    if item.can_retry():
                        item.retry_count += 1
                        item.status = ProcessingStage.PENDING
                        item.error_message = None
                        self.queue_updated.emit()
                        self._process_next()
                        return True
        return False

    def get_queue_status(self) -> list[dict]:
        """Get status of all items in queue."""
        with QMutexLocker(self._mutex):
            result = []
            for item in self._queue:
                result.append({
                    "video_id": item.video_id,
                    "url": item.url,
                    "status": item.status.value,
                    "error": item.error_message,
                    "retry_count": item.retry_count,
                })
            return result

    def _process_next(self):
        """Start processing the next item in queue (called internally)."""
        if self._paused:
            return

        with QMutexLocker(self._mutex):
            if len(self._active_workers) >= self.max_concurrent:
                return

            next_item = None
            for item in self._queue:
                if item.status == ProcessingStage.PENDING:
                    next_item = item
                    break

            if not next_item:
                if not self._active_workers:
                    self.queue_finished.emit()
                return

            next_item.status = ProcessingStage.FETCHING_METADATA
            
            # Import here to avoid circular dependency
            from core.worker import ProcessingWorker

            worker = ProcessingWorker(
                queue_item=next_item,
                llm_client=self.llm_client,
                prompt_provider=self.prompt_provider,
                data_dir=self.data_dir,
                enable_screenshots=self.enable_screenshots,
                enable_vision=self.enable_vision,
                enable_key_moments=self.enable_key_moments,
                output_mode=self.output_mode,
                cookies_from_browser=self.cookies_from_browser,
                cookies_file=self.cookies_file,
                detail_level=self.detail_level,
                settings=self.settings,
            )

            worker.progress.connect(self._on_worker_progress)
            worker.title_fetched.connect(self._on_worker_title)
            worker.completed.connect(self._on_worker_completed)
            worker.error.connect(self._on_worker_error)
            worker.finished.connect(lambda: self._on_worker_finished(next_item.video_id))

            self._active_workers[next_item.video_id] = worker
            self.item_started.emit(next_item.video_id)
            worker.start()

    def _on_worker_title(self, video_id: str, title: str):
        """Handle worker title fetch."""
        self.item_title.emit(video_id, title)

    def _on_worker_progress(self, video_id: str, stage: ProcessingStage, progress: float, message: str):
        """Handle worker progress update."""
        with QMutexLocker(self._mutex):
            for item in self._queue:
                if item.video_id == video_id:
                    item.status = stage
                    break

        self.item_progress.emit(video_id, stage, progress, message)
        self.queue_updated.emit()

    def _on_worker_completed(self, video_id: str, video: Video):
        """Handle worker completion."""
        with QMutexLocker(self._mutex):
            for item in self._queue:
                if item.video_id == video_id:
                    item.status = ProcessingStage.COMPLETE
                    item.video = video
                    break

        self.item_completed.emit(video_id, video)
        self.queue_updated.emit()

    def _on_worker_error(self, video_id: str, error: str):
        """Handle worker error."""
        with QMutexLocker(self._mutex):
            for item in self._queue:
                if item.video_id == video_id:
                    item.status = ProcessingStage.ERROR
                    item.error_message = error
                    break

        self.item_failed.emit(video_id, error)
        self.queue_updated.emit()

    def _on_worker_finished(self, video_id: str):
        """Handle worker thread finished."""
        with QMutexLocker(self._mutex):
            if video_id in self._active_workers:
                del self._active_workers[video_id]

        self._process_next()
