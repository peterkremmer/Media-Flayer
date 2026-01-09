"""Video card widget for displaying video summaries with key moments."""

import webbrowser
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QFrame,
    QScrollArea,
    QSizePolicy,
    QApplication,
    QMenu,
    QToolButton,
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QPixmap, QFont, QCursor, QAction

from core.models import Video, KeyMoment


class KeyMomentWidget(QFrame):
    """Widget displaying a single key moment with screenshot."""

    copy_clicked = Signal(str)  # Emits the text to copy
    play_clicked = Signal(str)  # Emits the YouTube URL with timestamp

    def __init__(self, moment: KeyMoment, video: Video, parent=None):
        super().__init__(parent)
        self.moment = moment
        self.video = video

        self.setObjectName("keyMomentCard")
        self.setStyleSheet("""
            #keyMomentCard {
                background-color: #252525;
                border: 1px solid #3d3d3d;
                border-radius: 6px;
                padding: 8px;
            }
            #keyMomentCard:hover {
                border-color: #555555;
            }
        """)

        self._setup_ui()

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(12)

        # Screenshot thumbnail (if available)
        if self.moment.screenshot_path and Path(self.moment.screenshot_path).exists():
            thumb_label = QLabel()
            pixmap = QPixmap(self.moment.screenshot_path)
            scaled = pixmap.scaled(
                QSize(160, 90),
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation,
            )
            thumb_label.setPixmap(scaled)
            thumb_label.setFixedSize(160, 90)
            thumb_label.setStyleSheet("border: 1px solid #3d3d3d; border-radius: 4px;")
            layout.addWidget(thumb_label)
        else:
            # Placeholder
            placeholder = QLabel("No Screenshot")
            placeholder.setFixedSize(160, 90)
            placeholder.setAlignment(Qt.AlignCenter)
            placeholder.setStyleSheet("""
                background-color: #1e1e1e;
                border: 1px solid #3d3d3d;
                border-radius: 4px;
                color: #666666;
            """)
            layout.addWidget(placeholder)

        # Content section
        content_layout = QVBoxLayout()
        content_layout.setSpacing(4)

        # Timestamp and title
        header_layout = QHBoxLayout()

        timestamp_btn = QPushButton(f"[{self.moment.timestamp_str}]")
        timestamp_btn.setStyleSheet("""
            QPushButton {
                background-color: #0078d4;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 4px 8px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #1084d8;
            }
        """)
        timestamp_btn.setCursor(QCursor(Qt.PointingHandCursor))
        timestamp_btn.clicked.connect(self._on_play)
        header_layout.addWidget(timestamp_btn)

        title_label = QLabel(self.moment.title)
        title_label.setFont(QFont("Segoe UI", 11, QFont.Bold))
        title_label.setWordWrap(True)
        header_layout.addWidget(title_label, 1)

        content_layout.addLayout(header_layout)

        # Description (from vision analysis or original)
        description = self.moment.vision_description or self.moment.description
        if description:
            desc_label = QLabel(description)
            desc_label.setWordWrap(True)
            desc_label.setStyleSheet("color: #b0b0b0;")
            # Limit height for long descriptions
            desc_label.setMaximumHeight(60)
            content_layout.addWidget(desc_label)

        # Importance note
        if self.moment.importance and not self.moment.vision_description:
            importance_label = QLabel(f"Importance: {self.moment.importance}")
            importance_label.setStyleSheet("color: #888888; font-style: italic;")
            content_layout.addWidget(importance_label)

        content_layout.addStretch()

        # Action buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        copy_btn = QPushButton("Copy")
        copy_btn.setFixedWidth(70)
        copy_btn.clicked.connect(self._on_copy)
        button_layout.addWidget(copy_btn)

        play_btn = QPushButton("Play")
        play_btn.setFixedWidth(70)
        play_btn.clicked.connect(self._on_play)
        button_layout.addWidget(play_btn)

        content_layout.addLayout(button_layout)

        layout.addLayout(content_layout, 1)

    def _on_copy(self):
        """Copy moment info to clipboard."""
        text = f"[{self.moment.timestamp_str}] {self.moment.title}"
        if self.moment.vision_description:
            text += f"\n{self.moment.vision_description}"
        elif self.moment.description:
            text += f"\n{self.moment.description}"

        # Add YouTube link
        url = self.video.get_youtube_url_at_time(self.moment.timestamp)
        text += f"\n{url}"

        self.copy_clicked.emit(text)

    def _on_play(self):
        """Open video at this timestamp."""
        url = self.video.get_youtube_url_at_time(self.moment.timestamp)
        self.play_clicked.emit(url)


class VideoCard(QFrame):
    """Widget displaying a video summary with expandable key moments."""

    selected = Signal(object)  # Emits Video object when clicked
    copy_markdown = Signal(object)  # Emits Video object for markdown copy
    delete_requested = Signal(object)  # Emits Video object for deletion
    reprocess_requested = Signal(object)  # Emits Video object for reprocessing

    def __init__(self, video: Video, parent=None):
        super().__init__(parent)
        self.video = video
        self._expanded = False

        self.setObjectName("videoCard")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)

        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        # Header section
        header_layout = QHBoxLayout()

        # Thumbnail (if available)
        if self.video.thumbnail_url:
            # TODO: Load thumbnail asynchronously
            pass

        # Title and info
        info_layout = QVBoxLayout()

        self.title_label = QLabel(self.video.title)
        self.title_label.setFont(QFont("Segoe UI", 12, QFont.Bold))
        self.title_label.setWordWrap(True)
        info_layout.addWidget(self.title_label)

        self.channel_label = QLabel(f"{self.video.channel} - {self.video.duration_str}")
        self.channel_label.setStyleSheet("color: #888888;")
        info_layout.addWidget(self.channel_label)

        header_layout.addLayout(info_layout, 1)

        layout.addLayout(header_layout)

        # Summary
        if self.video.summary:
            # Handle case where brief might be dict instead of str (LLM output variance)
            brief_text = self.video.summary.brief
            if isinstance(brief_text, dict):
                brief_text = brief_text.get("summary", brief_text.get("text", str(brief_text)))
            summary_label = QLabel(str(brief_text) if brief_text else "")
            summary_label.setWordWrap(True)
            summary_label.setStyleSheet("color: #d0d0d0; margin-top: 4px;")
            layout.addWidget(summary_label)

            # Key points preview
            if self.video.summary.key_points:
                # Handle case where key_points items might be dicts
                key_points = []
                for kp in self.video.summary.key_points[:3]:
                    if isinstance(kp, dict):
                        key_points.append(kp.get("point", kp.get("text", str(kp))))
                    else:
                        key_points.append(str(kp))
                points_preview = " - ".join(key_points)
                if len(self.video.summary.key_points) > 3:
                    points_preview += "..."
                points_label = QLabel(points_preview)
                points_label.setStyleSheet("color: #888888; font-size: 11px;")
                points_label.setWordWrap(True)
                layout.addWidget(points_label)

        # Key moments section (expandable)
        if self.video.summary and self.video.summary.key_moments:
            moments_count = len(self.video.summary.key_moments)

            self.expand_btn = QPushButton(f"Key Moments ({moments_count})")
            self.expand_btn.setStyleSheet("""
                QPushButton {
                    background-color: transparent;
                    border: 1px solid #3d3d3d;
                    border-radius: 4px;
                    padding: 6px 12px;
                    text-align: left;
                }
                QPushButton:hover {
                    border-color: #555555;
                }
            """)
            self.expand_btn.clicked.connect(self._toggle_expand)
            layout.addWidget(self.expand_btn)

            # Key moments container (hidden by default)
            self.moments_container = QWidget()
            self.moments_container.setVisible(False)
            moments_layout = QVBoxLayout(self.moments_container)
            moments_layout.setContentsMargins(0, 8, 0, 0)
            moments_layout.setSpacing(8)

            for moment in self.video.summary.key_moments:
                moment_widget = KeyMomentWidget(moment, self.video)
                moment_widget.copy_clicked.connect(self._on_copy_moment)
                moment_widget.play_clicked.connect(self._on_play_moment)
                moments_layout.addWidget(moment_widget)

            layout.addWidget(self.moments_container)

        # Action buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        open_btn = QPushButton("Open Video")
        open_btn.clicked.connect(self._on_open_video)
        button_layout.addWidget(open_btn)

        copy_btn = QPushButton("Copy Markdown")
        copy_btn.clicked.connect(self._on_copy_markdown)
        button_layout.addWidget(copy_btn)

        # Overflow menu button
        self.menu_btn = QToolButton()
        self.menu_btn.setText("...")
        self.menu_btn.setToolTip("More options")
        self.menu_btn.setPopupMode(QToolButton.InstantPopup)
        self.menu_btn.setStyleSheet("""
            QToolButton {
                background-color: #3d3d3d;
                border: 1px solid #555555;
                border-radius: 4px;
                padding: 6px 12px;
                font-weight: bold;
            }
            QToolButton:hover {
                background-color: #4d4d4d;
            }
            QToolButton::menu-indicator {
                image: none;
            }
        """)

        overflow_menu = QMenu(self)
        reprocess_action = overflow_menu.addAction("Reprocess")
        reprocess_action.setToolTip("Re-summarize this video")
        reprocess_action.triggered.connect(self._on_reprocess)

        overflow_menu.addSeparator()

        delete_action = overflow_menu.addAction("Delete")
        delete_action.setToolTip("Remove this video and its data")
        delete_action.triggered.connect(self._on_delete)

        self.menu_btn.setMenu(overflow_menu)
        button_layout.addWidget(self.menu_btn)

        layout.addLayout(button_layout)

    def _toggle_expand(self):
        """Toggle key moments visibility."""
        self._expanded = not self._expanded
        self.moments_container.setVisible(self._expanded)

        moments_count = len(self.video.summary.key_moments)
        if self._expanded:
            self.expand_btn.setText(f"Key Moments ({moments_count})")
        else:
            self.expand_btn.setText(f"Key Moments ({moments_count})")

    def _on_open_video(self):
        """Open the video in browser."""
        webbrowser.open(self.video.youtube_url)

    def _on_copy_markdown(self):
        """Emit signal to copy markdown."""
        self.copy_markdown.emit(self.video)

    def _on_copy_moment(self, text: str):
        """Copy moment text to clipboard."""
        clipboard = QApplication.clipboard()
        clipboard.setText(text)

    def _on_play_moment(self, url: str):
        """Open video at specific moment."""
        webbrowser.open(url)

    def _on_reprocess(self):
        """Request reprocessing of this video."""
        self.reprocess_requested.emit(self.video)

    def _on_delete(self):
        """Request deletion of this video."""
        self.delete_requested.emit(self.video)

    def _show_context_menu(self, pos):
        """Show right-click context menu."""
        menu = QMenu(self)

        open_action = menu.addAction("Open Video")
        open_action.triggered.connect(self._on_open_video)

        copy_action = menu.addAction("Copy Markdown")
        copy_action.triggered.connect(self._on_copy_markdown)

        menu.addSeparator()

        reprocess_action = menu.addAction("Reprocess")
        reprocess_action.triggered.connect(self._on_reprocess)

        menu.addSeparator()

        delete_action = menu.addAction("Delete")
        delete_action.triggered.connect(self._on_delete)

        menu.exec_(self.mapToGlobal(pos))

    def mousePressEvent(self, event):
        """Handle click to select video."""
        if event.button() == Qt.LeftButton:
            self.selected.emit(self.video)
        super().mousePressEvent(event)
