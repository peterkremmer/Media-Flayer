"""Settings dialog for Media Flayer configuration."""

import json
import subprocess
import platform
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QComboBox,
    QGroupBox,
    QLineEdit,
    QCheckBox,
    QTabWidget,
    QWidget,
    QFileDialog,
    QSpinBox,
    QFormLayout,
    QTextEdit,
    QRadioButton,
    QMessageBox,
    QProgressDialog,
    QScrollArea,
    QInputDialog,
)
from PySide6.QtCore import Qt, QThread, Signal

from llm.ollama_client import OllamaClient
from llm.fabric_client import FabricPatternAdapter


class ModelCheckWorker(QThread):
    """Worker to check Ollama availability and models."""

    finished = Signal(bool, list)  # (is_available, model_list)

    def __init__(self, base_url: Optional[str] = None):
        super().__init__()
        self.base_url = base_url

    def run(self):
        try:
            client = OllamaClient(base_url=self.base_url)
            is_available = client.is_available()
            models = client.list_models() if is_available else []
            self.finished.emit(is_available, models)
        except Exception:
            self.finished.emit(False, [])


class SettingsDialog(QDialog):
    """Settings dialog with multiple tabs for configuration."""

    def __init__(self, settings: dict, parent=None):
        super().__init__(parent)
        self.settings = settings.copy()  # Work on a copy
        self.setWindowTitle("Media Flayer - Settings")
        # Responsive sizing for different screen resolutions
        # Minimum 650x500 for tablets/small screens, prefer 800x700
        self.setMinimumSize(650, 500)
        self.resize(800, 700)
        self.setModal(True)

        # Load prompts
        self.prompts_file = Path("config/prompts.json")
        self.prompts = self._load_prompts()

        # LLM provider settings
        self.selected_provider = self.settings.get("llm", {}).get("provider", "ollama")
        self._available_models = []

        # Create LLM client for model info queries
        try:
            from llm.ollama_client import OllamaClient
            ollama_settings = self.settings.get("llm", {}).get("ollama", {})
            self.llm_client = OllamaClient(
                base_url=ollama_settings.get("base_url", "http://localhost:11434")
            )
        except Exception:
            self.llm_client = None

        # Fabric pattern adapter
        fabric_settings = self.settings.get("fabric", {})
        patterns_dir = fabric_settings.get("patterns_dir", "fabric_patterns")
        self.fabric_adapter = FabricPatternAdapter(Path(patterns_dir))

        self._setup_ui()
        self._load_settings()
        self._check_ollama()

    def _load_prompts(self) -> dict:
        """Load prompts from config file."""
        try:
            if self.prompts_file.exists():
                with open(self.prompts_file, "r", encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass

        # Return default prompts if file doesn't exist or is invalid
        return {
            "summary": {
                "brief": "Summarize this video transcript in 2-3 sentences. Focus on the main topic and key takeaway.",
                "standard": "Analyze this video transcript and provide a structured summary.\n\nReturn a JSON object with these keys:\n- summary: A comprehensive summary (4-6 sentences) that explains what the video is about, the main arguments/points made, and key conclusions\n- key_points: An array of 8-15 detailed key points covered, each being a complete thought (not just a phrase)\n- topics: An array of main topics/themes discussed (3-7 items)\n\nBe thorough - this summary will be used as reference material to understand the video's content without rewatching it. Include specific details, examples, and explanations mentioned in the video.",
                "detailed": "Provide a comprehensive analysis of this video transcript. This will be used as permanent reference material.\n\nReturn a JSON object with:\n- summary: Detailed summary (6-10 sentences) covering the main thesis, key arguments, examples given, and conclusions. Include specific details and context.\n- key_points: Array of 10-20 detailed key points. Each point should be a complete explanation, not just a headline. Include specific examples, data, or arguments mentioned.\n- topics: Main topics and subtopics discussed (array of strings)\n- quotes: Notable quotes, statistics, or specific claims made (array of strings)\n- takeaways: Practical takeaways or implications for the viewer (array of strings)\n\nBe comprehensive - capture ALL significant information. This summary should allow someone to understand the video's full content and reference specific details later.",
            },
            "key_moments": "Analyze this transcript and identify 10-25 key moments that represent important parts of the video.\n\nSelect moments that:\n- Mark significant topic transitions or new concepts introduced\n- Show visual demonstrations, examples, or evidence\n- Display diagrams, charts, code, or slides with important information\n- Represent key arguments or conclusions\n- Show practical examples or demonstrations\n\nReturn a JSON array where each item has:\n- timestamp: time in seconds from the start\n- title: descriptive title (5-15 words)\n- importance: brief explanation of why this moment matters\n\nSpace the moments throughout the video to capture its full scope. Aim for at least one moment every 1-3 minutes of content.",
            "vision": {
                "default": "You are analyzing a screenshot from a YouTube video.\n\nVIDEO CONTEXT (transcript from around this moment):\n{context}\n\nDescribe what is shown in this image in detail. This description will help someone understand the video content without watching it.\n\nInclude:\n1. What visual content is displayed (slides, diagrams, demonstrations, etc.)\n2. Any text, numbers, labels, or captions visible on screen\n3. How this visual relates to what the speaker is discussing\n4. Specific details that would be useful for later reference\n\nIf the image appears to be mostly black, dark, or showing just a face/talking head without visual aids, state that clearly and focus on describing what little visual content is present.\n\nProvide a clear, informative description.",
                "code": "You are analyzing a screenshot from a programming tutorial video.\n\nVIDEO CONTEXT (transcript from around this moment):\n{context}\n\nDescribe the code or technical content shown on screen:\n1. What programming language/framework is being used\n2. The specific code, commands, or configuration shown\n3. What the code does and how it relates to the explanation\n4. Any terminal output, errors, or results visible\n\nBe specific about code syntax and technical details.",
                "presentation": "You are analyzing a screenshot from a presentation or educational video.\n\nVIDEO CONTEXT (transcript from around this moment):\n{context}\n\nDescribe the slide or visual content:\n1. Main heading or title\n2. Key bullet points or text content\n3. Any diagrams, charts, or images and what they show\n4. How this slide supports the speaker's current point\n\nCapture the essential information being communicated visually.",
            },
        }

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # Tab widget for different settings sections
        self.tabs = QTabWidget()

        # LLM Provider tab (first, like first-run)
        llm_tab = self._create_llm_provider_tab()
        self.tabs.addTab(llm_tab, "LLM Provider")

        # Prompts tab
        prompts_tab = self._create_prompts_tab()
        self.tabs.addTab(prompts_tab, "AI Prompts")

        # Fabric Patterns tab (disabled - Fabric repo structure changed, no patterns available)
        # fabric_tab = self._create_fabric_tab()
        # self.tabs.addTab(fabric_tab, "Fabric Patterns")

        # Processing tab
        processing_tab = self._create_processing_tab()
        self.tabs.addTab(processing_tab, "Processing")

        # Export tab
        export_tab = self._create_export_tab()
        self.tabs.addTab(export_tab, "Export")

        # YouTube tab
        youtube_tab = self._create_youtube_tab()
        self.tabs.addTab(youtube_tab, "YouTube")

        layout.addWidget(self.tabs)

        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        self.refresh_btn = QPushButton("Refresh Models")
        self.refresh_btn.clicked.connect(self._check_ollama)
        button_layout.addWidget(self.refresh_btn)

        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(self.cancel_btn)

        self.save_btn = QPushButton("Save")
        self.save_btn.setObjectName("primaryButton")
        self.save_btn.clicked.connect(self._on_save)
        button_layout.addWidget(self.save_btn)

        layout.addLayout(button_layout)

    def _create_llm_provider_tab(self) -> QWidget:
        """Create LLM provider settings tab (like first-run)."""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(16)

        # Provider selection - Compact design
        provider_group = QGroupBox("LLM Provider")
        provider_group.setMaximumHeight(100)
        provider_layout = QHBoxLayout(provider_group)

        # Ollama option
        self.ollama_radio = QRadioButton("Ollama")
        self.ollama_radio.setChecked(self.selected_provider == "ollama")
        self.ollama_radio.toggled.connect(self._on_provider_changed)
        self.ollama_radio.setStyleSheet(
            "QRadioButton::indicator { width: 18px; height: 18px; } "
            "QRadioButton::indicator:checked { background: #0078d4; border: 1px solid #0078d4; border-radius: 9px; }"
        )
        provider_layout.addWidget(self.ollama_radio)

        # AnythingLLM option
        self.anythingllm_radio = QRadioButton("AnythingLLM")
        self.anythingllm_radio.setChecked(self.selected_provider == "anythingllm")
        self.anythingllm_radio.toggled.connect(self._on_provider_changed)
        self.anythingllm_radio.setStyleSheet(
            "QRadioButton::indicator { width: 18px; height: 18px; } "
            "QRadioButton::indicator:checked { background: #0078d4; border: 1px solid #0078d4; border-radius: 9px; }"
        )
        provider_layout.addWidget(self.anythingllm_radio)

        provider_layout.addStretch()

        layout.addWidget(provider_group)

        # Ollama settings
        self.ollama_group = QGroupBox("Ollama Settings")
        self.ollama_group.setMaximumHeight(500)
        ollama_layout = QVBoxLayout(self.ollama_group)

        # Status
        self.ollama_status = QLabel("Checking Ollama...")
        ollama_layout.addWidget(self.ollama_status)

        # URL
        url_layout = QHBoxLayout()
        url_layout.addWidget(QLabel("Base URL:"))
        self.ollama_url_input = QLineEdit()
        self.ollama_url_input.setPlaceholderText("http://localhost:11434")
        url_layout.addWidget(self.ollama_url_input)
        ollama_layout.addLayout(url_layout)

        # Text model
        text_model_layout = QHBoxLayout()
        text_model_layout.addWidget(QLabel("Text Model:"))
        self.text_model_combo = QComboBox()
        self.text_model_combo.setMinimumWidth(300)
        self.text_model_combo.setToolTip("Text generation model for summaries and articles")
        self.text_model_combo.currentTextChanged.connect(self._on_text_model_changed)
        # Will be populated when models are loaded
        text_model_layout.addWidget(self.text_model_combo)
        text_model_layout.addStretch()
        ollama_layout.addLayout(text_model_layout)

        # Text model info/warnings
        self.text_model_info_label = QLabel("")
        self.text_model_info_label.setWordWrap(True)
        self.text_model_info_label.setStyleSheet("color: #888; padding: 2px 4px; font-size: 9pt;")
        ollama_layout.addWidget(self.text_model_info_label)

        # Vision model
        vision_model_layout = QHBoxLayout()
        vision_model_layout.addWidget(QLabel("Vision Model:"))
        self.vision_model_combo = QComboBox()
        self.vision_model_combo.setMinimumWidth(300)
        self.vision_model_combo.setToolTip("Vision model for analyzing screenshots")
        self.vision_model_combo.currentTextChanged.connect(self._on_vision_model_changed)
        # Will be populated when models are loaded
        vision_model_layout.addWidget(self.vision_model_combo)
        vision_model_layout.addStretch()
        ollama_layout.addLayout(vision_model_layout)

        # Vision model info/warnings
        self.vision_model_info_label = QLabel("")
        self.vision_model_info_label.setWordWrap(True)
        self.vision_model_info_label.setStyleSheet("color: #888; padding: 2px 4px; font-size: 9pt;")
        ollama_layout.addWidget(self.vision_model_info_label)

        # Download model section
        download_group = QGroupBox("📥 Model Management")
        download_layout = QHBoxLayout(download_group)
        
        self.download_model_btn = QPushButton("Download Model")
        self.download_model_btn.setToolTip("Open terminal to download a model with: ollama pull <model_name>")
        self.download_model_btn.clicked.connect(self._on_download_model)
        download_layout.addWidget(self.download_model_btn)
        
        self.recommendations_btn = QPushButton("🎯 Get Recommendations")
        self.recommendations_btn.setToolTip("Show models recommended for your system")
        self.recommendations_btn.clicked.connect(self._on_show_recommendations)
        download_layout.addWidget(self.recommendations_btn)
        
        download_layout.addStretch()
        ollama_layout.addWidget(download_group)

        # Show available models list
        self.available_models_label = QLabel("Available models will be shown after checking Ollama...")
        self.available_models_label.setWordWrap(True)
        self.available_models_label.setStyleSheet("color: #888; padding: 4px; font-size: 10px;")
        ollama_layout.addWidget(self.available_models_label)

        # Context length
        context_layout = QHBoxLayout()
        context_layout.addWidget(QLabel("Context Length:"))
        self.context_length_spin = QSpinBox()
        self.context_length_spin.setMinimum(2048)
        self.context_length_spin.setMaximum(131072)
        self.context_length_spin.setSingleStep(2048)
        self.context_length_spin.setValue(32768)
        self.context_length_spin.setSuffix(" tokens")
        self.context_length_spin.setToolTip(
            "Context window size for the LLM. Higher values allow processing longer transcripts.\n"
            "Recommended: 32768 (32k) for most videos, 8192 (8k) minimum"
        )
        context_layout.addWidget(self.context_length_spin)
        context_layout.addStretch()
        ollama_layout.addLayout(context_layout)

        # Max tokens
        max_tokens_layout = QHBoxLayout()
        max_tokens_layout.addWidget(QLabel("Max Output Tokens:"))
        self.max_tokens_spin = QSpinBox()
        self.max_tokens_spin.setMinimum(512)
        self.max_tokens_spin.setMaximum(8192)
        self.max_tokens_spin.setSingleStep(512)
        self.max_tokens_spin.setValue(4096)
        self.max_tokens_spin.setSuffix(" tokens")
        self.max_tokens_spin.setToolTip(
            "Maximum tokens the LLM can generate in response.\n"
            "Recommended: 4096 for full articles"
        )
        max_tokens_layout.addWidget(self.max_tokens_spin)
        max_tokens_layout.addStretch()
        ollama_layout.addLayout(max_tokens_layout)

        # Instructions
        instructions = QLabel(
            "<b>To install models, run:</b><br>"
            "<code>ollama pull llama3.1:8b</code><br>"
            "<code>ollama pull minicpm-v</code>"
        )
        instructions.setTextFormat(Qt.TextFormat.RichText)
        instructions.setStyleSheet(
            "background: #2d2d2d; padding: 8px; border-radius: 4px;"
        )
        ollama_layout.addWidget(instructions)

        layout.addWidget(self.ollama_group)

        # AnythingLLM settings
        self.anythingllm_group = QGroupBox("AnythingLLM Settings")
        self.anythingllm_group.setMaximumHeight(500)
        anythingllm_layout = QVBoxLayout(self.anythingllm_group)

        # Status
        self.anythingllm_status = QLabel("AnythingLLM status")
        anythingllm_layout.addWidget(self.anythingllm_status)

        # API URL
        url_layout = QHBoxLayout()
        url_layout.addWidget(QLabel("API URL:"))
        self.anythingllm_url_input = QLineEdit()
        self.anythingllm_url_input.setPlaceholderText("http://localhost:3001/api")
        url_layout.addWidget(self.anythingllm_url_input)
        anythingllm_layout.addLayout(url_layout)

        # API Key
        key_layout = QHBoxLayout()
        key_layout.addWidget(QLabel("API Key:"))
        self.anythingllm_key_input = QLineEdit()
        self.anythingllm_key_input.setPlaceholderText("Enter your AnythingLLM API key")
        self.anythingllm_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        key_layout.addWidget(self.anythingllm_key_input)
        anythingllm_layout.addLayout(key_layout)

        # Workspace name
        workspace_layout = QHBoxLayout()
        workspace_layout.addWidget(QLabel("Workspace:"))
        self.anythingllm_workspace_input = QLineEdit()
        self.anythingllm_workspace_input.setPlaceholderText("default")
        workspace_layout.addWidget(self.anythingllm_workspace_input)
        workspace_layout.addStretch()
        anythingllm_layout.addLayout(workspace_layout)

        # Context length
        anythingllm_context_layout = QHBoxLayout()
        anythingllm_context_layout.addWidget(QLabel("Context Length:"))
        self.anythingllm_context_length_spin = QSpinBox()
        self.anythingllm_context_length_spin.setMinimum(2048)
        self.anythingllm_context_length_spin.setMaximum(131072)
        self.anythingllm_context_length_spin.setSingleStep(2048)
        self.anythingllm_context_length_spin.setValue(32768)
        self.anythingllm_context_length_spin.setSuffix(" tokens")
        anythingllm_context_layout.addWidget(self.anythingllm_context_length_spin)
        anythingllm_context_layout.addStretch()
        anythingllm_layout.addLayout(anythingllm_context_layout)

        # Max tokens
        anythingllm_max_tokens_layout = QHBoxLayout()
        anythingllm_max_tokens_layout.addWidget(QLabel("Max Output Tokens:"))
        self.anythingllm_max_tokens_spin = QSpinBox()
        self.anythingllm_max_tokens_spin.setMinimum(512)
        self.anythingllm_max_tokens_spin.setMaximum(8192)
        self.anythingllm_max_tokens_spin.setSingleStep(512)
        self.anythingllm_max_tokens_spin.setValue(4096)
        self.anythingllm_max_tokens_spin.setSuffix(" tokens")
        anythingllm_max_tokens_layout.addWidget(self.anythingllm_max_tokens_spin)
        anythingllm_max_tokens_layout.addStretch()
        anythingllm_layout.addLayout(anythingllm_max_tokens_layout)

        layout.addWidget(self.anythingllm_group)

        # Initial visibility
        self._on_provider_changed()

        return tab

    def _create_prompts_tab(self) -> QWidget:
        """Create AI prompts editor tab with scrollable content."""
        tab = QWidget()
        tab_layout = QVBoxLayout(tab)
        tab_layout.setContentsMargins(0, 0, 0, 0)
        tab_layout.setSpacing(0)

        # Create scrollable area for better display on smaller screens
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; }")
        
        # Content widget inside scroll area
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setSpacing(14)
        layout.setContentsMargins(0, 0, 0, 0)

        # Summarization Prompts
        summary_group = QGroupBox("📝 Summarization AI Prompts")
        summary_layout = QVBoxLayout(summary_group)
        summary_layout.setSpacing(8)

        # Detail level selector
        detail_layout = QHBoxLayout()
        detail_layout.addWidget(QLabel("Detail Level:"))
        self.summary_detail_combo = QComboBox()
        self.summary_detail_combo.addItem("Brief", "brief")
        self.summary_detail_combo.addItem("Standard", "standard")
        self.summary_detail_combo.addItem("Detailed", "detailed")
        self.summary_detail_combo.currentTextChanged.connect(
            self._on_summary_detail_changed
        )
        detail_layout.addWidget(self.summary_detail_combo)
        detail_layout.addStretch()
        summary_layout.addLayout(detail_layout)

        # Prompt editor - reduced height for better screen fit
        self.summary_prompt_edit = QTextEdit()
        self.summary_prompt_edit.setMinimumHeight(70)
        self.summary_prompt_edit.setMaximumHeight(120)
        self.summary_prompt_edit.setPlaceholderText(
            "Enter custom summarization prompt..."
        )
        summary_layout.addWidget(QLabel("Prompt:"))
        summary_layout.addWidget(self.summary_prompt_edit)

        # Built-in vs Custom selector
        summary_builtin_layout = QHBoxLayout()
        self.summary_builtin_radio = QRadioButton("Use Built-in")
        self.summary_custom_radio = QRadioButton("Use Custom")
        self.summary_builtin_radio.setChecked(True)
        self.summary_builtin_radio.toggled.connect(self._on_summary_prompt_type_changed)
        summary_builtin_layout.addWidget(self.summary_builtin_radio)
        summary_builtin_layout.addWidget(self.summary_custom_radio)
        summary_builtin_layout.addStretch()
        summary_layout.addLayout(summary_builtin_layout)

        layout.addWidget(summary_group)

        # Vision AI Prompts
        vision_group = QGroupBox("🖼️ Visual AI Prompts")
        vision_layout = QVBoxLayout(vision_group)
        vision_layout.setSpacing(8)

        # Vision type selector with descriptions
        vision_type_layout = QHBoxLayout()
        vision_type_layout.addWidget(QLabel("Vision Type:"))
        self.vision_type_combo = QComboBox()
        self.vision_type_combo.addItem("📸 Default - General screenshots", "default")
        self.vision_type_combo.addItem("💻 Code - Programming tutorials & code", "code")
        self.vision_type_combo.addItem("📊 Presentation - Slides & diagrams", "presentation")
        self.vision_type_combo.setToolTip(
            "Choose the vision analysis mode:\n"
            "• Default: Analyzes any visual content\n"
            "• Code: Focuses on code syntax and terminal output\n"
            "• Presentation: Optimized for slides, text, and diagrams"
        )
        self.vision_type_combo.currentTextChanged.connect(self._on_vision_type_changed)
        vision_type_layout.addWidget(self.vision_type_combo)
        vision_type_layout.addStretch()
        vision_layout.addLayout(vision_type_layout)

        # Vision type descriptions
        vision_type_desc = QLabel(
            "<small><b>📸 Default:</b> Analyzes any visual content, slides, UI, or demonstrations<br>"
            "<b>💻 Code:</b> Optimized for code snippets, syntax highlighting, and terminal output<br>"
            "<b>📊 Presentation:</b> Focused on slides, bullet points, charts, and text-heavy visuals</small>"
        )
        vision_type_desc.setWordWrap(True)
        vision_type_desc.setStyleSheet("color: #888; padding: 4px; border-left: 2px solid #666; margin-left: 4px; font-size: 9pt;")
        vision_layout.addWidget(vision_type_desc)

        # Vision prompt editor - reduced height
        self.vision_prompt_edit = QTextEdit()
        self.vision_prompt_edit.setMinimumHeight(70)
        self.vision_prompt_edit.setMaximumHeight(120)
        self.vision_prompt_edit.setPlaceholderText(
            "Enter custom vision analysis prompt..."
        )
        vision_layout.addWidget(QLabel("Prompt:"))
        vision_layout.addWidget(self.vision_prompt_edit)

        # Built-in vs Custom selector
        vision_builtin_layout = QHBoxLayout()
        self.vision_builtin_radio = QRadioButton("Use Built-in")
        self.vision_custom_radio = QRadioButton("Use Custom")
        self.vision_builtin_radio.setChecked(True)
        self.vision_builtin_radio.toggled.connect(self._on_vision_prompt_type_changed)
        vision_builtin_layout.addWidget(self.vision_builtin_radio)
        vision_builtin_layout.addWidget(self.vision_custom_radio)
        vision_builtin_layout.addStretch()
        vision_layout.addLayout(vision_builtin_layout)

        layout.addWidget(vision_group)

        # Key Moments Prompt
        keymoments_group = QGroupBox("⏰ Key Moments Detection Prompt")
        keymoments_layout = QVBoxLayout(keymoments_group)
        keymoments_layout.setSpacing(8)

        self.keymoments_prompt_edit = QTextEdit()
        self.keymoments_prompt_edit.setMinimumHeight(60)
        self.keymoments_prompt_edit.setMaximumHeight(100)
        keymoments_layout.addWidget(QLabel("Prompt:"))
        keymoments_layout.addWidget(self.keymoments_prompt_edit)

        # Built-in vs Custom selector
        keymoments_builtin_layout = QHBoxLayout()
        self.keymoments_builtin_radio = QRadioButton("Use Built-in")
        self.keymoments_custom_radio = QRadioButton("Use Custom")
        self.keymoments_builtin_radio.setChecked(True)
        self.keymoments_builtin_radio.toggled.connect(
            self._on_keymoments_prompt_type_changed
        )
        keymoments_builtin_layout.addWidget(self.keymoments_builtin_radio)
        keymoments_builtin_layout.addWidget(self.keymoments_custom_radio)
        keymoments_builtin_layout.addStretch()
        keymoments_layout.addLayout(keymoments_builtin_layout)

        layout.addWidget(keymoments_group)

        # Help text - compact
        help_text = QLabel(
            "<b>Prompt Variables:</b><br>"
            "• <b>Summarization:</b> Transcript text as input<br>"
            "• <b>Vision:</b> Use {context} placeholder<br>"
            "• <b>Key Moments:</b> Returns JSON with timestamps"
        )
        help_text.setWordWrap(True)
        help_text.setStyleSheet(
            "background: #252525; padding: 6px; border-radius: 4px; font-size: 10px;"
        )
        layout.addWidget(help_text)

        layout.addStretch()
        
        # Add content to scroll area
        scroll.setWidget(content)
        tab_layout.addWidget(scroll)

        return tab

    def _create_fabric_tab(self) -> QWidget:
        """Create Fabric patterns configuration tab."""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(16)

        # Description
        desc = QLabel(
            "<b>Fabric AI Patterns</b><br>"
            "Use crowdsourced prompt patterns from the Fabric community as an alternative to built-in prompts."
        )
        desc.setWordWrap(True)
        layout.addWidget(desc)

        # Enable checkbox
        self.fabric_enabled_check = QCheckBox("Enable Fabric AI patterns")
        self.fabric_enabled_check.setToolTip(
            "Toggle Fabric patterns on/off globally.\n"
            "Individual prompt types can be enabled below."
        )
        self.fabric_enabled_check.toggled.connect(self._on_fabric_enabled_changed)
        layout.addWidget(self.fabric_enabled_check)

        # Patterns directory
        patterns_group = QGroupBox("Pattern Library Location")
        patterns_layout = QVBoxLayout(patterns_group)

        patterns_dir_layout = QHBoxLayout()
        patterns_dir_layout.addWidget(QLabel("Directory:"))
        self.fabric_patterns_dir_input = QLineEdit()
        self.fabric_patterns_dir_input.setPlaceholderText("fabric_patterns")
        self.fabric_patterns_dir_input.setToolTip("Directory containing Fabric pattern subdirectories")
        patterns_dir_layout.addWidget(self.fabric_patterns_dir_input)
        self.browse_patterns_btn = QPushButton("Browse...")
        self.browse_patterns_btn.clicked.connect(self._browse_fabric_patterns)
        patterns_dir_layout.addWidget(self.browse_patterns_btn)
        patterns_layout.addLayout(patterns_dir_layout)

        # Setup button with clearer text
        setup_layout = QHBoxLayout()
        self.init_patterns_btn = QPushButton("Create Example Patterns")
        self.init_patterns_btn.setToolTip(
            "Create a patterns directory with example patterns.\n"
            "This does NOT download patterns from Fabric - see instructions below."
        )
        self.init_patterns_btn.clicked.connect(self._initialize_fabric_patterns)
        setup_layout.addWidget(self.init_patterns_btn)
        setup_layout.addStretch()
        patterns_layout.addLayout(setup_layout)

        # Status
        self.fabric_status_label = QLabel()
        self.fabric_status_label.setWordWrap(True)
        self.fabric_status_label.setStyleSheet("color: #888; padding: 8px;")
        patterns_layout.addWidget(self.fabric_status_label)

        layout.addWidget(patterns_group)

        # Selective usage options
        usage_group = QGroupBox("Enable Fabric For Specific Prompts")
        usage_layout = QVBoxLayout(usage_group)

        self.fabric_use_summary_check = QCheckBox("Summarization (all detail levels)")
        usage_layout.addWidget(self.fabric_use_summary_check)

        self.fabric_use_article_check = QCheckBox("Article generation")
        usage_layout.addWidget(self.fabric_use_article_check)

        self.fabric_use_transcript_check = QCheckBox("Transcript grouping")
        usage_layout.addWidget(self.fabric_use_transcript_check)

        self.fabric_use_vision_check = QCheckBox("Vision/Screenshot analysis")
        usage_layout.addWidget(self.fabric_use_vision_check)

        self.fabric_use_keymoments_check = QCheckBox("Key moments detection")
        usage_layout.addWidget(self.fabric_use_keymoments_check)

        usage_help = QLabel(
            "<small>Unchecked items will continue using Media-Flayer's built-in prompts</small>"
        )
        usage_help.setStyleSheet("color: #888; padding: 4px;")
        usage_layout.addWidget(usage_help)

        layout.addWidget(usage_group)

        # Instructions
        instructions_group = QGroupBox("How to Add Fabric Patterns")
        instructions_layout = QVBoxLayout(instructions_group)

        instructions = QLabel(
            "<b>1. Clone the official Fabric repository:</b><br>"
            "<code>git clone https://github.com/danielmiessler/fabric.git</code><br><br>"
            "<b>2. Copy patterns you want to use:</b><br>"
            "<code>cp -r fabric/patterns/summarize fabric_patterns/</code><br>"
            "<code>cp -r fabric/patterns/extract_wisdom fabric_patterns/</code><br><br>"
            "<b>3. Restart Media-Flayer or click Settings to reload</b><br><br>"
            "More info: <a href='https://github.com/danielmiessler/fabric'>github.com/danielmiessler/fabric</a>"
        )
        instructions.setOpenExternalLinks(True)
        instructions.setWordWrap(True)
        instructions.setTextFormat(Qt.TextFormat.RichText)
        instructions_layout.addWidget(instructions)

        layout.addWidget(instructions_group)

        layout.addStretch()

        return tab

    def _create_processing_tab(self) -> QWidget:
        """Create processing settings tab."""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(16)

        # Output Format settings
        mode_group = QGroupBox("🎨 Output Format (How Results Are Displayed)")
        mode_layout = QVBoxLayout(mode_group)

        # Explanation
        mode_explain = QLabel(
            "<small>⚠️ <b>This controls the interface format, not what gets generated.</b> "
            "All AI analysis happens regardless of format choice.</small>"
        )
        mode_explain.setWordWrap(True)
        mode_explain.setStyleSheet("color: #FF9800; padding: 4px;")
        mode_layout.addWidget(mode_explain)

        # Output format as radio buttons (can't be both at once)
        self.output_mode_combo = QComboBox()
        self.output_mode_combo.addItem("📰 Article Mode - Professional news-style article with sections", "article")
        self.output_mode_combo.addItem("📋 Summary Mode - Structured bullet points and key moments", "summary")
        self.output_mode_combo.setToolTip("Select how the AI analysis results are formatted for display")
        mode_layout.addWidget(self.output_mode_combo)

        mode_desc = QLabel(
            "<b>📰 Article Mode:</b> Transforms transcript into a polished news article with headline, sections, and inline graphics.<br>"
            "<b>📋 Summary Mode:</b> Creates structured summary with key points, topics, and grouped transcript sections for quick scanning."
        )
        mode_desc.setWordWrap(True)
        mode_desc.setStyleSheet("color: #888; padding: 8px; border-left: 3px solid #666; margin-left: 4px;")
        mode_layout.addWidget(mode_desc)

        layout.addWidget(mode_group)

        # Processing toggles
        toggles_group = QGroupBox("✨ Analysis Features (What Gets Generated)")
        toggles_layout = QVBoxLayout(toggles_group)

        self.enable_screenshots_check = QCheckBox("📸 Extract Screenshots")
        self.enable_screenshots_check.setChecked(True)
        self.enable_screenshots_check.setToolTip("Capture key visual moments from the video")
        toggles_layout.addWidget(self.enable_screenshots_check)

        self.enable_vision_check = QCheckBox("🤖 AI Vision Analysis")
        self.enable_vision_check.setChecked(False)
        self.enable_vision_check.setToolTip("Use AI to describe what's shown in screenshots (requires vision-capable model)")
        toggles_layout.addWidget(self.enable_vision_check)

        self.enable_key_moments_check = QCheckBox("⏱️ Detect Key Moments")
        self.enable_key_moments_check.setChecked(False)
        self.enable_key_moments_check.setToolTip("Identify important timestamps throughout the video")
        toggles_layout.addWidget(self.enable_key_moments_check)

        layout.addWidget(toggles_group)

        # Summary settings (for summary mode)
        summary_group = QGroupBox("Summary Mode Settings")
        summary_layout = QFormLayout(summary_group)

        self.detail_level_combo = QComboBox()
        self.detail_level_combo.addItem("Brief (2-3 sentences)", "brief")
        self.detail_level_combo.addItem(
            "Standard (4-6 sentences, 8-15 key points)", "standard"
        )
        self.detail_level_combo.addItem(
            "Detailed (6-10 sentences, 10-20 key points)", "detailed"
        )
        summary_layout.addRow("Detail Level:", self.detail_level_combo)

        self.max_moments_spin = QSpinBox()
        self.max_moments_spin.setRange(5, 50)
        self.max_moments_spin.setValue(25)
        summary_layout.addRow("Max Key Moments:", self.max_moments_spin)

        layout.addWidget(summary_group)

        # Screenshot settings
        screenshot_group = QGroupBox("Screenshot Settings")
        screenshot_layout = QFormLayout(screenshot_group)

        self.screenshot_count_spin = QSpinBox()
        self.screenshot_count_spin.setRange(1, 20)
        self.screenshot_count_spin.setValue(5)
        self.screenshot_count_spin.setToolTip(
            "Number of screenshots to capture per video.\n"
            "More screenshots = better coverage but slower processing.\n"
            "Recommended: 3-7 for most videos"
        )
        screenshot_layout.addRow("Screenshot Count:", self.screenshot_count_spin)

        self.screenshot_quality_spin = QSpinBox()
        self.screenshot_quality_spin.setRange(1, 10)
        self.screenshot_quality_spin.setValue(2)
        self.screenshot_quality_spin.setToolTip("1 = best quality (largest file), 10 = smallest file")
        screenshot_layout.addRow("Quality (1-10):", self.screenshot_quality_spin)

        self.enable_quality_filter_check = QCheckBox("Filter low-quality screenshots")
        self.enable_quality_filter_check.setChecked(True)
        self.enable_quality_filter_check.setToolTip(
            "Automatically reject screenshots that are:\n"
            "• All white or all black\n"
            "• Blurry or low contrast\n"
            "• Scene transitions\n"
            "Additional screenshots will be captured if needed"
        )
        screenshot_layout.addRow("Quality Filter:", self.enable_quality_filter_check)

        self.context_window_spin = QSpinBox()
        self.context_window_spin.setRange(10, 120)
        self.context_window_spin.setValue(30)
        self.context_window_spin.setSuffix(" seconds")
        self.context_window_spin.setToolTip("Seconds of transcript context to use for vision analysis")
        screenshot_layout.addRow("Context Window:", self.context_window_spin)

        layout.addWidget(screenshot_group)
        layout.addStretch()

        return tab

    def _create_export_tab(self) -> QWidget:
        """Create export settings tab."""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(16)

        # Obsidian settings
        obsidian_group = QGroupBox("Obsidian Export")
        obsidian_layout = QVBoxLayout(obsidian_group)

        vault_layout = QHBoxLayout()
        vault_layout.addWidget(QLabel("Vault Path:"))
        self.obsidian_vault_input = QLineEdit()
        self.obsidian_vault_input.setPlaceholderText(
            "Select your Obsidian vault folder"
        )
        vault_layout.addWidget(self.obsidian_vault_input)
        self.browse_vault_btn = QPushButton("Browse...")
        self.browse_vault_btn.clicked.connect(self._browse_obsidian_vault)
        vault_layout.addWidget(self.browse_vault_btn)
        obsidian_layout.addLayout(vault_layout)

        layout.addWidget(obsidian_group)

        # Content settings
        content_group = QGroupBox("Export Content")
        content_layout = QVBoxLayout(content_group)
        content_layout.setSpacing(8)

        self.include_transcript_check = QCheckBox("Include full transcript in exports")
        self.include_transcript_check.setChecked(True)
        content_layout.addWidget(self.include_transcript_check)

        self.include_summary_check = QCheckBox("Include AI summary")
        self.include_summary_check.setChecked(True)
        content_layout.addWidget(self.include_summary_check)

        self.include_article_check = QCheckBox("Include generated article")
        self.include_article_check.setChecked(True)
        content_layout.addWidget(self.include_article_check)

        self.include_screenshots_check = QCheckBox(
            "Include screenshot images in exports"
        )
        self.include_screenshots_check.setChecked(True)
        content_layout.addWidget(self.include_screenshots_check)

        self.include_keymoments_check = QCheckBox("Include key moments timestamps")
        self.include_keymoments_check.setChecked(False)
        content_layout.addWidget(self.include_keymoments_check)

        self.include_metadata_check = QCheckBox("Include video metadata")
        self.include_metadata_check.setChecked(False)
        content_layout.addWidget(self.include_metadata_check)

        layout.addWidget(content_group)

        # OneNote settings
        onenote_group = QGroupBox("OneNote Export")
        onenote_layout = QVBoxLayout(onenote_group)

        # Info
        info = QLabel(
            "<b>Export to Microsoft OneNote</b><br>"
            "Videos can be exported directly to your OneNote notebook.<br>"
            "<small>API token is optional - without it, HTML files are saved for manual import.</small>"
        )
        info.setWordWrap(True)
        onenote_layout.addWidget(info)

        # Notebook name
        notebook_layout = QHBoxLayout()
        notebook_layout.addWidget(QLabel("Notebook Name:"))
        self.onenote_notebook_input = QLineEdit()
        self.onenote_notebook_input.setPlaceholderText("Media-Flayer")
        notebook_layout.addWidget(self.onenote_notebook_input)
        notebook_layout.addStretch()
        onenote_layout.addLayout(notebook_layout)

        # Section name
        section_layout = QHBoxLayout()
        section_layout.addWidget(QLabel("Section Name:"))
        self.onenote_section_input = QLineEdit()
        self.onenote_section_input.setPlaceholderText("Videos")
        section_layout.addWidget(self.onenote_section_input)
        section_layout.addStretch()
        onenote_layout.addLayout(section_layout)

        # API Token
        token_layout = QHBoxLayout()
        token_layout.addWidget(QLabel("API Token:"))
        self.onenote_token_input = QLineEdit()
        self.onenote_token_input.setPlaceholderText("Leave empty for manual HTML export mode")
        self.onenote_token_input.setEchoMode(QLineEdit.EchoMode.Password)
        token_layout.addWidget(self.onenote_token_input)
        token_layout.addStretch()
        onenote_layout.addLayout(token_layout)

        # Help text
        help_text = QLabel(
            "<b>Getting an API Token (optional):</b><br>"
            "1. Visit <a href='https://dev.microsoft.com/'>Microsoft Developer Portal</a><br>"
            "2. Create an app registration and get OAuth token<br>"
            "3. Paste the token above for automatic OneNote sync<br>"
            "4. Without token: exports save as HTML in ~/.config/media-flayer/onenote_exports/"
        )
        help_text.setOpenExternalLinks(True)
        help_text.setWordWrap(True)
        help_text.setStyleSheet("font-size: 9pt; color: #888;")
        onenote_layout.addWidget(help_text)

        layout.addWidget(onenote_group)
        layout.addStretch()

        return tab

    def _create_youtube_tab(self) -> QWidget:
        """Create YouTube settings tab."""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(16)

        # Cookie settings group
        cookie_group = QGroupBox("Cookie Settings (for bot detection bypass)")
        cookie_layout = QVBoxLayout(cookie_group)

        # Description
        desc = QLabel(
            "If YouTube blocks requests with 'Sign in to confirm you're not a bot', "
            "you can use cookies from your browser to authenticate."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #888888; margin-bottom: 8px;")
        cookie_layout.addWidget(desc)

        # Browser cookie extraction
        browser_layout = QHBoxLayout()
        browser_layout.addWidget(QLabel("Extract cookies from browser:"))
        self.browser_combo = QComboBox()
        self.browser_combo.addItem("None (disabled)", "")
        self.browser_combo.addItem("Chrome", "chrome")
        self.browser_combo.addItem("Firefox", "firefox")
        self.browser_combo.addItem("Edge", "edge")
        self.browser_combo.addItem("Brave", "brave")
        self.browser_combo.addItem("Opera", "opera")
        self.browser_combo.setMinimumWidth(150)
        browser_layout.addWidget(self.browser_combo)
        browser_layout.addStretch()
        cookie_layout.addLayout(browser_layout)

        # Or use cookie file
        or_label = QLabel("- OR -")
        or_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        or_label.setStyleSheet("color: #666666; margin: 8px 0;")
        cookie_layout.addWidget(or_label)

        # Cookie file
        file_layout = QHBoxLayout()
        file_layout.addWidget(QLabel("Cookie file (Netscape format):"))
        self.cookie_file_input = QLineEdit()
        self.cookie_file_input.setPlaceholderText("Path to cookies.txt file")
        file_layout.addWidget(self.cookie_file_input)
        self.browse_cookie_btn = QPushButton("Browse...")
        self.browse_cookie_btn.clicked.connect(self._browse_cookie_file)
        file_layout.addWidget(self.browse_cookie_btn)
        cookie_layout.addLayout(file_layout)

        # Help text
        help_text = QLabel(
            "<b>How to export cookies:</b><br>"
            "1. Install a browser extension like 'Get cookies.txt LOCALLY'<br>"
            "2. Go to youtube.com while logged in<br>"
            "3. Export cookies to a .txt file<br>"
            "4. Select that file above"
        )
        help_text.setWordWrap(True)
        help_text.setStyleSheet(
            "background: #252525; padding: 8px; border-radius: 4px; margin-top: 8px;"
        )
        cookie_layout.addWidget(help_text)

        layout.addWidget(cookie_group)
        layout.addStretch()

        return tab

    def _on_provider_changed(self):
        """Handle provider radio button changes."""
        is_ollama = self.ollama_radio.isChecked()
        self.ollama_group.setVisible(is_ollama)
        self.anythingllm_group.setVisible(not is_ollama)
        self.selected_provider = "ollama" if is_ollama else "anythingllm"

    def _on_summary_detail_changed(self):
        """Handle summary detail level change."""
        detail = self.summary_detail_combo.currentData()
        if self.summary_builtin_radio.isChecked():
            prompt = self.prompts["summary"].get(detail, "")
            self.summary_prompt_edit.setPlainText(prompt)

    def _on_vision_type_changed(self):
        """Handle vision type change."""
        vision_type = self.vision_type_combo.currentData()
        if self.vision_builtin_radio.isChecked():
            prompt = self.prompts["vision"].get(vision_type, "")
            self.vision_prompt_edit.setPlainText(prompt)

    def _on_summary_prompt_type_changed(self):
        """Handle summary prompt type change."""
        is_custom = self.summary_custom_radio.isChecked()
        self.summary_prompt_edit.setEnabled(is_custom)
        self.summary_detail_combo.setEnabled(not is_custom)

        if not is_custom:
            self._on_summary_detail_changed()

    def _on_vision_prompt_type_changed(self):
        """Handle vision prompt type change."""
        is_custom = self.vision_custom_radio.isChecked()
        self.vision_prompt_edit.setEnabled(is_custom)
        self.vision_type_combo.setEnabled(not is_custom)

        if not is_custom:
            self._on_vision_type_changed()

    def _on_keymoments_prompt_type_changed(self):
        """Handle key moments prompt type change."""
        is_custom = self.keymoments_custom_radio.isChecked()
        self.keymoments_prompt_edit.setEnabled(is_custom)

        if not is_custom:
            prompt = self.prompts.get("key_moments", "")
            self.keymoments_prompt_edit.setPlainText(prompt)

    def _check_ollama(self):
        """Check Ollama availability."""
        self.ollama_status.setText("Checking Ollama...")
        self.ollama_status.setStyleSheet("color: #888;")
        self.refresh_btn.setEnabled(False)

        self._worker = ModelCheckWorker()
        self._worker.finished.connect(self._on_ollama_check_complete)
        self._worker.start()

    def _on_ollama_check_complete(self, is_available: bool, models: list):
        """Handle Ollama check completion."""
        self.refresh_btn.setEnabled(True)
        self._available_models = models

        if is_available:
            if models:
                self.ollama_status.setText(
                    f"✓ Ollama is running ({len(models)} models available)"
                )
                self.ollama_status.setStyleSheet("color: #4CAF50;")

                # Populate model combo boxes
                self._populate_model_combos(models)

                # Show available models
                model_list = ", ".join(models[:10])
                if len(models) > 10:
                    model_list += f" ... and {len(models) - 10} more"
                self.available_models_label.setText(f"Available models: {model_list}")
                self.available_models_label.setStyleSheet("color: #4CAF50; padding: 4px; font-size: 10px;")
            else:
                self.ollama_status.setText(
                    "⚠ Ollama is running but no models installed"
                )
                self.ollama_status.setStyleSheet("color: #FF9800;")
                self.available_models_label.setText("No models found. Install with: ollama pull llama3.1:8b")
        else:
            self.ollama_status.setText(
                "✗ Ollama is not running. Start with: ollama serve"
            )
            self.ollama_status.setStyleSheet("color: #f44336;")
            self.available_models_label.setText("Connect to Ollama to see available models")

    def _populate_model_combos(self, models: list):
        """Populate model combo boxes with available models."""
        # Clear existing
        self.text_model_combo.clear()
        self.vision_model_combo.clear()

        # Add all available models to both combos
        for model in models:
            self.text_model_combo.addItem(model, model)
            self.vision_model_combo.addItem(model, model)

        # Restore selections from saved settings
        if hasattr(self, '_saved_text_model') and self._saved_text_model:
            idx = self.text_model_combo.findData(self._saved_text_model)
            if idx >= 0:
                self.text_model_combo.setCurrentIndex(idx)

        if hasattr(self, '_saved_vision_model') and self._saved_vision_model:
            idx = self.vision_model_combo.findData(self._saved_vision_model)
            if idx >= 0:
                self.vision_model_combo.setCurrentIndex(idx)

        # Show initial info
        self._on_text_model_changed()
        self._on_vision_model_changed()

    def _on_text_model_changed(self):
        """Handle text model selection change."""
        model_name = self.text_model_combo.currentData()
        if not model_name or not self.selected_provider == "ollama":
            self.text_model_info_label.setText("")
            return

        try:
            info = self.llm_client.get_model_info(model_name)
            msg_parts = []

            if info.get("recommendation") == "Large":
                msg_parts.append("⚠️ Large model")
            elif info.get("recommendation") == "Small":
                msg_parts.append("⚠️ Small model - lower quality")
            elif info.get("recommendation") == "Optimal":
                msg_parts.append("✓ Optimal for text")

            if info.get("parameter_size") != "unknown":
                msg_parts.append(f"({info['parameter_size']})")

            if info.get("warning"):
                msg_parts.append(f"• {info['warning']}")

            self.text_model_info_label.setText(" ".join(msg_parts))
        except Exception:
            self.text_model_info_label.setText("")

    def _on_vision_model_changed(self):
        """Handle vision model selection change."""
        model_name = self.vision_model_combo.currentData()
        if not model_name or not self.selected_provider == "ollama":
            self.vision_model_info_label.setText("")
            return

        try:
            info = self.llm_client.get_model_info(model_name)
            msg_parts = []

            if not info.get("is_vision"):
                msg_parts.append("⚠️ Not a vision model - may not analyze images")
            else:
                msg_parts.append("✓ Vision capable")

            if info.get("parameter_size") != "unknown":
                msg_parts.append(f"({info['parameter_size']})")

            if info.get("warning"):
                msg_parts.append(f"• {info['warning']}")

            if not info.get("is_vision"):
                msg_parts.append("Consider: minicpm-v, llava, llama3.2-vision")

            self.vision_model_info_label.setText(" ".join(msg_parts))
        except Exception:
            self.vision_model_info_label.setText("")

        # Restore selections if they exist in the list
        if current_text:
            index = self.text_model_combo.findData(current_text)
            if index >= 0:
                self.text_model_combo.setCurrentIndex(index)

        if current_vision:
            index = self.vision_model_combo.findData(current_vision)
            if index >= 0:
                self.vision_model_combo.setCurrentIndex(index)

    def _browse_cookie_file(self):
        """Browse for cookie file."""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Cookie File",
            "",
            "Text Files (*.txt);;All Files (*.*)",
        )
        if file_path:
            self.cookie_file_input.setText(file_path)

    def _browse_obsidian_vault(self):
        """Browse for Obsidian vault folder."""
        folder = QFileDialog.getExistingDirectory(
            self,
            "Select Obsidian Vault",
            "",
        )
        if folder:
            self.obsidian_vault_input.setText(folder)

    def _browse_fabric_patterns(self):
        """Browse for Fabric patterns directory."""
        folder = QFileDialog.getExistingDirectory(
            self,
            "Select Fabric Patterns Directory",
            "",
        )
        if folder:
            self.fabric_patterns_dir_input.setText(folder)
            # Reload adapter with new directory
            self.fabric_adapter = FabricPatternAdapter(Path(folder))
            self._update_fabric_status()

    def _initialize_fabric_patterns(self):
        """Initialize Fabric patterns directory with examples."""
        patterns_dir = self.fabric_patterns_dir_input.text() or "fabric_patterns"

        try:
            FabricPatternAdapter.create_default_patterns_dir(Path(patterns_dir))
            # Reload adapter
            self.fabric_adapter = FabricPatternAdapter(Path(patterns_dir))
            self._update_fabric_status()

            QMessageBox.information(
                self,
                "Example Patterns Created",
                f"✓ Created local patterns directory at: {patterns_dir}\n\n"
                "This created example patterns and a README to get you started.\n\n"
                "To use official Fabric patterns:\n"
                "1. Clone the Fabric repository (see instructions in Fabric Patterns tab)\n"
                "2. Copy the patterns you want into this directory\n"
                "3. Restart Media-Flayer or reopen Settings"
            )
        except Exception as e:
            QMessageBox.warning(
                self,
                "Failed to Create Patterns Directory",
                f"Could not create patterns directory:\n{e}\n\n"
                "Make sure you have write permissions to the selected location."
            )

    def _on_fabric_enabled_changed(self):
        """Handle Fabric enabled checkbox toggle."""
        # Only proceed if Fabric tab is enabled
        if not hasattr(self, 'fabric_enabled_check'):
            return

        enabled = self.fabric_enabled_check.isChecked()

        # Enable/disable Fabric-related controls
        self.fabric_patterns_dir_input.setEnabled(enabled)
        self.browse_patterns_btn.setEnabled(enabled)
        self.init_patterns_btn.setEnabled(enabled)
        self.fabric_use_summary_check.setEnabled(enabled)
        self.fabric_use_article_check.setEnabled(enabled)
        self.fabric_use_transcript_check.setEnabled(enabled)
        self.fabric_use_vision_check.setEnabled(enabled)
        self.fabric_use_keymoments_check.setEnabled(enabled)

        if enabled:
            self._update_fabric_status()

    def _update_fabric_status(self):
        """Update Fabric status label with current pattern information."""
        if self.fabric_adapter.is_available():
            patterns = self.fabric_adapter.list_patterns()
            self.fabric_status_label.setText(
                f"✓ {len(patterns)} Fabric pattern(s) loaded: {', '.join(patterns[:5])}"
                + ("..." if len(patterns) > 5 else "")
            )
            self.fabric_status_label.setStyleSheet("color: #4CAF50; padding: 4px;")
        else:
            self.fabric_status_label.setText(
                "⚠ No Fabric patterns found. Click 'Initialize' to create default patterns."
            )
            self.fabric_status_label.setStyleSheet("color: #FF9800; padding: 4px;")

    def _load_settings(self):
        """Load current settings into UI."""
        # LLM provider settings
        llm_settings = self.settings.get("llm", {})
        provider = llm_settings.get("provider", "ollama")
        if provider == "ollama":
            self.ollama_radio.setChecked(True)
        else:
            self.anythingllm_radio.setChecked(True)

        # Ollama settings
        ollama_settings = llm_settings.get("ollama", {})
        self.ollama_url_input.setText(
            ollama_settings.get("base_url", "http://localhost:11434")
        )

        # Note: Text and vision models are loaded in _populate_model_combos()
        # after Ollama models are fetched, to ensure they're available in the combo boxes
        
        # Store for later use in _populate_model_combos
        self._saved_text_model = ollama_settings.get("text_model", "llama3.1:8b")
        self._saved_vision_model = ollama_settings.get("vision_model", "minicpm-v")

        # Set context length and max tokens
        self.context_length_spin.setValue(ollama_settings.get("context_length", 32768))
        self.max_tokens_spin.setValue(ollama_settings.get("max_tokens", 4096))

        # AnythingLLM settings
        anythingllm_settings = llm_settings.get("anythingllm", {})
        self.anythingllm_url_input.setText(
            anythingllm_settings.get("base_url", "http://localhost:3001/api")
        )
        self.anythingllm_key_input.setText(anythingllm_settings.get("api_key", ""))
        self.anythingllm_workspace_input.setText(
            anythingllm_settings.get("workspace", "default")
        )
        self.anythingllm_context_length_spin.setValue(
            anythingllm_settings.get("context_length", 32768)
        )
        self.anythingllm_max_tokens_spin.setValue(
            anythingllm_settings.get("max_tokens", 4096)
        )

        # YouTube settings
        yt_settings = self.settings.get("youtube", {})
        browser = yt_settings.get("cookies_from_browser", "")
        index = self.browser_combo.findData(browser)
        if index >= 0:
            self.browser_combo.setCurrentIndex(index)
        self.cookie_file_input.setText(yt_settings.get("cookies_file", ""))

        # Processing settings
        proc_settings = self.settings.get("processing", {})

        # Output mode
        output_mode = proc_settings.get("output_mode", "article")
        index = self.output_mode_combo.findData(output_mode)
        if index >= 0:
            self.output_mode_combo.setCurrentIndex(index)

        # Processing toggles
        self.enable_screenshots_check.setChecked(
            proc_settings.get("enable_screenshots", True)
        )
        self.enable_vision_check.setChecked(
            proc_settings.get("enable_vision_analysis", False)
        )
        self.enable_key_moments_check.setChecked(
            proc_settings.get("enable_key_moments", False)
        )

        detail = proc_settings.get("detail_level", "standard")
        index = self.detail_level_combo.findData(detail)
        if index >= 0:
            self.detail_level_combo.setCurrentIndex(index)
        self.max_moments_spin.setValue(proc_settings.get("max_key_moments", 25))
        self.screenshot_count_spin.setValue(proc_settings.get("screenshot_count", 5))
        self.screenshot_quality_spin.setValue(
            proc_settings.get("screenshot_quality", 2)
        )
        self.enable_quality_filter_check.setChecked(
            proc_settings.get("enable_quality_filter", True)
        )
        self.context_window_spin.setValue(
            proc_settings.get("context_window_seconds", 30)
        )

        # Export settings
        export_settings = self.settings.get("export", {})
        self.obsidian_vault_input.setText(export_settings.get("obsidian_vault", ""))
        self.include_transcript_check.setChecked(
            export_settings.get("include_transcript", True)
        )
        self.include_summary_check.setChecked(
            export_settings.get("include_summary", True)
        )
        self.include_article_check.setChecked(
            export_settings.get("include_article", True)
        )
        self.include_screenshots_check.setChecked(
            export_settings.get("include_screenshots", True)
        )
        self.include_keymoments_check.setChecked(
            export_settings.get("include_keymoments", False)
        )
        self.include_metadata_check.setChecked(
            export_settings.get("include_metadata", False)
        )

        # OneNote settings
        onenote_settings = export_settings.get("onenote", {})
        self.onenote_notebook_input.setText(
            onenote_settings.get("notebook_name", "Media-Flayer")
        )
        self.onenote_section_input.setText(
            onenote_settings.get("section_name", "Videos")
        )
        self.onenote_token_input.setText(onenote_settings.get("api_token", ""))

        # Load prompts
        self._load_prompt_settings()

        # Fabric settings (only if Fabric tab is enabled)
        if hasattr(self, 'fabric_enabled_check'):
            fabric_settings = self.settings.get("fabric", {})
            self.fabric_enabled_check.setChecked(fabric_settings.get("enabled", False))
            self.fabric_patterns_dir_input.setText(fabric_settings.get("patterns_dir", "fabric_patterns"))

            use_for_prompts = fabric_settings.get("use_for_prompts", {})
            self.fabric_use_summary_check.setChecked(use_for_prompts.get("summary", False))
            self.fabric_use_article_check.setChecked(use_for_prompts.get("article", False))
            self.fabric_use_transcript_check.setChecked(use_for_prompts.get("transcript_grouping", False))
            self.fabric_use_vision_check.setChecked(use_for_prompts.get("vision", False))
            self.fabric_use_keymoments_check.setChecked(use_for_prompts.get("key_moments", False))

            # Trigger initial state update
            self._on_fabric_enabled_changed()

    def _load_prompt_settings(self):
        """Load prompt settings into UI."""
        # Load prompt UI state settings
        prompt_settings = self.settings.get("prompts", {})
        
        # Set summary detail level
        detail = prompt_settings.get("summary_detail") or self.settings.get("processing", {}).get("detail_level", "standard")
        index = self.summary_detail_combo.findData(detail)
        if index >= 0:
            self.summary_detail_combo.setCurrentIndex(index)

        # Set summary built-in vs custom
        if prompt_settings.get("summary_use_custom", False):
            self.summary_custom_radio.setChecked(True)
        else:
            self.summary_builtin_radio.setChecked(True)

        # Load summary prompt
        self._on_summary_detail_changed()

        # Set vision type combo
        vision_type = prompt_settings.get("vision_type", "default")
        index = self.vision_type_combo.findData(vision_type)
        if index >= 0:
            self.vision_type_combo.setCurrentIndex(index)
        
        # Set vision built-in vs custom radio buttons
        if prompt_settings.get("vision_use_custom", False):
            self.vision_custom_radio.setChecked(True)
        else:
            self.vision_builtin_radio.setChecked(True)
        
        # Load the appropriate vision prompt content
        self._on_vision_type_changed()

        # Set key moments built-in vs custom
        if prompt_settings.get("keymoments_use_custom", False):
            self.keymoments_custom_radio.setChecked(True)
        else:
            self.keymoments_builtin_radio.setChecked(True)

        # Load key moments prompt
        keymoments_prompt = self.prompts.get("key_moments", "")
        self.keymoments_prompt_edit.setPlainText(keymoments_prompt)

    def _on_save(self):
        """Save settings and close dialog."""
        # LLM provider settings
        self.settings.setdefault("llm", {})
        self.settings["llm"]["provider"] = self.selected_provider

        if self.selected_provider == "ollama":
            self.settings["llm"]["ollama"] = {
                "base_url": self.ollama_url_input.text() or "http://localhost:11434",
                "text_model": self.text_model_combo.currentData() or "llama3.1:8b",
                "vision_model": self.vision_model_combo.currentData() or "minicpm-v",
                "context_length": self.context_length_spin.value(),
                "max_tokens": self.max_tokens_spin.value(),
            }
        else:
            self.settings["llm"]["anythingllm"] = {
                "base_url": self.anythingllm_url_input.text()
                or "http://localhost:3001/api",
                "api_key": self.anythingllm_key_input.text(),
                "workspace": self.anythingllm_workspace_input.text() or "default",
                "context_length": self.anythingllm_context_length_spin.value(),
                "max_tokens": self.anythingllm_max_tokens_spin.value(),
            }

        # YouTube settings
        self.settings.setdefault("youtube", {})
        self.settings["youtube"]["cookies_from_browser"] = (
            self.browser_combo.currentData()
        )
        self.settings["youtube"]["cookies_file"] = self.cookie_file_input.text()

        # Processing settings
        self.settings.setdefault("processing", {})
        self.settings["processing"]["output_mode"] = (
            self.output_mode_combo.currentData()
        )
        self.settings["processing"]["enable_screenshots"] = (
            self.enable_screenshots_check.isChecked()
        )
        self.settings["processing"]["enable_vision_analysis"] = (
            self.enable_vision_check.isChecked()
        )
        self.settings["processing"]["enable_key_moments"] = (
            self.enable_key_moments_check.isChecked()
        )
        self.settings["processing"]["detail_level"] = (
            self.detail_level_combo.currentData()
        )
        self.settings["processing"]["max_key_moments"] = self.max_moments_spin.value()
        self.settings["processing"]["screenshot_count"] = self.screenshot_count_spin.value()
        self.settings["processing"]["screenshot_quality"] = (
            self.screenshot_quality_spin.value()
        )
        self.settings["processing"]["enable_quality_filter"] = (
            self.enable_quality_filter_check.isChecked()
        )
        self.settings["processing"]["context_window_seconds"] = (
            self.context_window_spin.value()
        )

        # Export settings
        self.settings.setdefault("export", {})
        self.settings["export"]["obsidian_vault"] = self.obsidian_vault_input.text()
        self.settings["export"]["include_transcript"] = (
            self.include_transcript_check.isChecked()
        )
        self.settings["export"]["include_summary"] = (
            self.include_summary_check.isChecked()
        )
        self.settings["export"]["include_article"] = (
            self.include_article_check.isChecked()
        )
        self.settings["export"]["include_screenshots"] = (
            self.include_screenshots_check.isChecked()
        )
        self.settings["export"]["include_keymoments"] = (
            self.include_keymoments_check.isChecked()
        )
        self.settings["export"]["include_metadata"] = (
            self.include_metadata_check.isChecked()
        )

        # OneNote settings
        self.settings["export"]["onenote"] = {
            "notebook_name": self.onenote_notebook_input.text() or "Media-Flayer",
            "section_name": self.onenote_section_input.text() or "Videos",
            "api_token": self.onenote_token_input.text(),
        }
        
        # Prompt settings (for persistence of summary/vision/keymoments UI state)
        self.settings.setdefault("prompts", {})
        self.settings["prompts"]["summary_detail"] = self.summary_detail_combo.currentData()
        self.settings["prompts"]["summary_use_custom"] = self.summary_custom_radio.isChecked()
        self.settings["prompts"]["keymoments_use_custom"] = self.keymoments_custom_radio.isChecked()

        # Save prompts
        self._save_prompts()

        # Fabric settings (only if Fabric tab is enabled)
        if hasattr(self, 'fabric_enabled_check'):
            self.settings.setdefault("fabric", {})
            self.settings["fabric"]["enabled"] = self.fabric_enabled_check.isChecked()
            self.settings["fabric"]["patterns_dir"] = self.fabric_patterns_dir_input.text() or "fabric_patterns"
            self.settings["fabric"]["use_for_prompts"] = {
                "summary": self.fabric_use_summary_check.isChecked(),
                "article": self.fabric_use_article_check.isChecked(),
                "transcript_grouping": self.fabric_use_transcript_check.isChecked(),
                "vision": self.fabric_use_vision_check.isChecked(),
                "key_moments": self.fabric_use_keymoments_check.isChecked(),
            }

        self.accept()

    def _save_prompts(self):
        """Save custom prompts to file."""
        try:
            # Update prompts with custom values
            if self.summary_custom_radio.isChecked():
                detail = self.summary_detail_combo.currentData()
                self.prompts["summary"][detail] = self.summary_prompt_edit.toPlainText()

            if self.vision_custom_radio.isChecked():
                vision_type = self.vision_type_combo.currentData()
                self.prompts["vision"][vision_type] = (
                    self.vision_prompt_edit.toPlainText()
                )
            
            # Save vision settings to main settings dict for persistence
            self.settings.setdefault("prompts", {})
            self.settings["prompts"]["vision_type"] = self.vision_type_combo.currentData()
            self.settings["prompts"]["vision_use_custom"] = self.vision_custom_radio.isChecked()

            if self.keymoments_custom_radio.isChecked():
                self.prompts["key_moments"] = self.keymoments_prompt_edit.toPlainText()

            # Save to file
            self.prompts_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.prompts_file, "w", encoding="utf-8") as f:
                json.dump(self.prompts, f, indent=2, ensure_ascii=False)

        except Exception as e:
            QMessageBox.warning(self, "Warning", f"Failed to save prompts: {e}")

    def _on_download_model(self):
        """Open dialog to download a model."""
        models = OllamaClient.get_recommended_text_models() + OllamaClient.get_recommended_vision_models()
        model_names = [m["name"] for m in models]
        model_names.append("(custom model name)")
        
        model_dialog = QMessageBox(self)
        model_dialog.setWindowTitle("Download Model")
        model_dialog.setText("Enter model name or choose from recommendations:")
        model_dialog.setStandardButtons(QMessageBox.Cancel)
        
        # Create custom input dialog with combo
        from PySide6.QtWidgets import QInputDialog
        model_name, ok = QInputDialog.getItem(
            self,
            "Download Model",
            "Select or enter model name (e.g., llama3.1:8b, minicpm-v):",
            model_names,
            0,
            True
        )
        
        if ok and model_name and model_name != "(custom model name)":
            self._open_model_download_terminal(model_name)

    def _open_model_download_terminal(self, model_name: str):
        """Open terminal window to download model."""
        try:
            cmd = f"ollama pull {model_name}"
            
            if platform.system() == "Windows":
                # Windows: use PowerShell
                subprocess.Popen(
                    ["powershell", "-Command", f"& {{ollama pull '{model_name}'}}"],
                    creationflags=subprocess.CREATE_NEW_CONSOLE
                )
            elif platform.system() == "Darwin":
                # macOS: use Terminal
                subprocess.Popen(["open", "-a", "Terminal", "-n", "--args", "-c", cmd])
            else:
                # Linux: try various terminal emulators
                for term in ["gnome-terminal", "konsole", "xterm", "xfce4-terminal"]:
                    try:
                        subprocess.Popen([term, "-e", f"bash -c 'ollama pull {model_name}; read'"])
                        return
                    except FileNotFoundError:
                        continue
                # If no terminal found, just show the command
                QMessageBox.information(
                    self,
                    "Model Download",
                    f"Run this command in a terminal:\n\n{cmd}\n\nThen refresh models in Settings."
                )
        except Exception as e:
            QMessageBox.warning(
                self,
                "Error",
                f"Failed to open terminal:\n{str(e)}\n\nRun manually: ollama pull {model_name}"
            )

    def _on_show_recommendations(self):
        """Show model recommendations based on system VRAM."""
        # Detect system VRAM
        vram_gb = OllamaClient.get_system_vram()
        if vram_gb is None:
            vram_gb, ok = QInputDialog.getInt(
                self,
                "System VRAM",
                "Could not detect VRAM. Enter available VRAM in GB:",
                8, 1, 512, 1
            )
            if not ok:
                return
        
        # Get recommendations
        recs = OllamaClient.recommend_models_for_vram(vram_gb)
        
        # Format message
        msg = f"<b>System VRAM: {vram_gb} GB</b><br>{recs['note']}<br><br>"
        
        msg += "<b>📝 Recommended Text Models:</b><br>"
        for model in recs["text"]:
            msg += f"• <code>{model['name']}</code> - {model['reason']}<br>"
        
        msg += "<br><b>🖼️ Recommended Vision Models:</b><br>"
        for model in recs["vision"]:
            msg += f"• <code>{model['name']}</code> - {model['reason']}<br>"
        
        msg += "<br><small>Click 'Download Model' to install any of these models.</small>"
        
        dialog = QMessageBox(self)
        dialog.setWindowTitle("Model Recommendations")
        dialog.setText(msg)
        dialog.setTextFormat(Qt.TextFormat.RichText)
        dialog.exec()

    def get_settings(self) -> dict:
        """Return the updated settings."""
        return self.settings
