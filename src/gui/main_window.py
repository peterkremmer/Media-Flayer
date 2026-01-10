"""Main application window for Media Flayer."""

import json
import logging
import webbrowser
from pathlib import Path
from typing import Optional
from datetime import datetime

from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QLineEdit,
    QTextEdit,
    QScrollArea,
    QFrame,
    QProgressBar,
    QStatusBar,
    QMessageBox,
    QApplication,
    QSplitter,
    QTabWidget,
    QComboBox,
    QFileDialog,
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont

from gui.styles import get_theme
from gui.video_card import VideoCard
from gui.queue_panel import QueuePanel
from core.transcript import TranscriptExtractor
from core.models import Video, Summary, KeyMoment, MediaType, SourceType
from core.processor import ProcessingQueue, ProcessingStage
from core.search import VideoDatabase
from core.export import MarkdownExporter, PDFExporter, ObsidianExporter, OneNoteExporter
from llm.ollama_client import OllamaClient
from utils.youtube import YouTubeURL, URLParser
from utils.clipboard import ClipboardManager
from utils.media_utils import is_audio_file, generate_audio_id, get_audio_duration

logger = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    """Main application window."""

    def __init__(self, config_dir: Path, data_dir: Path):
        super().__init__()

        self.config_dir = config_dir
        self.data_dir = data_dir
        self.settings = self._load_settings()
        self.prompts = self._load_prompts()

        self.llm_client: Optional[OllamaClient] = None
        self.processing_queue: Optional[ProcessingQueue] = None
        self.videos: list[Video] = []
        self._current_display_video: Optional[Video] = None

        # Initialize database
        self.db = VideoDatabase(data_dir / "database.db", data_dir=data_dir)

        self._setup_ui()
        self._setup_llm()
        self._setup_queue()
        self._apply_theme()
        self._load_existing_videos()

    def _load_settings(self) -> dict:
        """Load settings from user's home directory."""
        from config_manager import ConfigManager
        return ConfigManager.load_settings()

    def _save_settings(self):
        """Save settings to user's home directory."""
        from config_manager import ConfigManager
        ConfigManager.save_settings(self.settings)

    def _load_prompts(self) -> dict:
        """Load prompts from config file."""
        prompts_file = self.config_dir / "prompts.json"
        if prompts_file.exists():
            with open(prompts_file, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def _setup_llm(self):
        """Initialize LLM client."""
        try:
            ollama_settings = self.settings.get("llm", {}).get("ollama", {})
            self.llm_client = OllamaClient(
                model=ollama_settings.get("text_model", "llama3.1:8b"),
                vision_model=ollama_settings.get("vision_model", "minicpm-v"),
                base_url=ollama_settings.get("base_url"),
                context_length=ollama_settings.get("context_length", 32768),
                max_tokens=ollama_settings.get("max_tokens", 4096),
            )

            if not self.llm_client.is_available():
                self.statusBar().showMessage(
                    "Warning: Ollama not available. Start Ollama with: ollama serve"
                )
        except Exception as e:
            self.statusBar().showMessage(f"LLM Error: {str(e)}")

    def _setup_queue(self):
        """Initialize processing queue."""
        if self.llm_client:
            self.processing_queue = ProcessingQueue(
                llm_client=self.llm_client,
                prompts=self.prompts,
                data_dir=self.data_dir,
                max_concurrent=1,
                settings=self.settings,
            )

            # Connect queue signals
            self.processing_queue.item_started.connect(self._on_queue_item_started)
            self.processing_queue.item_title.connect(self._on_queue_item_title)
            self.processing_queue.item_progress.connect(self._on_queue_item_progress)
            self.processing_queue.item_completed.connect(self._on_queue_item_completed)
            self.processing_queue.item_failed.connect(self._on_queue_item_failed)
            self.processing_queue.queue_finished.connect(self._on_queue_finished)

    def _apply_theme(self):
        """Apply the current theme."""
        theme_name = self.settings.get("ui", {}).get("theme", "dark")
        self.setStyleSheet(get_theme(theme_name))

    def _load_existing_videos(self):
        """Load previously processed videos from database."""
        # Load from database
        self.videos = self.db.get_all_videos(limit=100)

        # If database is empty, try loading from file system and migrate
        if not self.videos:
            videos_dir = self.data_dir / "videos"
            if videos_dir.exists():
                for video_dir in videos_dir.iterdir():
                    if video_dir.is_dir():
                        video = Video.load_metadata(self.data_dir, video_dir.name)
                        if video:
                            self.videos.append(video)
                            # Save to database
                            self.db.save_video(video)

                # Sort by processed date (newest first)
                self.videos.sort(
                    key=lambda v: v.processed_at or datetime.min,
                    reverse=True,
                )

        # Update channel filter
        self._update_channel_filter()

        # Add cards for loaded videos
        for video in self.videos[:20]:  # Limit to 20 most recent
            self._add_video_card(video)

        # Update video count
        count = self.db.get_video_count()
        self.statusBar().showMessage(f"Loaded {count} videos")

    def _setup_ui(self):
        """Set up the main UI."""
        self.setWindowTitle("Media Flayer")
        self.setMinimumSize(1100, 750)

        # Set window size from settings
        ui_settings = self.settings.get("ui", {})
        self.resize(
            ui_settings.get("window_width", 1200),
            ui_settings.get("window_height", 800),
        )

        # Central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        # Main layout
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(12)

        # Header section - URL input row
        header_layout = QHBoxLayout()

        # Paste button
        self.paste_btn = QPushButton("Paste Link")
        self.paste_btn.setObjectName("primaryButton")
        self.paste_btn.setMinimumWidth(120)
        self.paste_btn.clicked.connect(self._on_paste_link)
        header_layout.addWidget(self.paste_btn)

        # Browse button for audio files
        self.browse_btn = QPushButton("Browse Audio")
        self.browse_btn.setMinimumWidth(120)
        self.browse_btn.clicked.connect(self._on_browse_audio)
        header_layout.addWidget(self.browse_btn)

        # URL input
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText(
            "Enter YouTube URL, playlist, multiple URLs, or audio file path..."
        )
        self.url_input.returnPressed.connect(self._on_process_url)
        header_layout.addWidget(self.url_input, 1)

        # Process button
        self.process_btn = QPushButton("Process")
        self.process_btn.clicked.connect(self._on_process_url)
        header_layout.addWidget(self.process_btn)

        # Settings button
        self.settings_btn = QPushButton("Settings")
        self.settings_btn.clicked.connect(self._on_settings)
        header_layout.addWidget(self.settings_btn)

        main_layout.addLayout(header_layout)

        # Search and filter row
        search_layout = QHBoxLayout()

        # Search input
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search videos, transcripts, summaries...")
        self.search_input.returnPressed.connect(self._on_search)
        search_layout.addWidget(self.search_input, 1)

        # Channel filter
        self.channel_filter = QComboBox()
        self.channel_filter.setMinimumWidth(150)
        self.channel_filter.addItem("All Channels", "")
        self.channel_filter.currentIndexChanged.connect(self._on_filter_changed)
        search_layout.addWidget(self.channel_filter)

        # Search button
        self.search_btn = QPushButton("Search")
        self.search_btn.clicked.connect(self._on_search)
        search_layout.addWidget(self.search_btn)

        # Clear search button
        self.clear_search_btn = QPushButton("Clear")
        self.clear_search_btn.clicked.connect(self._on_clear_search)
        search_layout.addWidget(self.clear_search_btn)

        # Delete All button
        self.delete_all_btn = QPushButton("Delete All")
        self.delete_all_btn.setToolTip("Delete all videos from library")
        self.delete_all_btn.clicked.connect(self._on_delete_all_videos)
        self.delete_all_btn.setStyleSheet("QPushButton { color: #f44336; }")
        search_layout.addWidget(self.delete_all_btn)

        main_layout.addLayout(search_layout)

        # Main content with tabs
        self.content_tabs = QTabWidget()

        # Tab 1: Videos
        videos_tab = QWidget()
        videos_layout = QHBoxLayout(videos_tab)
        videos_layout.setContentsMargins(0, 8, 0, 0)

        # Left side: Video list
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 8, 0)

        list_header = QLabel("Recent Videos")
        list_header.setObjectName("titleLabel")
        left_layout.addWidget(list_header)

        self.video_scroll = QScrollArea()
        self.video_scroll.setWidgetResizable(True)
        self.video_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.video_list_content = QWidget()
        self.video_list_layout = QVBoxLayout(self.video_list_content)
        self.video_list_layout.setAlignment(Qt.AlignTop)
        self.video_list_layout.setSpacing(8)

        self.video_scroll.setWidget(self.video_list_content)
        left_layout.addWidget(self.video_scroll)

        videos_layout.addWidget(left_panel, 2)

        # Right side: Summary display
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(8, 0, 0, 0)

        summary_header = QLabel("Summary")
        summary_header.setObjectName("titleLabel")
        right_layout.addWidget(summary_header)

        self.summary_display = QTextEdit()
        self.summary_display.setReadOnly(True)
        self.summary_display.setPlaceholderText(
            "Select a video or paste a YouTube link to see the summary..."
        )
        right_layout.addWidget(self.summary_display)

        # Action buttons
        action_layout = QHBoxLayout()
        action_layout.addStretch()

        self.open_video_btn = QPushButton("Open Video")
        self.open_video_btn.clicked.connect(self._on_open_video)
        self.open_video_btn.setEnabled(False)
        action_layout.addWidget(self.open_video_btn)

        self.copy_md_btn = QPushButton("Copy Markdown")
        self.copy_md_btn.clicked.connect(self._on_copy_markdown)
        self.copy_md_btn.setEnabled(False)
        action_layout.addWidget(self.copy_md_btn)

        self.export_pdf_btn = QPushButton("Export PDF")
        self.export_pdf_btn.clicked.connect(self._on_export_pdf)
        self.export_pdf_btn.setEnabled(False)
        action_layout.addWidget(self.export_pdf_btn)

        self.export_obsidian_btn = QPushButton("Obsidian")
        self.export_obsidian_btn.clicked.connect(self._on_export_obsidian)
        self.export_obsidian_btn.setEnabled(False)
        action_layout.addWidget(self.export_obsidian_btn)

        self.export_onenote_btn = QPushButton("OneNote")
        self.export_onenote_btn.clicked.connect(self._on_export_onenote)
        self.export_onenote_btn.setEnabled(False)
        action_layout.addWidget(self.export_onenote_btn)

        right_layout.addLayout(action_layout)

        videos_layout.addWidget(right_panel, 3)

        self.content_tabs.addTab(videos_tab, "Videos")

        # Tab 2: Queue
        self.queue_panel = QueuePanel()
        self.queue_panel.clear_completed.connect(self._on_clear_completed)
        self.queue_panel.pause_queue.connect(self._on_pause_queue)
        self.queue_panel.resume_queue.connect(self._on_resume_queue)
        self.content_tabs.addTab(self.queue_panel, "Queue (0)")

        main_layout.addWidget(self.content_tabs, 1)

        # Status bar
        self.setStatusBar(QStatusBar())
        self.statusBar().showMessage("Ready")

    def _on_paste_link(self):
        """Paste link from clipboard."""
        clipboard = QApplication.clipboard()
        text = clipboard.text()

        if text:
            self.url_input.setText(text)
            # Auto-process if it's a valid YouTube URL
            if YouTubeURL.is_valid_url(text):
                self._on_process_url()
            else:
                self.statusBar().showMessage("Pasted - press Process to start")
        else:
            self.statusBar().showMessage("No text in clipboard")

    def _on_browse_audio(self):
        """Browse and select audio file."""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Audio File",
            "",
            "Audio Files (*.mp3 *.wav *.m4a *.flac *.aac *.ogg);;All Files (*)"
        )
        
        if file_path:
            # Add audio file to queue
            audio_path = Path(file_path)
            if is_audio_file(audio_path):
                audio_id = generate_audio_id(audio_path)
                title = audio_path.stem
                duration = get_audio_duration(audio_path)
                
                # Create Video object for audio file
                video = Video(
                    video_id=audio_id,
                    url=str(audio_path),
                    title=title,
                    channel="Local Audio",
                    duration=duration,
                    media_type=MediaType.AUDIO,
                    source_type=SourceType.LOCAL,
                )
                
                # Add to processing queue
                if self.processing_queue.add(str(audio_path), audio_id):
                    self.queue_panel.add_item(audio_id, title)
                    self._update_queue_tab_count()
                    self.content_tabs.setCurrentIndex(1)
                    self.statusBar().showMessage(f"Added audio: {title}")
                else:
                    self.statusBar().showMessage("Audio already in queue or processed")
            else:
                QMessageBox.warning(self, "Invalid File", "Selected file is not a supported audio format")

    def _on_process_url(self):
        """Process the URL(s) in the input field."""
        text = self.url_input.text().strip()

        if not text:
            self.statusBar().showMessage("Please enter a YouTube URL or audio file URL")
            return

        if not self.processing_queue:
            QMessageBox.warning(
                self,
                "LLM Not Available",
                "Ollama is not running. Please start it with:\n\nollama serve",
            )
            return

        # Parse URLs (handles single, multiple, playlists, audio URLs)
        parser = URLParser()
        items = parser.parse(text)

        if not items:
            QMessageBox.warning(
                self,
                "Invalid URL",
                "No valid URLs found.\n\nYou can enter:\n- YouTube video URLs\n- YouTube playlist URLs\n- Audio file URLs (.mp3, .wav, .m4a, .flac, .aac, .ogg, .opus, .wma)\n- Multiple URLs separated by spaces or newlines",
            )
            return

        # Add to queue
        added = 0
        for item in items:
            if self.processing_queue.add(item["url"], item["video_id"]):
                # Add to queue panel
                self.queue_panel.add_item(item["video_id"], item["url"])
                added += 1

        if added > 0:
            self._update_queue_tab_count()
            self.content_tabs.setCurrentIndex(1)  # Switch to queue tab
            self.statusBar().showMessage(f"Added {added} item(s) to queue")
            self.url_input.clear()
        else:
            self.statusBar().showMessage("Items already in queue or processed")

    def _on_queue_item_started(self, video_id: str):
        """Handle queue item started."""
        self.statusBar().showMessage(f"Processing: {video_id}")

    def _on_queue_item_title(self, video_id: str, title: str):
        """Handle queue item title fetched - update queue display with actual title."""
        self.queue_panel.update_item_title(video_id, title)
        self.statusBar().showMessage(f"Processing: {title}")

    def _on_queue_item_progress(
        self, video_id: str, stage: ProcessingStage, progress: float, message: str
    ):
        """Handle queue item progress."""
        self.queue_panel.update_item(video_id, stage, progress, message)

    def _on_queue_item_completed(self, video_id: str, video: Video):
        """Handle queue item completed."""
        logger.info(f"Queue item completed: {video_id} - {video.title}")
        self.queue_panel.update_item(
            video_id, ProcessingStage.COMPLETE, 1.0, "Complete!"
        )

        # Save to database
        try:
            self.db.save_video(video)
            logger.debug(f"Saved video to database: {video_id}")
        except Exception as e:
            logger.error(f"Failed to save video to database: {e}", exc_info=True)

        # Add to videos list
        self.videos.insert(0, video)
        logger.debug(f"Added video to list, total videos: {len(self.videos)}")

        # Add video card
        try:
            self._add_video_card(video)
            logger.debug(f"Added video card for: {video_id}")
        except Exception as e:
            logger.error(f"Failed to add video card: {e}", exc_info=True)

        # Update channel filter
        self._update_channel_filter()

        # Show summary
        self._display_video_summary(video)

        # Update tab counts
        self._update_queue_tab_count()

        self.statusBar().showMessage(f"Completed: {video.title}")

    def _on_queue_item_failed(self, video_id: str, error: str):
        """Handle queue item failed."""
        self.queue_panel.update_item(
            video_id, ProcessingStage.ERROR, 0, f"Error: {error}"
        )
        self.queue_panel.set_item_error(video_id, error)
        self._update_queue_tab_count()

        self.statusBar().showMessage(f"Failed: {video_id} - {error}")

    def _on_queue_finished(self):
        """Handle all queue items processed."""
        self.statusBar().showMessage("Queue processing complete")
        self._update_queue_tab_count()

    def _on_clear_completed(self):
        """Clear completed items from queue."""
        self.queue_panel.clear_completed_items()
        self._update_queue_tab_count()

    def _on_pause_queue(self):
        """Pause queue processing."""
        if self.processing_queue:
            self.processing_queue.pause()
        self.statusBar().showMessage("Queue paused")

    def _on_resume_queue(self):
        """Resume queue processing."""
        if self.processing_queue:
            self.processing_queue.resume()
        self.statusBar().showMessage("Queue resumed")

    def _update_queue_tab_count(self):
        """Update the queue tab title with item count."""
        count = len(self.queue_panel._items)
        self.content_tabs.setTabText(1, f"Queue ({count})")

    def _add_video_card(self, video: Video):
        """Add a video card to the list."""
        card = VideoCard(video)
        card.selected.connect(self._display_video_summary)
        card.copy_markdown.connect(lambda v: self._copy_video_markdown(v))
        card.delete_requested.connect(self._on_delete_video)
        card.reprocess_requested.connect(self._on_reprocess_video)

        # Insert at top
        self.video_list_layout.insertWidget(0, card)

    def _display_video_summary(self, video: Video):
        """Display the summary for a video with images."""
        self._current_display_video = video

        if not video.summary:
            self.summary_display.setPlainText("No summary available")
            self.copy_md_btn.setEnabled(False)
            self.open_video_btn.setEnabled(True)
            return

        # Build HTML display with images
        html = []
        html.append(
            '<html><body style="font-family: Segoe UI, Arial; color: #e0e0e0; background-color: #2d2d2d;">'
        )

        # Thumbnail if available
        if video.thumbnail_path and Path(video.thumbnail_path).exists():
            html.append(
                f'<img src="file:///{video.thumbnail_path}" width="320" style="border-radius: 8px; margin-bottom: 12px;"><br>'
            )

        html.append(
            f'<h1 style="color: #ffffff; margin-bottom: 4px;">{video.title}</h1>'
        )
        html.append(
            f'<p style="color: #888888;"><b>Channel:</b> {video.channel} | <b>Duration:</b> {video.duration_str}</p>'
        )
        html.append(
            f'<p style="color: #0078d4;"><a href="{video.youtube_url}" style="color: #0078d4;">{video.youtube_url}</a></p>'
        )

        # ARTICLE MODE: Display as news article
        if video.summary.article and video.summary.article.content:
            article = video.summary.article

            # Article headline (use it instead of video title for the main header)
            html.append(
                f'<h1 style="color: #ffffff; font-size: 28px; margin: 20px 0 8px 0; line-height: 1.2;">{article.headline}</h1>'
            )

            # Subheadline
            if article.subheadline:
                html.append(
                    f'<p style="color: #90caf9; font-size: 18px; font-style: italic; margin: 0 0 20px 0;">{article.subheadline}</p>'
                )

            # Article content with inline images
            content = article.content

            # Insert images at appropriate points in the article
            # Look for ## headings to place images after
            if article.image_paths:
                import re
                sections = re.split(r'(## [^\n]+)', content)
                new_content = []
                img_idx = 0

                for i, section in enumerate(sections):
                    new_content.append(section)
                    # After each heading (odd indexes in split result), add an image
                    if i % 2 == 1 and img_idx < len(article.image_paths):
                        img_path = article.image_paths[img_idx]
                        if Path(img_path).exists():
                            # Don't add to new_content, we'll handle in HTML
                            pass
                        img_idx += 1

                content = "".join(new_content)

            # Convert markdown to HTML-ish display
            content = content.replace("## ", '<h2 style="color: #ffffff; border-bottom: 1px solid #3d3d3d; margin-top: 24px;">')
            content = content.replace("\n\n", "</p><p>")
            content = content.replace("**", "<b>").replace("**", "</b>")

            # Add images inline
            for i, img_path in enumerate(article.image_paths):
                if Path(img_path).exists():
                    img_html = f'<div style="margin: 16px 0;"><img src="file:///{img_path}" width="480" style="border-radius: 4px;"></div>'
                    # Insert after first paragraph or after a heading
                    if i == 0:
                        content = content.replace("</p><p>", f"</p>{img_html}<p>", 1)
                    elif f"</h2>" in content:
                        # Find the nth </h2> and insert after
                        parts = content.split("</h2>")
                        if i < len(parts):
                            parts[i] = parts[i] + img_html
                        content = "</h2>".join(parts)

            html.append(f'<div style="line-height: 1.7;">{content}</div>')

            # Source link
            html.append(
                f'<p style="margin-top: 24px; padding-top: 16px; border-top: 1px solid #3d3d3d; color: #888;">'
                f'<b>Source:</b> <a href="{video.youtube_url}" style="color: #0078d4;">{video.channel} on YouTube</a> '
                f'({video.duration_str})</p>'
            )

        # SUMMARY MODE: Traditional display
        elif video.summary.brief:
            html.append(
                '<h2 style="color: #ffffff; border-bottom: 1px solid #3d3d3d;">Summary</h2>'
            )
            html.append(f"<p>{video.summary.brief}</p>")

        if video.summary.key_points:
            html.append(
                '<h2 style="color: #ffffff; border-bottom: 1px solid #3d3d3d;">Key Points</h2>'
            )
            html.append("<ul>")
            for point in video.summary.key_points:
                if isinstance(point, dict):
                    html.append(f"<li>{point.get('point', point)}</li>")
                else:
                    html.append(f"<li>{point}</li>")
            html.append("</ul>")

        if video.summary.topics:
            html.append(
                '<h2 style="color: #ffffff; border-bottom: 1px solid #3d3d3d;">Topics</h2>'
            )
            html.append(
                f'<p style="color: #0078d4;">{", ".join(video.summary.topics)}</p>'
            )

        # NEW: Display grouped transcript sections with inline images
        if video.summary.transcript_sections:
            html.append(
                '<h2 style="color: #ffffff; border-bottom: 1px solid #3d3d3d;">Content</h2>'
            )
            for section in video.summary.transcript_sections:
                timestamp_url = video.get_youtube_url_at_time(section.start_time)
                html.append(
                    '<div style="margin-bottom: 20px; padding: 16px; background-color: #252525; border-radius: 8px;">'
                )

                # Section header with timestamp range
                html.append(
                    f'<h3 style="color: #ffffff; margin: 0 0 8px 0;">'
                    f'<a href="{timestamp_url}" style="color: #0078d4;">[{section.timestamp_str}]</a> '
                    f'{section.title}</h3>'
                )

                # Key point summary if available
                if section.key_point:
                    html.append(
                        f'<p style="color: #90caf9; font-style: italic; margin: 0 0 12px 0;">{section.key_point}</p>'
                    )

                # Inline screenshot if available
                if section.screenshot_path and Path(section.screenshot_path).exists():
                    html.append(
                        f'<img src="file:///{section.screenshot_path}" width="320" '
                        f'style="border-radius: 4px; margin-bottom: 8px; display: block;"><br>'
                    )
                    # Vision description of what's shown
                    if section.screenshot_description:
                        desc = (
                            section.screenshot_description[:400] + "..."
                            if len(section.screenshot_description) > 400
                            else section.screenshot_description
                        )
                        html.append(
                            f'<p style="color: #b0b0b0; font-style: italic; font-size: 0.9em; margin: 0 0 12px 0;">'
                            f'<b>Visual:</b> {desc}</p>'
                        )

                # Section transcript content
                html.append(
                    f'<p style="color: #e0e0e0; line-height: 1.6; margin: 0;">{section.content}</p>'
                )

                html.append("</div>")

        # Legacy: Key Moments (only show if no transcript sections)
        elif video.summary.key_moments:
            html.append(
                '<h2 style="color: #ffffff; border-bottom: 1px solid #3d3d3d;">Key Moments</h2>'
            )
            for moment in video.summary.key_moments:
                timestamp_url = video.get_youtube_url_at_time(moment.timestamp)
                html.append(
                    '<div style="margin-bottom: 16px; padding: 12px; background-color: #252525; border-radius: 8px;">'
                )

                # Screenshot if available
                if moment.screenshot_path and Path(moment.screenshot_path).exists():
                    html.append(
                        f'<img src="file:///{moment.screenshot_path}" width="240" style="border-radius: 4px; margin-bottom: 8px;"><br>'
                    )

                html.append(f'<b style="color: #0078d4;">[{moment.timestamp_str}]</b> ')
                html.append(f'<b style="color: #ffffff;">{moment.title}</b><br>')

                if moment.vision_description:
                    desc = (
                        moment.vision_description[:300] + "..."
                        if len(moment.vision_description) > 300
                        else moment.vision_description
                    )
                    html.append(
                        f'<p style="color: #b0b0b0; font-style: italic;">{desc}</p>'
                    )
                elif moment.description:
                    html.append(f'<p style="color: #b0b0b0;">{moment.description}</p>')

                html.append(
                    f'<a href="{timestamp_url}" style="color: #0078d4;">Watch at {moment.timestamp_str}</a>'
                )
                html.append("</div>")

        # Fall back to raw transcript if no article and no sections available
        include_transcript = self.settings.get("export", {}).get(
            "include_transcript", True
        )
        has_article = video.summary.article and video.summary.article.content
        if include_transcript and not has_article and not video.summary.transcript_sections and video.transcript_text:
            html.append(
                '<h2 style="color: #ffffff; border-bottom: 1px solid #3d3d3d;">Transcript</h2>'
            )
            html.append(
                '<div style="background-color: #252525; padding: 12px; border-radius: 8px; max-height: 400px; overflow-y: auto;">'
            )

            # If we have raw transcript with timestamps, show those
            if video.transcript_raw:
                for segment in video.transcript_raw[
                    :200
                ]:  # Limit to first 200 segments for display
                    start = int(segment.get("start", 0))
                    text = segment.get("text", "")
                    mins = start // 60
                    secs = start % 60
                    timestamp_url = video.get_youtube_url_at_time(start)
                    html.append(
                        f'<p style="margin: 4px 0;"><a href="{timestamp_url}" style="color: #0078d4;">[{mins:02d}:{secs:02d}]</a> {text}</p>'
                    )

                if len(video.transcript_raw) > 200:
                    html.append(
                        f'<p style="color: #888888; font-style: italic;">... and {len(video.transcript_raw) - 200} more segments</p>'
                    )
            else:
                # Fall back to plain text transcript
                transcript_preview = video.transcript_text[:5000]
                if len(video.transcript_text) > 5000:
                    transcript_preview += "..."
                html.append(
                    f'<p style="white-space: pre-wrap;">{transcript_preview}</p>'
                )

            html.append("</div>")

        html.append("</body></html>")

        self.summary_display.setHtml("".join(html))
        self.copy_md_btn.setEnabled(True)
        self.open_video_btn.setEnabled(True)
        self.export_pdf_btn.setEnabled(True)
        self.export_obsidian_btn.setEnabled(True)
        self.export_onenote_btn.setEnabled(True)

        # Switch to videos tab
        self.content_tabs.setCurrentIndex(0)

    def _on_open_video(self):
        """Open current video in browser."""
        if hasattr(self, "_current_display_video"):
            webbrowser.open(self._current_display_video.youtube_url)

    def _on_copy_markdown(self):
        """Copy current summary as markdown."""
        if hasattr(self, "_current_display_video"):
            self._copy_video_markdown(self._current_display_video)

    def _copy_video_markdown(self, video: Video):
        """Copy a video's summary as markdown."""
        md = self._generate_markdown(video)
        clipboard = QApplication.clipboard()
        clipboard.setText(md)
        self.statusBar().showMessage("Copied to clipboard!")

    def _generate_markdown(self, video: Video) -> str:
        """Generate markdown for a video."""
        lines = []

        lines.append(f"# {video.title}")
        lines.append("")
        lines.append(f"- **Channel:** {video.channel}")
        lines.append(f"- **Duration:** {video.duration_str}")
        lines.append(f"- **URL:** {video.youtube_url}")
        lines.append("")

        if video.summary:
            lines.append("## Summary")
            lines.append("")
            lines.append(video.summary.brief)
            lines.append("")

            if video.summary.key_points:
                lines.append("## Key Points")
                lines.append("")
                for point in video.summary.key_points:
                    if isinstance(point, dict):
                        lines.append(f"- {point.get('point', point)}")
                    else:
                        lines.append(f"- {point}")
                lines.append("")

            if video.summary.topics:
                lines.append("## Topics")
                lines.append("")
                lines.append(", ".join(video.summary.topics))
                lines.append("")

            # NEW: Grouped transcript sections with inline images
            if video.summary.transcript_sections:
                lines.append("## Content")
                lines.append("")
                for section in video.summary.transcript_sections:
                    timestamp_url = video.get_youtube_url_at_time(section.start_time)
                    lines.append(
                        f"### [{section.timestamp_str}]({timestamp_url}) {section.title}"
                    )
                    lines.append("")

                    # Key point if available
                    if section.key_point:
                        lines.append(f"*{section.key_point}*")
                        lines.append("")

                    # Screenshot reference (relative path for Obsidian/local use)
                    if section.screenshot_path:
                        screenshot_name = Path(section.screenshot_path).name
                        lines.append(f"![{section.title}](screenshots/{screenshot_name})")
                        lines.append("")

                    # Vision description
                    if section.screenshot_description:
                        lines.append(f"*Visual:* {section.screenshot_description}")
                        lines.append("")

                    # Section content
                    lines.append(section.content)
                    lines.append("")
                    lines.append("---")
                    lines.append("")

            # Legacy: Key Moments (only if no transcript sections)
            elif video.summary.key_moments:
                lines.append("## Key Moments")
                lines.append("")
                for moment in video.summary.key_moments:
                    timestamp_url = video.get_youtube_url_at_time(moment.timestamp)
                    lines.append(
                        f"### [{moment.timestamp_str}]({timestamp_url}) - {moment.title}"
                    )
                    lines.append("")
                    if moment.vision_description:
                        lines.append(f"*Visual:* {moment.vision_description}")
                        lines.append("")
                    if moment.description:
                        lines.append(moment.description)
                        lines.append("")

        return "\n".join(lines)

    def _on_settings(self):
        """Open settings dialog."""
        from gui.settings_dialog import SettingsDialog

        dialog = SettingsDialog(self.settings, self)
        if dialog.exec():
            # Save new settings
            self.settings = dialog.get_settings()
            self._save_settings()

            # Reinitialize LLM and queue if provider changed
            self._setup_llm()
            self._setup_queue()

            self.statusBar().showMessage("Settings saved")

    def _on_search(self):
        """Perform search."""
        query = self.search_input.text().strip()
        channel = self.channel_filter.currentData()

        # Search database
        results = self.db.search(
            query=query,
            channel=channel if channel else None,
            limit=50,
        )

        # Clear current video list
        self._clear_video_list()

        # Add search results
        if results:
            for video in results:
                self._add_video_card(video)
            self.statusBar().showMessage(f"Found {len(results)} videos")
        else:
            self.statusBar().showMessage("No videos found")

    def _on_filter_changed(self):
        """Handle filter change."""
        self._on_search()

    def _on_clear_search(self):
        """Clear search and show all videos."""
        self.search_input.clear()
        self.channel_filter.setCurrentIndex(0)

        # Clear and reload
        self._clear_video_list()

        # Load all videos from database
        self.videos = self.db.get_all_videos(limit=100)
        for video in self.videos[:20]:
            self._add_video_card(video)

        self.statusBar().showMessage(f"Showing {len(self.videos)} videos")

    def _clear_video_list(self):
        """Clear all video cards from the list."""
        while self.video_list_layout.count():
            item = self.video_list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _update_channel_filter(self):
        """Update channel filter dropdown."""
        current = self.channel_filter.currentData()

        self.channel_filter.clear()
        self.channel_filter.addItem("All Channels", "")

        for channel in self.db.get_channels():
            self.channel_filter.addItem(channel, channel)

        # Restore selection
        if current:
            index = self.channel_filter.findData(current)
            if index >= 0:
                self.channel_filter.setCurrentIndex(index)

    def _on_export_pdf(self):
        """Export current video to PDF."""
        if not self._current_display_video:
            return

        video = self._current_display_video

        # Get save path
        safe_title = "".join(c for c in video.title if c.isalnum() or c in " -_")[:50]
        default_name = f"{safe_title}.pdf"

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export PDF",
            default_name,
            "PDF Files (*.pdf)",
        )

        if file_path:
            success = PDFExporter.export_video(video, Path(file_path))
            if success:
                self.statusBar().showMessage(f"Exported to {file_path}")
            else:
                QMessageBox.warning(
                    self,
                    "Export Failed",
                    "Failed to export PDF. Make sure reportlab is installed.",
                )

    def _on_export_obsidian(self):
        """Export current video to Obsidian vault."""
        if not self._current_display_video:
            return

        video = self._current_display_video

        # Get Obsidian vault path from settings or ask user
        vault_path = self.settings.get("export", {}).get("obsidian_vault")

        if not vault_path:
            vault_path = QFileDialog.getExistingDirectory(
                self,
                "Select Obsidian Vault",
                "",
            )
            if not vault_path:
                return

            # Save for next time
            self.settings.setdefault("export", {})
            self.settings["export"]["obsidian_vault"] = vault_path
            self._save_settings()

        exporter = ObsidianExporter(Path(vault_path), folder="YouTube")
        include_transcript = self.settings.get("export", {}).get(
            "include_transcript", True
        )
        result_path = exporter.export_video(
            video, include_transcript=include_transcript
        )

        if result_path:
            self.statusBar().showMessage(f"Exported to Obsidian: {result_path.name}")
        else:
            QMessageBox.warning(
                self,
                "Export Failed",
                "Failed to export to Obsidian vault.",
            )

    def _on_export_onenote(self):
        """Export current video to Microsoft OneNote."""
        if not self._current_display_video:
            return

        video = self._current_display_video

        # Get OneNote settings
        onenote_settings = self.settings.get("export", {}).get("onenote", {})
        notebook_name = onenote_settings.get("notebook_name", "Media-Flayer")
        section_name = onenote_settings.get("section_name", "Videos")
        api_token = onenote_settings.get("api_token", "")

        try:
            # Get export content options
            export_settings = self.settings.get("export", {})
            include_transcript = export_settings.get("include_transcript", True)
            include_summary = export_settings.get("include_summary", True)
            include_article = export_settings.get("include_article", True)
            include_screenshots = export_settings.get("include_screenshots", True)

            # Create exporter
            exporter = OneNoteExporter(
                notebook_name=notebook_name,
                section_name=section_name,
                api_token=api_token if api_token else None,
            )

            # Export video
            result = exporter.export_video(
                video,
                include_transcript=include_transcript,
                include_summary=include_summary,
                include_article=include_article,
                include_screenshots=include_screenshots,
            )

            if result:
                if api_token:
                    self.statusBar().showMessage(f"Exported to OneNote: {notebook_name}/{section_name}")
                else:
                    self.statusBar().showMessage(
                        f"OneNote HTML saved. Open manually in OneNote to import.\nFile: {result}"
                    )
                    QMessageBox.information(
                        self,
                        "OneNote Export (Manual)",
                        f"HTML file saved for manual import:\n\n{result}\n\n"
                        "To use with OneNote API:\n"
                        "1. Go to Settings\n"
                        "2. Configure OneNote API token (requires Microsoft authentication)\n"
                        "3. Future exports will sync automatically",
                    )
            else:
                QMessageBox.warning(
                    self,
                    "Export Failed",
                    "Failed to export to OneNote.",
                )
        except Exception as e:
            self.logger.error(f"OneNote export error: {e}", exc_info=True)
            QMessageBox.warning(
                self,
                "Export Error",
                f"Error exporting to OneNote: {e}",
            )

    def _on_delete_video(self, video: Video):
        """Delete a single video from the library."""
        reply = QMessageBox.question(
            self,
            "Delete Video",
            f"Are you sure you want to delete '{video.title}'?\n\nThis will remove the video and all its data.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )

        if reply == QMessageBox.Yes:
            # Remove from database
            self.db.delete_video(video.video_id)

            # Remove from memory list
            self.videos = [v for v in self.videos if v.video_id != video.video_id]

            # Remove video card from UI
            for i in range(self.video_list_layout.count()):
                item = self.video_list_layout.itemAt(i)
                if item and item.widget():
                    card = item.widget()
                    if hasattr(card, "video") and card.video.video_id == video.video_id:
                        self.video_list_layout.removeWidget(card)
                        card.deleteLater()
                        break

            # Clear summary display if this was the selected video
            if (
                self._current_display_video
                and self._current_display_video.video_id == video.video_id
            ):
                self._current_display_video = None
                self.summary_display.clear()
                self.copy_md_btn.setEnabled(False)
                self.export_pdf_btn.setEnabled(False)
                self.export_obsidian_btn.setEnabled(False)
                self.export_onenote_btn.setEnabled(False)

            # Delete data folder
            video_dir = self.data_dir / "videos" / video.video_id
            if video_dir.exists():
                import shutil

                shutil.rmtree(video_dir, ignore_errors=True)

            self._update_channel_filter()
            self.statusBar().showMessage(f"Deleted: {video.title}")

    def _on_reprocess_video(self, video: Video):
        """Reprocess (re-summarize) a video."""
        if not self.processing_queue:
            QMessageBox.warning(
                self,
                "LLM Not Available",
                "Ollama is not running. Please start it with:\n\nollama serve",
            )
            return

        reply = QMessageBox.question(
            self,
            "Reprocess Video",
            f"Reprocess '{video.title}'?\n\nThis will regenerate the summary and screenshots.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )

        if reply == QMessageBox.Yes:
            # Add to queue for reprocessing
            if self.processing_queue.add(video.url, video.video_id, force=True):
                self.queue_panel.add_item(video.video_id, video.url)
                self._update_queue_tab_count()
                self.content_tabs.setCurrentIndex(1)  # Switch to queue tab
                self.statusBar().showMessage(f"Reprocessing: {video.title}")
            else:
                self.statusBar().showMessage("Video already in queue")

    def _on_delete_all_videos(self):
        """Delete all videos from the library."""
        count = self.db.get_video_count()
        if count == 0:
            QMessageBox.information(self, "No Videos", "There are no videos to delete.")
            return

        reply = QMessageBox.warning(
            self,
            "Delete All Videos",
            f"Are you sure you want to delete ALL {count} videos?\n\n"
            "This action cannot be undone and will remove all video data.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )

        if reply == QMessageBox.Yes:
            # Second confirmation for safety
            reply2 = QMessageBox.warning(
                self,
                "Confirm Delete All",
                "This is your final warning.\n\nDelete all videos permanently?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )

            if reply2 == QMessageBox.Yes:
                # Delete all from database
                self.db.delete_all_videos()

                # Clear memory list
                self.videos.clear()

                # Clear UI
                self._clear_video_list()

                # Clear summary display
                self._current_display_video = None
                self.summary_display.clear()
                self.copy_md_btn.setEnabled(False)
                self.export_pdf_btn.setEnabled(False)
                self.export_obsidian_btn.setEnabled(False)
                self.export_onenote_btn.setEnabled(False)

                # Delete all video data folders
                videos_dir = self.data_dir / "videos"
                if videos_dir.exists():
                    import shutil

                    shutil.rmtree(videos_dir, ignore_errors=True)
                    videos_dir.mkdir(exist_ok=True)

                self._update_channel_filter()
                self.statusBar().showMessage(f"Deleted {count} videos")

    def closeEvent(self, event):
        """Handle window close."""
        # Cancel queue
        if self.processing_queue:
            self.processing_queue.cancel_all()

        # Close database
        if self.db:
            self.db.close()

        # Save window size
        self.settings.setdefault("ui", {})
        self.settings["ui"]["window_width"] = self.width()
        self.settings["ui"]["window_height"] = self.height()
        self._save_settings()

        event.accept()
