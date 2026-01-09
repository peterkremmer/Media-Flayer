"""Configuration manager for Media-Flayer.

Handles loading/saving settings from user's home directory to prevent
accidental commits of personal data to GitHub.
"""
import json
import logging
from pathlib import Path
from typing import Any, Dict

logger = logging.getLogger(__name__)


class ConfigManager:
    """Manages application configuration with user-specific storage."""

    @staticmethod
    def get_config_dir() -> Path:
        """Get platform-specific config directory.
        
        Returns:
            Path: Configuration directory path
            - Windows: %APPDATA%/Media-Flayer/
            - macOS/Linux: ~/.config/media-flayer/
        """
        if Path.home().name == "AppData":  # Windows detection
            config_dir = Path.home().parent / "AppData" / "Local" / "Media-Flayer"
        else:
            # macOS and Linux use ~/.config/
            config_dir = Path.home() / ".config" / "media-flayer"

        config_dir.mkdir(parents=True, exist_ok=True)
        return config_dir

    @staticmethod
    def get_settings_path() -> Path:
        """Get full path to settings.json in user config directory.
        
        Returns:
            Path: Full path to settings.json
        """
        return ConfigManager.get_config_dir() / "settings.json"

    @staticmethod
    def load_settings() -> Dict[str, Any]:
        """Load settings from user config directory or create from example.
        
        Returns:
            Dict: Configuration dictionary
        """
        settings_path = ConfigManager.get_settings_path()
        
        # If user settings don't exist, copy from example
        if not settings_path.exists():
            example_path = Path(__file__).parent.parent / "config" / "settings.example.json"
            if example_path.exists():
                with open(example_path, "r") as f:
                    default_settings = json.load(f)
                ConfigManager.save_settings(default_settings)
                logger.info(f"Created default settings at {settings_path}")
                return default_settings
            else:
                logger.warning("No settings.example.json found, using minimal defaults")
                return ConfigManager._get_default_settings()
        
        # Load existing user settings
        try:
            with open(settings_path, "r") as f:
                settings = json.load(f)
            logger.debug(f"Loaded settings from {settings_path}")
            return settings
        except Exception as e:
            logger.error(f"Failed to load settings from {settings_path}: {e}")
            return ConfigManager._get_default_settings()

    @staticmethod
    def save_settings(settings: Dict[str, Any]) -> bool:
        """Save settings to user config directory.
        
        Args:
            settings: Configuration dictionary to save
            
        Returns:
            bool: True if successful, False otherwise
        """
        settings_path = ConfigManager.get_settings_path()
        
        try:
            with open(settings_path, "w") as f:
                json.dump(settings, f, indent=2)
            logger.debug(f"Saved settings to {settings_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to save settings to {settings_path}: {e}")
            return False

    @staticmethod
    def _get_default_settings() -> Dict[str, Any]:
        """Get minimal default settings if example file not found.
        
        Returns:
            Dict: Minimal configuration dictionary
        """
        return {
            "llm": {
                "provider": "ollama",
                "ollama": {
                    "base_url": "http://localhost:11434",
                    "text_model": "llama3.1:8b",
                    "vision_model": "minicpm-v",
                    "context_length": 32768,
                    "max_tokens": 4096
                },
                "anythingllm": {
                    "base_url": "http://localhost:3001/api",
                    "api_key": ""
                }
            },
            "processing": {
                "detail_level": "standard",
                "max_key_moments": 25,
                "screenshot_count": 5,
                "screenshot_quality": 2,
                "enable_quality_filter": True,
                "context_window_seconds": 30,
                "include_full_transcript": True,
                "output_mode": "article",
                "enable_screenshots": True,
                "enable_vision_analysis": True,
                "enable_key_moments": True
            },
            "storage": {
                "data_dir": "data"
            },
            "export": {
                "obsidian_vault_path": "",
                "default_format": "markdown",
                "obsidian_vault": "",
                "include_transcript": True
            }
        }
