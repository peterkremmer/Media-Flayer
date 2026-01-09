"""Queue panel widget for managing video processing queue."""

from typing import Optional

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QFrame,
    QScrollArea,
    QProgressBar,
    QSizePolicy,
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont

from core.processor import ProcessingStage


class QueueItemWidget(QFrame):
    """Widget displaying a single queue item."""

    retry_clicked = Signal(str)  # video_id
    cancel_clicked = Signal(str)  # video_id
    remove_clicked = Signal(str)  # video_id

    def __init__(self, video_id: str, url: str, parent=None):
        super().__init__(parent)
        self.video_id = video_id
        self.url = url
        self._status = ProcessingStage.PENDING
        self._progress = 0.0
        self._message = "Waiting..."
        self._title = video_id  # Will be updated when metadata is fetched
        self._error = None

        self.setObjectName("queueItem")
        self.setStyleSheet("""
            #queueItem {
                background-color: #2d2d2d;
                border: 1px solid #3d3d3d;
                border-radius: 6px;
                padding: 8px;
            }
        """)

        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        # Header row
        header_layout = QHBoxLayout()

        self.title_label = QLabel(self._title)
        self.title_label.setFont(QFont("Segoe UI", 10, QFont.Bold))
        self.title_label.setWordWrap(True)
        header_layout.addWidget(self.title_label, 1)

        self.status_label = QLabel("Pending")
        self.status_label.setStyleSheet("color: #888888;")
        header_layout.addWidget(self.status_label)

        layout.addLayout(header_layout)

        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(6)
        layout.addWidget(self.progress_bar)

        # Message/error row
        self.message_label = QLabel("Waiting...")
        self.message_label.setStyleSheet("color: #888888; font-size: 11px;")
        layout.addWidget(self.message_label)

        # Button row (hidden by default, shown on error or complete)
        self.button_frame = QFrame()
        button_layout = QHBoxLayout(self.button_frame)
        button_layout.setContentsMargins(0, 4, 0, 0)
        button_layout.addStretch()

        self.retry_btn = QPushButton("Retry")
        self.retry_btn.setMinimumWidth(70)
        self.retry_btn.clicked.connect(lambda: self.retry_clicked.emit(self.video_id))
        self.retry_btn.setVisible(False)
        button_layout.addWidget(self.retry_btn)

        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setMinimumWidth(70)
        self.cancel_btn.clicked.connect(lambda: self.cancel_clicked.emit(self.video_id))
        button_layout.addWidget(self.cancel_btn)

        self.remove_btn = QPushButton("Remove")
        self.remove_btn.setMinimumWidth(80)
        self.remove_btn.clicked.connect(lambda: self.remove_clicked.emit(self.video_id))
        self.remove_btn.setVisible(False)
        button_layout.addWidget(self.remove_btn)

        layout.addWidget(self.button_frame)

    def set_title(self, title: str):
        """Set the video title."""
        self._title = title
        self.title_label.setText(title)

    def set_status(self, status: ProcessingStage, progress: float, message: str):
        """Update the status display."""
        self._status = status
        self._progress = progress
        self._message = message

        # Update progress bar
        self.progress_bar.setValue(int(progress * 100))

        # Update status label
        status_text = {
            ProcessingStage.PENDING: "Pending",
            ProcessingStage.FETCHING_METADATA: "Fetching...",
            ProcessingStage.EXTRACTING_TRANSCRIPT: "Transcript...",
            ProcessingStage.SUMMARIZING: "Summarizing...",
            ProcessingStage.IDENTIFYING_MOMENTS: "Key moments...",
            ProcessingStage.EXTRACTING_SCREENSHOTS: "Screenshots...",
            ProcessingStage.ANALYZING_SCREENSHOTS: "Vision AI...",
            ProcessingStage.SAVING: "Saving...",
            ProcessingStage.COMPLETE: "Complete",
            ProcessingStage.ERROR: "Error",
            ProcessingStage.CANCELLED: "Cancelled",
        }.get(status, str(status.value))

        self.status_label.setText(status_text)
        self.message_label.setText(message)

        # Update styling based on status
        if status == ProcessingStage.COMPLETE:
            self.status_label.setStyleSheet("color: #4CAF50;")
            self.progress_bar.setStyleSheet("""
                QProgressBar::chunk { background-color: #4CAF50; }
            """)
            self.cancel_btn.setVisible(False)
            self.remove_btn.setVisible(True)
        elif status == ProcessingStage.ERROR:
            self.status_label.setStyleSheet("color: #f44336;")
            self.progress_bar.setStyleSheet("""
                QProgressBar::chunk { background-color: #f44336; }
            """)
            self.retry_btn.setVisible(True)
            self.cancel_btn.setVisible(False)
            self.remove_btn.setVisible(True)
        elif status == ProcessingStage.CANCELLED:
            self.status_label.setStyleSheet("color: #FF9800;")
            self.cancel_btn.setVisible(False)
            self.remove_btn.setVisible(True)
        else:
            self.status_label.setStyleSheet("color: #888888;")
            self.progress_bar.setStyleSheet("")

    def set_error(self, error: str):
        """Set error message."""
        self._error = error
        self.message_label.setText(f"Error: {error}")
        self.message_label.setStyleSheet("color: #f44336; font-size: 11px;")


class QueuePanel(QWidget):
    """Panel displaying the processing queue."""

    clear_completed = Signal()
    cancel_all = Signal()
    pause_queue = Signal()
    resume_queue = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._items: dict[str, QueueItemWidget] = {}
        self._paused = False

        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # Header
        header_layout = QHBoxLayout()

        title = QLabel("Processing Queue")
        title.setFont(QFont("Segoe UI", 12, QFont.Bold))
        header_layout.addWidget(title)

        self.count_label = QLabel("0 items")
        self.count_label.setStyleSheet("color: #888888;")
        header_layout.addWidget(self.count_label)

        header_layout.addStretch()

        # Control buttons
        self.pause_btn = QPushButton("Pause")
        self.pause_btn.setMinimumWidth(80)
        self.pause_btn.clicked.connect(self._on_pause_clicked)
        header_layout.addWidget(self.pause_btn)

        self.clear_btn = QPushButton("Clear Done")
        self.clear_btn.setMinimumWidth(90)
        self.clear_btn.clicked.connect(self.clear_completed.emit)
        self.clear_btn.setToolTip("Remove completed and failed items from queue")
        header_layout.addWidget(self.clear_btn)

        layout.addLayout(header_layout)

        # Scroll area for queue items
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.scroll_content = QWidget()
        self.scroll_layout = QVBoxLayout(self.scroll_content)
        self.scroll_layout.setAlignment(Qt.AlignTop)
        self.scroll_layout.setSpacing(8)
        self.scroll_layout.setContentsMargins(0, 0, 0, 0)

        # Empty state
        self.empty_label = QLabel("No videos in queue")
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.empty_label.setStyleSheet("color: #666666; padding: 20px;")
        self.scroll_layout.addWidget(self.empty_label)

        self.scroll_area.setWidget(self.scroll_content)
        layout.addWidget(self.scroll_area)

    def _on_pause_clicked(self):
        """Handle pause/resume button click."""
        if self._paused:
            self._paused = False
            self.pause_btn.setText("Pause")
            self.resume_queue.emit()
        else:
            self._paused = True
            self.pause_btn.setText("Resume")
            self.pause_queue.emit()

    def add_item(self, video_id: str, url: str) -> QueueItemWidget:
        """Add an item to the queue display."""
        if video_id in self._items:
            return self._items[video_id]

        # Hide empty label
        self.empty_label.setVisible(False)

        # Create widget
        item_widget = QueueItemWidget(video_id, url)
        item_widget.retry_clicked.connect(self._on_retry)
        item_widget.cancel_clicked.connect(self._on_cancel)
        item_widget.remove_clicked.connect(self._on_remove)

        self._items[video_id] = item_widget
        self.scroll_layout.insertWidget(0, item_widget)  # Add at top

        self._update_count()
        return item_widget

    def update_item(self, video_id: str, status: ProcessingStage, progress: float, message: str):
        """Update an item's status."""
        if video_id in self._items:
            self._items[video_id].set_status(status, progress, message)

    def update_item_title(self, video_id: str, title: str):
        """Update an item's title."""
        if video_id in self._items:
            self._items[video_id].set_title(title)

    def set_item_error(self, video_id: str, error: str):
        """Set an item's error state."""
        if video_id in self._items:
            self._items[video_id].set_error(error)

    def remove_item(self, video_id: str):
        """Remove an item from the queue display."""
        if video_id in self._items:
            widget = self._items.pop(video_id)
            self.scroll_layout.removeWidget(widget)
            widget.deleteLater()

            self._update_count()

            # Show empty label if no items
            if not self._items:
                self.empty_label.setVisible(True)

    def clear_completed_items(self):
        """Remove all completed and error items."""
        to_remove = []
        for video_id, widget in self._items.items():
            if widget._status in (ProcessingStage.COMPLETE, ProcessingStage.ERROR, ProcessingStage.CANCELLED):
                to_remove.append(video_id)

        for video_id in to_remove:
            self.remove_item(video_id)

    def _update_count(self):
        """Update the item count label."""
        count = len(self._items)
        self.count_label.setText(f"{count} item{'s' if count != 1 else ''}")

    def _on_retry(self, video_id: str):
        """Handle retry button click."""
        # This will be connected to the queue's retry method
        pass

    def _on_cancel(self, video_id: str):
        """Handle cancel button click."""
        # This will be connected to the queue's cancel method
        pass

    def _on_remove(self, video_id: str):
        """Handle remove button click."""
        self.remove_item(video_id)
