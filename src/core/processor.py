"""Video processing pipeline with queue management.

This module provides backward compatibility by re-exporting the modularized
processing components from their new locations:
- ProcessingQueue: core.queue.ProcessingQueue
- ProcessingWorker: core.worker.ProcessingWorker
- ProcessingStage: core.queue.ProcessingStage
- QueueItem: core.queue.QueueItem
"""

from core.queue import ProcessingQueue, ProcessingStage, QueueItem
from core.worker import ProcessingWorker

__all__ = ["ProcessingQueue", "ProcessingWorker", "ProcessingStage", "QueueItem"]
