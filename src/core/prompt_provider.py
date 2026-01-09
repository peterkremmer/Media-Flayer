"""Prompt provider that supports both built-in prompts and Fabric patterns."""

import logging
from pathlib import Path
from typing import Optional, Dict

from llm.fabric_client import FabricPatternAdapter

logger = logging.getLogger(__name__)


class PromptProvider:
    """
    Provides prompts for video processing, supporting both built-in prompts
    and optional Fabric AI patterns.
    """

    def __init__(
        self,
        builtin_prompts: dict,
        fabric_enabled: bool = False,
        fabric_patterns_dir: Optional[Path] = None,
        fabric_use_for: Optional[Dict[str, bool]] = None,
    ):
        """
        Initialize the prompt provider.

        Args:
            builtin_prompts: Dictionary of built-in prompts from prompts.json
            fabric_enabled: Whether Fabric patterns are enabled
            fabric_patterns_dir: Path to Fabric patterns directory
            fabric_use_for: Dict indicating which prompt types should use Fabric
        """
        self.builtin_prompts = builtin_prompts
        self.fabric_enabled = fabric_enabled
        self.fabric_use_for = fabric_use_for or {}

        # Initialize Fabric adapter if enabled
        self.fabric_adapter = None
        if fabric_enabled and fabric_patterns_dir:
            self.fabric_adapter = FabricPatternAdapter(fabric_patterns_dir)
            if self.fabric_adapter.is_available():
                logger.info(f"Fabric patterns loaded: {len(self.fabric_adapter.list_patterns())} patterns")
            else:
                logger.warning("Fabric enabled but no patterns found")

    def get_summary_prompt(self, detail_level: str = "standard") -> str:
        """
        Get summarization prompt.

        Args:
            detail_level: 'brief', 'standard', or 'detailed'

        Returns:
            Prompt string
        """
        # Check if we should use Fabric for summary
        if self._should_use_fabric("summary"):
            fabric_prompt_type = f"summary_{detail_level}"
            fabric_prompt = self._get_fabric_prompt(fabric_prompt_type)
            if fabric_prompt:
                logger.debug(f"Using Fabric pattern for summary ({detail_level})")
                return fabric_prompt

        # Fallback to built-in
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
        # Check if we should use Fabric for articles
        if self._should_use_fabric("article"):
            prompt_type = "article_section_aware" if section_aware else "article"
            fabric_prompt = self._get_fabric_prompt(prompt_type)
            if fabric_prompt:
                logger.debug(f"Using Fabric pattern for article (section_aware={section_aware})")
                return fabric_prompt

        # Fallback to built-in
        prompt_key = "article_section_aware" if section_aware else "article"
        return self.builtin_prompts.get(
            prompt_key,
            self.builtin_prompts.get("article", "Transform this transcript into a news article.")
        )

    def get_transcript_grouping_prompt(self) -> str:
        """Get transcript grouping prompt."""
        # Check if we should use Fabric
        if self._should_use_fabric("transcript_grouping"):
            fabric_prompt = self._get_fabric_prompt("transcript_grouping")
            if fabric_prompt:
                logger.debug("Using Fabric pattern for transcript grouping")
                return fabric_prompt

        # Fallback to built-in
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
        # Check if we should use Fabric for vision
        if self._should_use_fabric("vision"):
            fabric_prompt_type = f"vision_{vision_type}"
            fabric_prompt = self._get_fabric_prompt(fabric_prompt_type, context=context)
            if fabric_prompt:
                logger.debug(f"Using Fabric pattern for vision ({vision_type})")
                return fabric_prompt

        # Fallback to built-in
        vision_prompts = self.builtin_prompts.get("vision", {})
        prompt_template = vision_prompts.get(
            vision_type,
            vision_prompts.get("default", "Describe what is shown in this image.")
        )

        # Replace {context} placeholder
        return prompt_template.replace("{context}", context)

    def get_key_moments_prompt(self) -> str:
        """Get key moments detection prompt."""
        # Check if we should use Fabric
        if self._should_use_fabric("key_moments"):
            fabric_prompt = self._get_fabric_prompt("key_moments")
            if fabric_prompt:
                logger.debug("Using Fabric pattern for key moments")
                return fabric_prompt

        # Fallback to built-in
        return self.builtin_prompts.get("key_moments", "Identify key moments in this transcript.")

    def _should_use_fabric(self, prompt_type: str) -> bool:
        """Check if Fabric should be used for a given prompt type."""
        if not self.fabric_enabled:
            return False

        if not self.fabric_adapter or not self.fabric_adapter.is_available():
            return False

        return self.fabric_use_for.get(prompt_type, False)

    def _get_fabric_prompt(self, prompt_type: str, **kwargs) -> Optional[str]:
        """
        Get a Fabric pattern formatted as a prompt.

        Args:
            prompt_type: Type of prompt (e.g., 'summary_brief', 'article')
            **kwargs: Additional variables to pass to pattern

        Returns:
            Formatted prompt string or None if pattern not found
        """
        if not self.fabric_adapter:
            return None

        try:
            # For prompts that take input, we just return the pattern template
            # The actual input will be appended by the caller
            pattern = self.fabric_adapter.get_mapped_pattern(prompt_type)
            if pattern:
                # Return the prompt template (without INPUT section)
                # The worker will append the actual transcript/content
                return pattern.prompt_template
            else:
                logger.debug(f"No Fabric pattern mapped for: {prompt_type}")
                return None
        except Exception as e:
            logger.warning(f"Error getting Fabric pattern for {prompt_type}: {e}")
            return None

    @classmethod
    def from_settings(cls, builtin_prompts: dict, settings: dict) -> "PromptProvider":
        """
        Create a PromptProvider from settings dictionary.

        Args:
            builtin_prompts: Built-in prompts from prompts.json
            settings: Application settings dictionary

        Returns:
            PromptProvider instance
        """
        fabric_settings = settings.get("fabric", {})

        return cls(
            builtin_prompts=builtin_prompts,
            fabric_enabled=fabric_settings.get("enabled", False),
            fabric_patterns_dir=Path(fabric_settings.get("patterns_dir", "fabric_patterns")),
            fabric_use_for=fabric_settings.get("use_for_prompts", {}),
        )
