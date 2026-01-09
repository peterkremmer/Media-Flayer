"""PDF exporter separated for modularization."""
import logging
from pathlib import Path

from core.export_helpers import _is_valid_image

logger = logging.getLogger(__name__)


class PDFExporter:
    """Export videos to PDF format."""

    @staticmethod
    def export_video(video, output_path: Path, include_transcript: bool = False) -> bool:
        try:
            from reportlab.lib.pagesizes import letter
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import inch
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage
            from reportlab.lib import colors
        except ImportError:
            print("reportlab not installed. Install with: pip install reportlab")
            return False

        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)

            doc = SimpleDocTemplate(
                str(output_path),
                pagesize=letter,
                rightMargin=72,
                leftMargin=72,
                topMargin=72,
                bottomMargin=72,
            )

            styles = getSampleStyleSheet()
            story = []

            # Custom styles
            title_style = ParagraphStyle(
                "CustomTitle",
                parent=styles["Heading1"],
                fontSize=18,
                spaceAfter=12,
            )

            heading_style = ParagraphStyle(
                "CustomHeading",
                parent=styles["Heading2"],
                fontSize=14,
                spaceAfter=8,
            )

            # Title
            # Include thumbnail if available
            try:
                thumb = getattr(video, "thumbnail_path", None)
                if thumb:
                    story.append(RLImage(str(thumb), width=4 * inch))
                    story.append(Spacer(1, 12))
            except Exception:
                pass

            story.append(Paragraph(video.title, title_style))
            story.append(Spacer(1, 12))

            # Metadata
            metadata = f"<b>Channel:</b> {video.channel}<br/>"
            metadata += f"<b>Duration:</b> {video.duration_str}<br/>"
            metadata += f"<b>URL:</b> {video.youtube_url}"
            story.append(Paragraph(metadata, styles["Normal"]))
            story.append(Spacer(1, 20))

            # Summary
            if video.summary:
                story.append(Paragraph("Summary", heading_style))
                story.append(Paragraph(video.summary.brief, styles["Normal"]))
                story.append(Spacer(1, 12))

                # Key points
                if video.summary.key_points:
                    story.append(Paragraph("Key Points", heading_style))
                    for point in video.summary.key_points:
                        story.append(Paragraph(f"• {point}", styles["Normal"]))
                    story.append(Spacer(1, 12))

                # NEW: Grouped transcript sections with inline images (preferred)
                if video.summary.transcript_sections:
                    story.append(Paragraph("Content", heading_style))

                    for section in video.summary.transcript_sections:
                        timestamp_text = f"<b>[{section.timestamp_str}] {section.title}</b>"
                        story.append(Paragraph(timestamp_text, styles["Normal"]))

                        # Key point
                        if section.key_point:
                            story.append(Paragraph(f"<i>{section.key_point}</i>", styles["Normal"]))

                        # Include screenshot image if available and valid
                        try:
                            if section.screenshot_path:
                                img_path = Path(section.screenshot_path)
                                if _is_valid_image(img_path):
                                    story.append(RLImage(str(img_path), width=4 * inch))
                                    story.append(Spacer(1, 8))
                                else:
                                    logger.warning(f"Skipping invalid PDF image for section {section.title}: {section.screenshot_path}")
                        except Exception:
                            logger.warning(f"Error adding PDF image for section {section.title}")

                        # Vision description
                        if section.screenshot_description:
                            story.append(Paragraph(f"<i>Visual: {section.screenshot_description}</i>", styles["Normal"]))

                        # Section content
                        story.append(Paragraph(section.content, styles["Normal"]))
                        story.append(Spacer(1, 12))

                # Legacy: Key moments (only if no transcript sections)
                elif video.summary.key_moments:
                    story.append(Paragraph("Key Moments", heading_style))

                    for moment in video.summary.key_moments:
                        timestamp_text = f"<b>[{moment.timestamp_str}] {moment.title}</b>"
                        story.append(Paragraph(timestamp_text, styles["Normal"]))

                        desc = moment.vision_description or moment.description
                        if desc:
                            story.append(Paragraph(desc, styles["Normal"]))

                        # Include screenshot image if available
                        try:
                            if getattr(moment, "screenshot_path", None):
                                    try:
                                        img_path = Path(moment.screenshot_path)
                                        if _is_valid_image(img_path):
                                            story.append(RLImage(str(img_path), width=4 * inch))
                                            story.append(Spacer(1, 8))
                                        else:
                                            logger.warning(f"Skipping invalid PDF image for moment {moment.title}: {moment.screenshot_path}")
                                    except Exception:
                                        logger.warning(f"Error adding PDF image for moment {moment.title}")
                        except Exception:
                            pass

                        story.append(Spacer(1, 8))

            # Transcript (only if no transcript sections)
            if include_transcript and not (video.summary and video.summary.transcript_sections) and video.transcript_text:
                story.append(Spacer(1, 20))
                story.append(Paragraph("Full Transcript", heading_style))

                # Split transcript into paragraphs to avoid overflow
                paragraphs = video.transcript_text.split(". ")
                for para in paragraphs:
                    if para.strip():
                        story.append(Paragraph(para.strip() + ".", styles["Normal"]))

            # Build PDF
            doc.build(story)
            return True

        except Exception as e:
            print(f"Error creating PDF: {e}")
            return False
