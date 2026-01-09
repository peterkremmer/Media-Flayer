"""Clipboard utilities for copying content."""

from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QClipboard, QImage
from PySide6.QtCore import QMimeData


class ClipboardManager:
    """Manage clipboard operations."""

    @staticmethod
    def copy_text(text: str) -> bool:
        """
        Copy text to clipboard.

        Args:
            text: Text to copy

        Returns:
            True if successful
        """
        try:
            clipboard = QApplication.clipboard()
            clipboard.setText(text)
            return True
        except Exception:
            return False

    @staticmethod
    def copy_html(html: str, plain_text: Optional[str] = None) -> bool:
        """
        Copy HTML to clipboard with optional plain text fallback.

        Args:
            html: HTML content to copy
            plain_text: Plain text fallback (optional)

        Returns:
            True if successful
        """
        try:
            clipboard = QApplication.clipboard()
            mime_data = QMimeData()
            mime_data.setHtml(html)

            if plain_text:
                mime_data.setText(plain_text)

            clipboard.setMimeData(mime_data)
            return True
        except Exception:
            return False

    @staticmethod
    def copy_image(image_path: Path) -> bool:
        """
        Copy image to clipboard.

        Args:
            image_path: Path to image file

        Returns:
            True if successful
        """
        try:
            if not image_path.exists():
                return False

            image = QImage(str(image_path))
            if image.isNull():
                return False

            clipboard = QApplication.clipboard()
            clipboard.setImage(image)
            return True
        except Exception:
            return False

    @staticmethod
    def copy_markdown_as_rich_text(markdown: str) -> bool:
        """
        Copy markdown converted to rich text for pasting into apps.

        Args:
            markdown: Markdown text

        Returns:
            True if successful
        """
        try:
            # Convert markdown to simple HTML
            html = ClipboardManager._markdown_to_html(markdown)

            return ClipboardManager.copy_html(html, markdown)
        except Exception:
            return ClipboardManager.copy_text(markdown)

    @staticmethod
    def _markdown_to_html(markdown: str) -> str:
        """
        Convert markdown to simple HTML.

        Args:
            markdown: Markdown text

        Returns:
            HTML string
        """
        try:
            import markdown as md
            html = md.markdown(markdown, extensions=["extra"])
            return html
        except ImportError:
            # Fallback: basic conversion
            lines = markdown.split("\n")
            html_lines = []

            for line in lines:
                # Headers
                if line.startswith("### "):
                    html_lines.append(f"<h3>{line[4:]}</h3>")
                elif line.startswith("## "):
                    html_lines.append(f"<h2>{line[3:]}</h2>")
                elif line.startswith("# "):
                    html_lines.append(f"<h1>{line[2:]}</h1>")
                # Bold
                elif "**" in line:
                    import re
                    line = re.sub(r"\*\*(.*?)\*\*", r"<b>\1</b>", line)
                    html_lines.append(f"<p>{line}</p>")
                # List items
                elif line.startswith("- "):
                    html_lines.append(f"<li>{line[2:]}</li>")
                # Links
                elif "[" in line and "](" in line:
                    import re
                    line = re.sub(r"\[(.*?)\]\((.*?)\)", r'<a href="\2">\1</a>', line)
                    html_lines.append(f"<p>{line}</p>")
                # Empty line
                elif not line.strip():
                    html_lines.append("<br/>")
                # Regular text
                else:
                    html_lines.append(f"<p>{line}</p>")

            return "\n".join(html_lines)

    @staticmethod
    def get_text() -> str:
        """
        Get text from clipboard.

        Returns:
            Clipboard text or empty string
        """
        try:
            clipboard = QApplication.clipboard()
            return clipboard.text() or ""
        except Exception:
            return ""

    @staticmethod
    def has_text() -> bool:
        """Check if clipboard has text."""
        try:
            clipboard = QApplication.clipboard()
            return bool(clipboard.text())
        except Exception:
            return False
