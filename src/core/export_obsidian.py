"""Obsidian exporter separated for modularization."""
import logging
from pathlib import Path
from typing import Optional

from core.export_helpers import _is_valid_image
from core.export_markdown import MarkdownExporter

logger = logging.getLogger(__name__)


class ObsidianExporter:
    """Export videos to Obsidian vault format."""

    def __init__(self, vault_path: Path, folder: str = "YouTube"):
        self.vault_path = vault_path
        self.folder = folder
        self.output_dir = vault_path / folder

    def export_video(self, video, include_transcript: bool = True) -> Optional[Path]:
        try:
            import shutil

            logger.info(f"Exporting to Obsidian vault: {self.vault_path}")
            self.output_dir.mkdir(parents=True, exist_ok=True)

            # Create filename from title (sanitized)
            safe_title = self._sanitize_filename(video.title)
            file_path = self.output_dir / f"{safe_title}.md"
            logger.debug(f"Output file: {file_path}")

            # Create screenshots folder for this video (shared folder under vault)
            screenshots_dir = self.output_dir / "screenshots"
            screenshots_dir.mkdir(parents=True, exist_ok=True)

            # When copying images into a shared screenshots folder, prefix filenames
            # with the video id to avoid collisions between different videos.
            copied_name_map: dict[str, str] = {}

            # Copy screenshots to Obsidian vault
            if video.summary:
                # Article mode screenshots
                if video.summary.article and video.summary.article.image_paths:
                    for img_path in video.summary.article.image_paths:
                        src_path = Path(img_path)
                        if _is_valid_image(src_path):
                            dest_name = f"{video.video_id}_{src_path.name}"
                            dest_path = screenshots_dir / dest_name
                            try:
                                shutil.copy2(src_path, dest_path)
                                copied_name_map[src_path.name] = dest_name
                                logger.debug(f"Copied article screenshot: {dest_name}")
                            except Exception as e:
                                logger.warning(f"Failed to copy screenshot {src_path.name}: {e}")
                        else:
                            logger.warning(f"Skipping invalid article screenshot: {img_path}")

                # Transcript section screenshots
                if video.summary.transcript_sections:
                    for section in video.summary.transcript_sections:
                        if section.screenshot_path:
                            src_path = Path(section.screenshot_path)
                            if _is_valid_image(src_path):
                                dest_name = f"{video.video_id}_{src_path.name}"
                                dest_path = screenshots_dir / dest_name
                                try:
                                    shutil.copy2(src_path, dest_path)
                                    copied_name_map[src_path.name] = dest_name
                                    logger.debug(f"Copied screenshot: {dest_name}")
                                except Exception as e:
                                    logger.warning(f"Failed to copy screenshot {src_path.name}: {e}")
                            else:
                                logger.warning(f"Skipping invalid section screenshot: {section.screenshot_path}")

            # Also copy key moment screenshots (legacy)
            if video.summary and video.summary.key_moments:
                for moment in video.summary.key_moments:
                    if getattr(moment, "screenshot_path", None):
                        src_path = Path(moment.screenshot_path)
                        if _is_valid_image(src_path):
                            dest_name = f"{video.video_id}_{src_path.name}"
                            dest_path = screenshots_dir / dest_name
                            try:
                                shutil.copy2(src_path, dest_path)
                                copied_name_map[src_path.name] = dest_name
                            except Exception:
                                pass
                        else:
                            logger.debug(f"Skipping invalid moment screenshot copy: {moment.screenshot_path}")

            # Copy thumbnail if available (use prefixed name)
            if video.thumbnail_path:
                thumb_src = Path(video.thumbnail_path)
                if _is_valid_image(thumb_src):
                    thumb_dest_name = f"{video.video_id}_{thumb_src.name}"
                    thumb_dest = screenshots_dir / thumb_dest_name
                    try:
                        shutil.copy2(thumb_src, thumb_dest)
                        copied_name_map[thumb_src.name] = thumb_dest_name
                    except Exception:
                        pass
                else:
                    logger.debug(f"Skipping invalid thumbnail copy: {video.thumbnail_path}")

            # Generate content with Obsidian-specific frontmatter
            content = self._video_to_obsidian(video, include_transcript)

            # Replace any screenshot references to point to the prefixed filenames we copied.
            for orig_name, dest_name in copied_name_map.items():
                content = content.replace(f"(screenshots/{orig_name})", f"(screenshots/{dest_name})")

            file_path.write_text(content, encoding="utf-8")

            logger.info(f"Successfully exported to: {file_path}")
            return file_path

        except Exception as e:
            logger.error(f"Error exporting to Obsidian: {e}", exc_info=True)
            return None

    def _video_to_obsidian(self, video, include_transcript: bool = False) -> str:
        lines = []

        # YAML frontmatter
        lines.append("---")
        lines.append(f"title: \"{video.title.replace('"', '\\')}\"")
        lines.append(f"channel: \"{video.channel}\"")
        lines.append(f"duration: \"{video.duration_str}\"")
        lines.append(f"duration_seconds: {video.duration}")
        lines.append(f"url: \"{video.youtube_url}\"")
        lines.append(f"video_id: \"{video.video_id}\"")

        if video.processed_at:
            lines.append(f"processed: {video.processed_at.strftime('%Y-%m-%d')}")

        if video.summary and video.summary.topics:
            tags = []
            for topic in video.summary.topics[:5]:
                topic_str = str(topic)
                if topic_str:
                    tags.append(f"  - {topic_str.lower().replace(' ', '-')}")
            if tags:
                lines.append("tags:")
                lines.extend(tags)

        lines.append("type: youtube-video")
        lines.append("---")
        lines.append("")

        if video.summary and getattr(video.summary, "article", None) and getattr(video.summary.article, "content", None):
            content_md = MarkdownExporter.video_to_markdown(video, include_transcript=False)
        else:
            content_md = MarkdownExporter.video_to_markdown(video, include_transcript)

        lines.append(content_md)

        return "\n".join(lines)

    def _sanitize_filename(self, name: str) -> str:
        invalid_chars = '<>:"/\\|?*'
        for char in invalid_chars:
            name = name.replace(char, "")
        if len(name) > 100:
            name = name[:100]
        return name.strip()
