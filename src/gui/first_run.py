"""First-run dialog for LLM configuration."""

from typing import Optional

from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QComboBox,
    QGroupBox,
    QRadioButton,
    QLineEdit,
    QMessageBox,
    QProgressDialog,
)
from PySide6.QtCore import Qt, QThread, Signal

from llm.ollama_client import OllamaClient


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


class FirstRunDialog(QDialog):
    """Dialog for first-run LLM configuration."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Media Flayer - Setup")
        self.setMinimumWidth(500)
        self.setModal(True)

        self.selected_provider = "ollama"
        self.ollama_text_model = "llama3.1:8b"
        self.ollama_vision_model = "minicpm-v"
        self.ollama_base_url = "http://localhost:11434"
        self.anythingllm_base_url = "http://localhost:3001/api"
        self.anythingllm_api_key = ""

        self._available_models = []

        self._setup_ui()
        self._check_ollama()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)

        # Welcome message
        welcome = QLabel(
            "<h2>Welcome to Media Flayer!</h2>"
            "<p>Let's configure your AI backend for video summarization.</p>"
        )
        welcome.setWordWrap(True)
        layout.addWidget(welcome)

        # Provider selection
        provider_group = QGroupBox("Select LLM Provider")
        provider_layout = QVBoxLayout(provider_group)

        # Ollama option with clear selection indicator
        self.ollama_radio = QRadioButton("Ollama (Recommended)")
        self.ollama_radio.setChecked(True)
        self.ollama_radio.setStyleSheet("""
            QRadioButton {
                font-size: 14px;
                font-weight: bold;
                padding: 8px;
            }
            QRadioButton::indicator {
                width: 18px;
                height: 18px;
            }
            QRadioButton::indicator:checked {
                background-color: #0078d4;
                border: 2px solid #0078d4;
                border-radius: 9px;
            }
            QRadioButton::indicator:unchecked {
                background-color: #2d2d2d;
                border: 2px solid #555;
                border-radius: 9px;
            }
            QRadioButton:checked {
                color: #0078d4;
            }
        """)
        self.ollama_radio.toggled.connect(self._on_provider_changed)
        provider_layout.addWidget(self.ollama_radio)

        ollama_desc = QLabel(
            "Run AI models locally on your computer. Free and private."
        )
        ollama_desc.setStyleSheet("color: #888; margin-left: 30px; padding-bottom: 8px;")
        provider_layout.addWidget(ollama_desc)

        # AnythingLLM option
        self.anythingllm_radio = QRadioButton("AnythingLLM")
        self.anythingllm_radio.setStyleSheet("""
            QRadioButton {
                font-size: 14px;
                font-weight: bold;
                padding: 8px;
            }
            QRadioButton::indicator {
                width: 18px;
                height: 18px;
            }
            QRadioButton::indicator:checked {
                background-color: #0078d4;
                border: 2px solid #0078d4;
                border-radius: 9px;
            }
            QRadioButton::indicator:unchecked {
                background-color: #2d2d2d;
                border: 2px solid #555;
                border-radius: 9px;
            }
            QRadioButton:checked {
                color: #0078d4;
            }
        """)
        self.anythingllm_radio.toggled.connect(self._on_provider_changed)
        provider_layout.addWidget(self.anythingllm_radio)

        anythingllm_desc = QLabel(
            "Use AnythingLLM as your AI backend (also uses local models)."
        )
        anythingllm_desc.setStyleSheet("color: #888; margin-left: 30px;")

        layout.addWidget(provider_group)

        # Ollama settings
        self.ollama_group = QGroupBox("Ollama Settings")
        ollama_layout = QVBoxLayout(self.ollama_group)

        # Status
        self.ollama_status = QLabel("Checking Ollama...")
        ollama_layout.addWidget(self.ollama_status)

        # Text model
        text_model_layout = QHBoxLayout()
        text_model_layout.addWidget(QLabel("Text Model:"))
        self.text_model_combo = QComboBox()
        self.text_model_combo.setMinimumWidth(200)
        for model in OllamaClient.get_recommended_text_models():
            self.text_model_combo.addItem(
                f"{model['name']} - {model['description']}", model["name"]
            )
        text_model_layout.addWidget(self.text_model_combo)
        text_model_layout.addStretch()
        ollama_layout.addLayout(text_model_layout)

        # Vision model
        vision_model_layout = QHBoxLayout()
        vision_model_layout.addWidget(QLabel("Vision Model:"))
        self.vision_model_combo = QComboBox()
        self.vision_model_combo.setMinimumWidth(200)
        for model in OllamaClient.get_recommended_vision_models():
            self.vision_model_combo.addItem(
                f"{model['name']} - {model['description']}", model["name"]
            )
        vision_model_layout.addWidget(self.vision_model_combo)
        vision_model_layout.addStretch()
        ollama_layout.addLayout(vision_model_layout)

        # Instructions
        instructions = QLabel(
            "<b>To install models, run:</b><br>"
            "<code>ollama pull llama3.1:8b</code><br>"
            "<code>ollama pull minicpm-v</code>"
        )
        instructions.setTextFormat(Qt.RichText)
        instructions.setStyleSheet("background: #2d2d2d; padding: 8px; border-radius: 4px;")
        ollama_layout.addWidget(instructions)

        layout.addWidget(self.ollama_group)

        # AnythingLLM settings
        self.anythingllm_group = QGroupBox("AnythingLLM Settings")
        anythingllm_layout = QVBoxLayout(self.anythingllm_group)

        # API URL
        url_layout = QHBoxLayout()
        url_layout.addWidget(QLabel("API URL:"))
        self.anythingllm_url_input = QLineEdit(self.anythingllm_base_url)
        url_layout.addWidget(self.anythingllm_url_input)
        anythingllm_layout.addLayout(url_layout)

        # API Key
        key_layout = QHBoxLayout()
        key_layout.addWidget(QLabel("API Key:"))
        self.anythingllm_key_input = QLineEdit()
        self.anythingllm_key_input.setPlaceholderText("Enter your AnythingLLM API key")
        self.anythingllm_key_input.setEchoMode(QLineEdit.Password)
        key_layout.addWidget(self.anythingllm_key_input)
        anythingllm_layout.addLayout(key_layout)

        self.anythingllm_group.setVisible(False)
        layout.addWidget(self.anythingllm_group)

        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.clicked.connect(self._check_ollama)
        button_layout.addWidget(self.refresh_btn)

        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(self.cancel_btn)

        self.save_btn = QPushButton("Save && Continue")
        self.save_btn.setObjectName("primaryButton")
        self.save_btn.clicked.connect(self._on_save)
        button_layout.addWidget(self.save_btn)

        layout.addLayout(button_layout)

    def _on_provider_changed(self):
        """Handle provider radio button changes."""
        is_ollama = self.ollama_radio.isChecked()
        self.ollama_group.setVisible(is_ollama)
        self.anythingllm_group.setVisible(not is_ollama)
        self.selected_provider = "ollama" if is_ollama else "anythingllm"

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
                    f"Ollama is running. {len(models)} model(s) available."
                )
                self.ollama_status.setStyleSheet("color: #4CAF50;")
            else:
                self.ollama_status.setText(
                    "Ollama is running but no models installed. Pull models with the commands below."
                )
                self.ollama_status.setStyleSheet("color: #FF9800;")
        else:
            self.ollama_status.setText(
                "Ollama is not running. Start it with: ollama serve"
            )
            self.ollama_status.setStyleSheet("color: #f44336;")

    def _on_save(self):
        """Save configuration."""
        if self.selected_provider == "ollama":
            self.ollama_text_model = self.text_model_combo.currentData()
            self.ollama_vision_model = self.vision_model_combo.currentData()
        else:
            self.anythingllm_base_url = self.anythingllm_url_input.text()
            self.anythingllm_api_key = self.anythingllm_key_input.text()

        self.accept()

    def get_config(self) -> dict:
        """Get the configured settings."""
        return {
            "provider": self.selected_provider,
            "ollama": {
                "base_url": self.ollama_base_url,
                "text_model": self.ollama_text_model,
                "vision_model": self.ollama_vision_model,
            },
            "anythingllm": {
                "base_url": self.anythingllm_base_url,
                "api_key": self.anythingllm_api_key,
            },
        }
