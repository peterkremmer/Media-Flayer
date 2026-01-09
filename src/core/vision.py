"""Context-aware vision analysis for video screenshots."""

import json
from pathlib import Path
from typing import Optional

from core.transcript import TranscriptExtractor
from llm.ollama_client import OllamaClient


# Default prompts for vision analysis
DEFAULT_VISION_PROMPT = """You are analyzing a screenshot from a YouTube video.

VIDEO CONTEXT (transcript from around this moment):
{context}

Based on both what you SEE in the image and the CONTEXT from the transcript, describe what is being shown or demonstrated.

Focus on:
1. What concepts or information is being visually presented
2. Any text, code, diagrams, charts, or UI elements visible on screen
3. How the visual content relates to what the speaker is discussing
4. Key details that would help someone understand this moment without watching the video

Provide a detailed, informative description that captures both the visual and contextual meaning."""

CODE_VISION_PROMPT = """You are analyzing a screenshot from a programming tutorial video.

VIDEO CONTEXT (transcript from around this moment):
{context}

Describe the code or technical content shown on screen:
1. What programming language/framework is being used
2. The specific code, commands, or configuration shown
3. What the code does and how it relates to the explanation
4. Any terminal output, errors, or results visible

Be specific about code syntax and technical details."""

PRESENTATION_VISION_PROMPT = """You are analyzing a screenshot from a presentation or educational video.

VIDEO CONTEXT (transcript from around this moment):
{context}

Describe the slide or visual content:
1. Main heading or title
2. Key bullet points or text content
3. Any diagrams, charts, or images and what they show
4. How this slide supports the speaker's current point

Capture the essential information being communicated visually."""


class VisionAnalyzer:
    """Analyze screenshots with context from the video transcript."""

    def __init__(
        self,
        llm_client: OllamaClient,
        context_window: int = 30,
        prompts: Optional[dict] = None,
    ):
        """
        Initialize the vision analyzer.

        Args:
            llm_client: Ollama client configured with a vision model
            context_window: Seconds of transcript context to include (before and after)
            prompts: Optional dict of custom prompts
        """
        self.llm_client = llm_client
        self.context_window = context_window

        # Set up prompts
        self.prompts = prompts or {}
        if "default" not in self.prompts:
            self.prompts["default"] = DEFAULT_VISION_PROMPT
        if "code" not in self.prompts:
            self.prompts["code"] = CODE_VISION_PROMPT
        if "presentation" not in self.prompts:
            self.prompts["presentation"] = PRESENTATION_VISION_PROMPT

    def analyze_screenshot(
        self,
        image_path: Path,
        transcript: list[dict],
        timestamp: float,
        prompt_type: str = "default",
    ) -> str:
        """
        Analyze a screenshot with context from the transcript.

        Args:
            image_path: Path to the screenshot image
            transcript: Raw transcript with timestamps
            timestamp: Timestamp of the screenshot in seconds
            prompt_type: Type of prompt to use ('default', 'code', 'presentation')

        Returns:
            Description of the screenshot content
        """
        # Get transcript context around the timestamp
        context = TranscriptExtractor.get_transcript_context(
            transcript, timestamp, window=self.context_window
        )

        # Select prompt
        prompt_template = self.prompts.get(prompt_type, self.prompts["default"])
        prompt = prompt_template.format(context=context)

        # Analyze with vision model
        response = self.llm_client.chat_with_image(
            prompt=prompt,
            image_path=str(image_path),
        )

        if response.success:
            return response.content
        else:
            return f"[Analysis failed: {response.error}]"

    def analyze_multiple_screenshots(
        self,
        screenshots: dict[float, Path],
        transcript: list[dict],
        prompt_type: str = "default",
        callback=None,
    ) -> dict[float, str]:
        """
        Analyze multiple screenshots.

        Args:
            screenshots: Dict mapping timestamps to image paths
            transcript: Raw transcript with timestamps
            prompt_type: Type of prompt to use
            callback: Optional callback(timestamp, description) for progress

        Returns:
            Dict mapping timestamps to descriptions
        """
        results = {}

        for timestamp, image_path in screenshots.items():
            if image_path and image_path.exists():
                description = self.analyze_screenshot(
                    image_path, transcript, timestamp, prompt_type
                )
            else:
                description = "[Screenshot not available]"

            results[timestamp] = description

            if callback:
                callback(timestamp, description)

        return results

    def detect_content_type(self, transcript_context: str) -> str:
        """
        Detect the likely content type based on transcript context.

        Args:
            transcript_context: Transcript text around the timestamp

        Returns:
            Content type: 'code', 'presentation', or 'default'
        """
        context_lower = transcript_context.lower()

        # Check for code-related keywords
        code_keywords = [
            "code", "function", "variable", "class", "method",
            "python", "javascript", "java", "c++", "typescript",
            "terminal", "command", "npm", "pip", "git",
            "api", "json", "html", "css", "sql",
            "debug", "error", "exception", "compile",
        ]

        code_score = sum(1 for kw in code_keywords if kw in context_lower)

        # Check for presentation keywords
        presentation_keywords = [
            "slide", "chart", "graph", "diagram", "table",
            "point", "bullet", "heading", "title",
            "as you can see", "on the screen", "this shows",
        ]

        presentation_score = sum(1 for kw in presentation_keywords if kw in context_lower)

        # Return the type with highest score
        if code_score >= 3:
            return "code"
        elif presentation_score >= 2:
            return "presentation"
        else:
            return "default"

    def analyze_with_auto_detect(
        self,
        image_path: Path,
        transcript: list[dict],
        timestamp: float,
    ) -> str:
        """
        Analyze a screenshot, automatically detecting the content type.

        Args:
            image_path: Path to the screenshot image
            transcript: Raw transcript with timestamps
            timestamp: Timestamp of the screenshot in seconds

        Returns:
            Description of the screenshot content
        """
        # Get context and detect type
        context = TranscriptExtractor.get_transcript_context(
            transcript, timestamp, window=self.context_window
        )
        content_type = self.detect_content_type(context)

        return self.analyze_screenshot(image_path, transcript, timestamp, content_type)


def analyze_screenshot_with_context(
    image_path: Path,
    transcript: list[dict],
    timestamp: float,
    llm_client: OllamaClient,
    context_window: int = 30,
) -> str:
    """
    Convenience function to analyze a single screenshot.

    Args:
        image_path: Path to the screenshot image
        transcript: Raw transcript with timestamps
        timestamp: Timestamp of the screenshot in seconds
        llm_client: Ollama client with vision model
        context_window: Seconds of context to include

    Returns:
        Description of the screenshot content
    """
    analyzer = VisionAnalyzer(llm_client, context_window)
    return analyzer.analyze_with_auto_detect(image_path, transcript, timestamp)
