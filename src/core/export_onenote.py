"""OneNote exporter for Media-Flayer."""
import logging
from pathlib import Path
from typing import Optional
import json
from datetime import datetime

logger = logging.getLogger(__name__)


class OneNoteExporter:
    """Export videos to Microsoft OneNote.
    
    Uses the Microsoft Graph API to create pages in OneNote notebooks.
    Requires:
    - OneNote notebook name
    - OneNote section name  
    - Microsoft authentication token or API key
    """

    def __init__(
        self,
        notebook_name: str = "Media-Flayer",
        section_name: str = "Videos",
        api_token: Optional[str] = None,
    ):
        """Initialize OneNote exporter.
        
        Args:
            notebook_name: Name of the OneNote notebook to export to
            section_name: Name of the section within the notebook
            api_token: Microsoft Graph API token or user's authentication method
        """
        self.notebook_name = notebook_name
        self.section_name = section_name
        self.api_token = api_token
        self.graph_endpoint = "https://graph.microsoft.com/v1.0"

    def export_video(
        self,
        video,
        include_transcript: bool = True,
        include_summary: bool = True,
        include_article: bool = True,
        include_screenshots: bool = True,
    ) -> Optional[str]:
        """Export a video to OneNote.
        
        Args:
            video: Video object with summary data
            include_transcript: Whether to include full transcript
            include_summary: Whether to include AI summary
            include_article: Whether to include generated article
            include_screenshots: Whether to include screenshot links
            
        Returns:
            OneNote page ID if successful, None otherwise
        """
        try:
            logger.info(f"Preparing OneNote export for: {video.title}")

            # Build the OneNote page HTML
            html_content = self._build_page_html(
                video,
                include_transcript=include_transcript,
                include_summary=include_summary,
                include_article=include_article,
                include_screenshots=include_screenshots,
            )

            logger.debug(f"Built HTML content, length: {len(html_content)}")

            # If we have an API token, attempt to push to OneNote
            if self.api_token:
                page_id = self._push_to_onenote(video.title, html_content)
                if page_id:
                    logger.info(f"Successfully exported to OneNote: {page_id}")
                    return page_id
                else:
                    logger.warning("Failed to push to OneNote via API")
                    return None

            # Fallback: save as HTML file for manual import
            fallback_path = self._save_as_html(video.title, html_content)
            logger.info(f"OneNote API not configured. Saved HTML for manual import: {fallback_path}")
            return str(fallback_path)

        except Exception as e:
            logger.error(f"OneNote export failed: {e}", exc_info=True)
            return None

    def _build_page_html(
        self,
        video,
        include_transcript: bool = True,
        include_summary: bool = True,
        include_article: bool = True,
        include_screenshots: bool = True,
    ) -> str:
        """Build HTML content for OneNote page."""
        title = video.title or "Untitled Video"
        url = getattr(video, "url", "")
        video_id = getattr(video, "video_id", "")

        html_parts = [
            '<?xml version="1.0" encoding="utf-8"?>',
            '<html xmlns="http://www.w3.org/1999/xhtml">',
            "<head>",
            f'<title>{self._html_escape(title)}</title>',
            "</head>",
            "<body>",
            f"<h1>{self._html_escape(title)}</h1>",
        ]

        # Video info
        if url or video_id:
            html_parts.append("<p><strong>Video:</strong> ")
            if url:
                html_parts.append(f'<a href="{self._html_escape(url)}">Watch on YouTube</a>')
            if video_id:
                html_parts.append(f" (ID: {self._html_escape(video_id)})")
            html_parts.append("</p>")

        # Metadata
        if hasattr(video, "duration"):
            html_parts.append(
                f"<p><strong>Duration:</strong> {self._format_duration(video.duration)}</p>"
            )

        # Channel info
        if hasattr(video, "channel_name"):
            html_parts.append(
                f"<p><strong>Channel:</strong> {self._html_escape(video.channel_name)}</p>"
            )

        # Published date
        if hasattr(video, "publish_date"):
            html_parts.append(
                f"<p><strong>Published:</strong> {self._html_escape(str(video.publish_date))}</p>"
            )

        html_parts.append(f"<p><strong>Exported:</strong> {datetime.now().isoformat()}</p>")

        # Summary
        if include_summary and hasattr(video, "summary") and video.summary:
            html_parts.append("<h2>Summary</h2>")
            if hasattr(video.summary, "summary") and video.summary.summary:
                html_parts.append(
                    f"<p>{self._html_escape(video.summary.summary)}</p>"
                )

        # Article
        if include_article and hasattr(video, "summary") and video.summary:
            if hasattr(video.summary, "article") and video.summary.article:
                article = video.summary.article
                html_parts.append("<h2>Article</h2>")
                if hasattr(article, "title"):
                    html_parts.append(f"<h3>{self._html_escape(article.title)}</h3>")
                if hasattr(article, "content"):
                    # Convert markdown-like content to HTML
                    content_html = self._markdown_to_html(article.content)
                    html_parts.append(content_html)

                # Article screenshots
                if (
                    include_screenshots
                    and hasattr(article, "image_paths")
                    and article.image_paths
                ):
                    html_parts.append("<h4>Screenshots</h4>")
                    for img_path in article.image_paths:
                        safe_path = self._html_escape(str(img_path))
                        html_parts.append(
                            f'<img src="{safe_path}" style="max-width: 100%; height: auto; margin: 10px 0;" />'
                        )

        # Transcript
        if include_transcript and hasattr(video, "summary") and video.summary:
            if hasattr(video.summary, "transcript_sections"):
                html_parts.append("<h2>Transcript</h2>")
                for section in video.summary.transcript_sections:
                    if hasattr(section, "title"):
                        html_parts.append(f"<h3>{self._html_escape(section.title)}</h3>")
                    if hasattr(section, "content"):
                        html_parts.append(
                            f"<p>{self._html_escape(section.content)}</p>"
                        )
                    if (
                        include_screenshots
                        and hasattr(section, "screenshot_path")
                        and section.screenshot_path
                    ):
                        safe_path = self._html_escape(section.screenshot_path)
                        html_parts.append(
                            f'<img src="{safe_path}" style="max-width: 100%; height: auto; margin: 10px 0;" />'
                        )

        html_parts.append("</body>")
        html_parts.append("</html>")

        return "\n".join(html_parts)

    def _push_to_onenote(self, title: str, html_content: str) -> Optional[str]:
        """Push page to OneNote via Microsoft Graph API.
        
        Returns: Page ID if successful, None otherwise
        """
        try:
            import requests

            # Find or create the notebook and section
            notebook_id = self._get_or_create_notebook()
            if not notebook_id:
                logger.warning("Could not find or create OneNote notebook")
                return None

            section_id = self._get_or_create_section(notebook_id)
            if not section_id:
                logger.warning("Could not find or create OneNote section")
                return None

            # Create the page
            url = f"{self.graph_endpoint}/me/onenote/sections/{section_id}/pages"
            headers = {
                "Authorization": f"Bearer {self.api_token}",
                "Content-Type": "application/xhtml+xml",
            }

            response = requests.post(
                url,
                headers=headers,
                data=html_content.encode("utf-8"),
                timeout=30,
            )

            if response.status_code in (201, 200):
                page_data = response.json()
                page_id = page_data.get("id")
                logger.info(f"Created OneNote page: {page_id}")
                return page_id
            else:
                logger.error(
                    f"OneNote API error: {response.status_code} - {response.text}"
                )
                return None

        except ImportError:
            logger.warning("requests library not available for OneNote API")
            return None
        except Exception as e:
            logger.error(f"Failed to push to OneNote: {e}")
            return None

    def _get_or_create_notebook(self) -> Optional[str]:
        """Get or create the OneNote notebook.
        
        Returns: Notebook ID if successful
        """
        try:
            import requests

            # Try to get existing notebook
            url = f"{self.graph_endpoint}/me/onenote/notebooks"
            headers = {"Authorization": f"Bearer {self.api_token}"}

            response = requests.get(url, headers=headers, timeout=10)
            if response.status_code == 200:
                notebooks = response.json().get("value", [])
                for notebook in notebooks:
                    if notebook.get("displayName") == self.notebook_name:
                        return notebook.get("id")

            # Create new notebook if not found
            logger.info(f"Creating OneNote notebook: {self.notebook_name}")
            url = f"{self.graph_endpoint}/me/onenote/notebooks"
            data = {"displayName": self.notebook_name}
            response = requests.post(
                url,
                headers={**headers, "Content-Type": "application/json"},
                json=data,
                timeout=10,
            )

            if response.status_code in (201, 200):
                notebook_data = response.json()
                return notebook_data.get("id")

            return None
        except Exception as e:
            logger.error(f"Failed to get/create notebook: {e}")
            return None

    def _get_or_create_section(self, notebook_id: str) -> Optional[str]:
        """Get or create section within notebook.
        
        Returns: Section ID if successful
        """
        try:
            import requests

            # Get sections in notebook
            url = f"{self.graph_endpoint}/me/onenote/notebooks/{notebook_id}/sections"
            headers = {"Authorization": f"Bearer {self.api_token}"}

            response = requests.get(url, headers=headers, timeout=10)
            if response.status_code == 200:
                sections = response.json().get("value", [])
                for section in sections:
                    if section.get("displayName") == self.section_name:
                        return section.get("id")

            # Create new section
            logger.info(
                f"Creating OneNote section: {self.section_name} in notebook {notebook_id}"
            )
            url = (
                f"{self.graph_endpoint}/me/onenote/notebooks/{notebook_id}/sections"
            )
            data = {"displayName": self.section_name}
            response = requests.post(
                url,
                headers={**headers, "Content-Type": "application/json"},
                json=data,
                timeout=10,
            )

            if response.status_code in (201, 200):
                section_data = response.json()
                return section_data.get("id")

            return None
        except Exception as e:
            logger.error(f"Failed to get/create section: {e}")
            return None

    def _save_as_html(self, title: str, html_content: str) -> Path:
        """Save HTML content as file for manual OneNote import."""
        # Create output directory
        output_dir = Path.home() / ".config" / "media-flayer" / "onenote_exports"
        output_dir.mkdir(parents=True, exist_ok=True)

        # Sanitize filename
        safe_title = self._sanitize_filename(title)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_path = output_dir / f"{safe_title}_{timestamp}.html"

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(html_content)

        logger.info(f"Saved OneNote HTML export: {file_path}")
        return file_path

    @staticmethod
    def _sanitize_filename(filename: str) -> str:
        """Remove special characters from filename."""
        import re

        # Replace problematic characters
        sanitized = re.sub(r'[<>:"/\\|?*]', "_", filename)
        # Remove leading/trailing spaces
        sanitized = sanitized.strip()
        # Limit length
        return sanitized[:200]

    @staticmethod
    def _html_escape(text: str) -> str:
        """Escape HTML special characters."""
        if not isinstance(text, str):
            text = str(text)
        return (
            text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
            .replace("'", "&#39;")
        )

    @staticmethod
    def _markdown_to_html(content: str) -> str:
        """Convert basic markdown to HTML."""
        import re

        html = content
        # Bold
        html = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html)
        # Italic
        html = re.sub(r"\*(.+?)\*", r"<em>\1</em>", html)
        # Headings
        html = re.sub(r"^### (.+)$", r"<h3>\1</h3>", html, flags=re.MULTILINE)
        html = re.sub(r"^## (.+)$", r"<h2>\1</h2>", html, flags=re.MULTILINE)
        html = re.sub(r"^# (.+)$", r"<h1>\1</h1>", html, flags=re.MULTILINE)
        # Paragraphs
        html = f"<p>{html}</p>"
        # Line breaks
        html = html.replace("\n\n", "</p><p>")
        return html

    @staticmethod
    def _format_duration(duration: float) -> str:
        """Format duration in seconds to readable format."""
        if isinstance(duration, (int, float)):
            hours = int(duration // 3600)
            minutes = int((duration % 3600) // 60)
            seconds = int(duration % 60)
            if hours > 0:
                return f"{hours}h {minutes}m {seconds}s"
            elif minutes > 0:
                return f"{minutes}m {seconds}s"
            else:
                return f"{seconds}s"
        return str(duration)
