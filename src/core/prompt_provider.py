"""Prompt provider with built-in prompts."""

import logging
from typing import Optional, Dict

logger = logging.getLogger(__name__)


class PromptProvider:
    """Provides prompts for video and audio processing."""

    def __init__(self, builtin_prompts: dict):
        """
        Initialize the prompt provider.

        Args:
            builtin_prompts: Dictionary of built-in prompts from prompts.json
        """
        self.builtin_prompts = builtin_prompts

    def get_summary_prompt(self, detail_level: str = "standard") -> str:
        """
        Get summarization prompt.

        Args:
            detail_level: 'brief', 'standard', or 'detailed'

        Returns:
            Prompt string
        """
        return self.builtin_prompts.get("summary", {}).get(
            detail_level,
            self.builtin_prompts.get("summary", {}).get("standard", "Summarize this video.")
        )

    def get_article_prompt(self, section_aware: bool = False) -> str:
        """
        Get article generation prompt.

        Args:
            section_aware: Whether to use section-aware article prompt

        Returns:
            Prompt string
        """
        prompt_key = "article_section_aware" if section_aware else "article"
        return self.builtin_prompts.get(
            prompt_key,
            self.builtin_prompts.get("article", "Transform this transcript into a news article.")
        )

    def get_transcript_grouping_prompt(self) -> str:
        """Get transcript grouping prompt."""
        return self.builtin_prompts.get("transcript_grouping", "")

    def get_vision_prompt(self, vision_type: str = "default", context: str = "") -> str:
        """
        Get vision analysis prompt.

        Args:
            vision_type: 'default', 'code', or 'presentation'
            context: Transcript context to inject into prompt

        Returns:
            Formatted prompt string with context
        """
        vision_prompts = self.builtin_prompts.get("vision", {})
        prompt_template = vision_prompts.get(
            vision_type,
            vision_prompts.get("default", "Describe what is shown in this image.")
        )

        # Replace {context} placeholder
        return prompt_template.replace("{context}", context)

    def get_key_moments_prompt(self) -> str:
        """Get key moments detection prompt."""
        return self.builtin_prompts.get("key_moments", "Identify key moments in this transcript.")

    @classmethod
    def from_settings(cls, builtin_prompts: dict, settings: dict) -> "PromptProvider":
        """
        Create a PromptProvider from settings dictionary.

        Args:
            builtin_prompts: Built-in prompts from prompts.json
            settings: Application settings dictionary (unused, kept for compatibility)

        Returns:
            PromptProvider instance
        """
        return cls(builtin_prompts=builtin_prompts)
