"""Markdown exporter separated for modularization."""
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional

from core.models import Video
from core.export_helpers import _ensure_str, _is_valid_image

logger = logging.getLogger(__name__)


class MarkdownExporter:
    """Export videos to Markdown format."""

    @staticmethod
    def _inject_article_images(
        content: str,
        image_paths: list[str],
        image_timestamps: list[float] = None,
        video_url: str = None
    ) -> str:
        """Inject image references with timestamp links into article content.

        Args:
            content: The article markdown content
            image_paths: List of paths to screenshot images
            image_timestamps: Corresponding timestamps for each screenshot
            video_url: Video URL for creating timestamp links

        Returns:
            Content with image markdown and timestamp links injected
        """
        if not image_paths:
            return content

        import re

        # Split content by ## headings (section markers)
        # Pattern matches: ## Heading or ##Heading
        sections = re.split(r'(##\s+[^\n]+)', content)

        # sections will be: [intro_text, ##heading1, section1_text, ##heading2, section2_text, ...]
        # We want to insert images after headings (at odd indices)

        result = []
        img_index = 0

        for i, section in enumerate(sections):
            result.append(section)

            # After each heading (odd indices in the split), insert an image
            if i % 2 == 1 and img_index < len(image_paths):  # This is a heading
                img_path = Path(image_paths[img_index])
                if _is_valid_image(img_path):
                    # Get timestamp for this screenshot if available
                    timestamp_sec = None
                    if image_timestamps and img_index < len(image_timestamps):
                        timestamp_sec = int(image_timestamps[img_index])

                    # Format image with optional timestamp link
                    if timestamp_sec is not None and video_url:
                        # Convert seconds to MM:SS or HH:MM:SS
                        mins = timestamp_sec // 60
                        secs = timestamp_sec % 60
                        hours = mins // 60
                        mins = mins % 60

                        if hours > 0:
                            time_str = f"{hours}:{mins:02d}:{secs:02d}"
                        else:
                            time_str = f"{mins:02d}:{secs:02d}"

                        # Create clickable image linked to video timestamp
                        timestamp_url = f"{video_url}?t={timestamp_sec}"
                        result.append(
                            f"\n\n[![Screenshot at {time_str}](screenshots/{img_path.name})]({timestamp_url})\n"
                            f"*[View at {time_str}]({timestamp_url})*\n\n"
                        )
                    else:
                        # Fallback without timestamp
                        result.append(f"\n\n![Screenshot](screenshots/{img_path.name})\n\n")

                    img_index += 1

        return "".join(result)

    @staticmethod
    def video_to_markdown(video: Video, include_transcript: bool = False) -> str:
        lines = []

        # Thumbnail (local path) if present
        thumb = getattr(video, "thumbnail_path", None)
        if thumb:
            try:
                tpath = Path(thumb)
                if _is_valid_image(tpath):
                    lines.append(f"![thumbnail](screenshots/{tpath.name})")
                    lines.append("")
                else:
                    logger.warning(f"Skipping invalid thumbnail: {thumb}")
            except Exception:
                logger.warning(f"Error validating thumbnail path: {thumb}")

        # Title and metadata
        lines.append(f"# {video.title}")
        lines.append("")
        lines.append(f"**Channel:** {video.channel}")
        lines.append(f"**Duration:** {video.duration_str}")
        lines.append(f"**URL:** [{video.youtube_url}]({video.youtube_url})")

        if video.processed_at:
            lines.append(f"**Processed:** {video.processed_at.strftime('%Y-%m-%d %H:%M')}")

        lines.append("")

        # Summary
        if video.summary:
            # ARTICLE MODE: Export as news article
            if video.summary.article and video.summary.article.content:
                article = video.summary.article

                # Replace title with headline
                lines[lines.index(f"# {video.title}")] = f"# {article.headline}"

                if article.subheadline:
                    lines.append(f"*{article.subheadline}*")
                    lines.append("")

                # Add AI Summary section (user requirement)
                if video.summary.brief:
                    lines.append("## Summary")
                    lines.append("")
                    lines.append(_ensure_str(video.summary.brief))
                    lines.append("")

                # Add Key Points section (user requirement)
                if video.summary.key_points:
                    lines.append("## Key Points")
                    lines.append("")
                    for point in video.summary.key_points:
                        lines.append(f"- {_ensure_str(point, 'point')}")
                    lines.append("")
                    lines.append("---")
                    lines.append("")

                # Inject images into article content after section headings with timestamp links
                content = article.content
                if article.image_paths:
                    content = MarkdownExporter._inject_article_images(
                        content,
                        article.image_paths,
                        article.image_timestamps,
                        video.youtube_url
                    )

                # Article content (already in markdown, now with timestamped images)
                lines.append(content)
                lines.append("")

                # Source attribution
                lines.append("---")
                lines.append(f"**Source:** [{video.channel}]({video.youtube_url}) ({video.duration_str})")
                lines.append("")
                lines.append(f"*Generated by Media Flayer on {datetime.now().strftime('%Y-%m-%d')}*")

                return "\n".join(lines)

            # SUMMARY MODE: Traditional format
            lines.append("## Summary")
            lines.append("")
            lines.append(_ensure_str(video.summary.brief))
            lines.append("")

            # Key points
            if video.summary.key_points:
                lines.append("### Key Points")
                lines.append("")
                for point in video.summary.key_points:
                    lines.append(f"- {_ensure_str(point, 'point')}")
                lines.append("")

            # Topics
            if video.summary.topics:
                lines.append("### Topics")
                lines.append("")
                topics = [_ensure_str(t) for t in video.summary.topics]
                lines.append(", ".join(topics))
                lines.append("")

            # NEW: Grouped transcript sections with inline images (preferred)
            if video.summary.transcript_sections:
                lines.append("## Content")
                lines.append("")

                for section in video.summary.transcript_sections:
                    timestamp_url = video.get_youtube_url_at_time(section.start_time)
                    lines.append(f"### [{section.timestamp_str}]({timestamp_url}) {section.title}")
                    lines.append("")

                    # Key point summary
                    if section.key_point:
                        lines.append(f"*{section.key_point}*")
                        lines.append("")

                    # Include screenshot image if available and valid
                    if section.screenshot_path:
                        src = Path(section.screenshot_path)
                        if _is_valid_image(src):
                            screenshot_name = src.name
                            lines.append(f"![{section.title}](screenshots/{screenshot_name})")
                            lines.append("")
                        else:
                            logger.warning(f"Skipping invalid screenshot for section '{section.title}': {section.screenshot_path}")

                    # Vision description of what's shown
                    if section.screenshot_description:
                        lines.append(f"*Visual:* {section.screenshot_description}")
                        lines.append("")

                    # Section content (the grouped transcript)
                    lines.append(section.content)
                    lines.append("")
                    lines.append("---")
                    lines.append("")

            # Legacy: Key moments (only if no transcript sections)
            elif video.summary.key_moments:
                lines.append("## Key Moments")
                lines.append("")

                for moment in video.summary.key_moments:
                    timestamp_url = video.get_youtube_url_at_time(moment.timestamp)
                    lines.append(f"### [{moment.timestamp_str}]({timestamp_url}) - {moment.title}")
                    lines.append("")

                    if moment.vision_description:
                        lines.append(moment.vision_description)
                    elif moment.description:
                        lines.append(moment.description)

                    # Include screenshot image if available (normalize to screenshots/)
                    if getattr(moment, "screenshot_path", None):
                        try:
                            msrc = Path(moment.screenshot_path)
                            if _is_valid_image(msrc):
                                lines.append("")
                                lines.append(f"![{moment.title}](screenshots/{msrc.name})")
                                lines.append("")
                            else:
                                logger.warning(f"Skipping invalid moment screenshot: {moment.screenshot_path}")
                        except Exception:
                            logger.warning(f"Error validating moment screenshot: {moment.screenshot_path}")

                    if moment.importance and not moment.vision_description:
                        lines.append(f"*Importance: {moment.importance}*")

                    lines.append("")

        # Transcript (include for audio files, or if explicitly requested and no transcript sections)
        should_include_transcript = include_transcript or video.media_type == MediaType.AUDIO
        if should_include_transcript and not (video.summary and video.summary.transcript_sections) and video.transcript_text:
            lines.append("## Full Transcript")
            lines.append("")

            # If we have raw transcript with timestamps, include those
            if hasattr(video, 'transcript_raw') and video.transcript_raw:
                for segment in video.transcript_raw:
                    start = int(segment.get("start", 0))
                    text = segment.get("text", "")
                    mins = start // 60
                    secs = start % 60
                    timestamp_url = video.get_youtube_url_at_time(start)
                    lines.append(f"[{mins:02d}:{secs:02d}]({timestamp_url}) {text}")
                lines.append("")
            else:
                # Fall back to plain text
                lines.append(video.transcript_text)
                lines.append("")

        # Footer
        lines.append("---")
        lines.append(f"*Generated by Media Flayer on {datetime.now().strftime('%Y-%m-%d')}*")

        return "\n".join(lines)

    @staticmethod
    def save_markdown(video: Video, output_path: Path, include_transcript: bool = False) -> bool:
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            content = MarkdownExporter.video_to_markdown(video, include_transcript)
            output_path.write_text(content, encoding="utf-8")
            return True
        except Exception as e:
            print(f"Error saving markdown: {e}")
            return False


class ClipboardExporter:
    """Export videos to clipboard in various formats."""

    @staticmethod
    def copy_markdown(video: Video) -> str:
        return MarkdownExporter.video_to_markdown(video, include_transcript=False)

    @staticmethod
    def copy_summary(video: Video) -> str:
        lines = []
        lines.append(f"# {video.title}")
        lines.append(f"Channel: {video.channel} | Duration: {video.duration_str}")
        lines.append(f"URL: {video.youtube_url}")
        lines.append("")

        if video.summary:
            lines.append(video.summary.brief)

            if video.summary.key_points:
                lines.append("")
                lines.append("Key Points:")
                for point in video.summary.key_points:
                    lines.append(f"- {point}")

        return "\n".join(lines)

    @staticmethod
    def copy_key_moments(video: Video) -> str:
        lines = []
        lines.append(f"Key Moments from: {video.title}")
        lines.append("")

        if video.summary and video.summary.key_moments:
            for moment in video.summary.key_moments:
                url = video.get_youtube_url_at_time(moment.timestamp)
                lines.append(f"[{moment.timestamp_str}] {moment.title}")
                lines.append(url)

                desc = moment.vision_description or moment.description
                if desc:
                    lines.append(desc)

                lines.append("")

        return "\n".join(lines)

    @staticmethod
    def copy_transcript_with_timestamps(video: Video, raw_transcript: list[dict]) -> str:
        lines = []
        lines.append(f"Transcript: {video.title}")
        lines.append("")

        for segment in raw_transcript:
            timestamp = int(segment.get("start", 0))
            minutes = timestamp // 60
            seconds = timestamp % 60
            text = segment.get("text", "")
            lines.append(f"[{minutes:02d}:{seconds:02d}] {text}")

        return "\n".join(lines)
