"""Test image embedding validation for export formats."""

import tempfile
from pathlib import Path
from unittest.mock import Mock, MagicMock
import sys

# Setup path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from core.models import Video, Summary, TranscriptSection, KeyMoment, Article
from core.export import MarkdownExporter, PDFExporter, ObsidianExporter


def create_test_image(path: Path) -> Path:
    """Create a minimal test image file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    # Prefer creating via Pillow for a fully valid PNG if available
    try:
        from PIL import Image
        img = Image.new("RGBA", (1, 1), (255, 0, 0, 0))
        img.save(path, format="PNG")
        return path
    except Exception:
        # Fallback to a small hardcoded PNG blob
        png_data = bytes([
            0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A,
            0x00, 0x00, 0x00, 0x0D, 0x49, 0x48, 0x44, 0x52,
            0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x01,
            0x08, 0x06, 0x00, 0x00, 0x00, 0x1F, 0x15, 0xC4,
            0x89, 0x00, 0x00, 0x00, 0x0A, 0x49, 0x44, 0x41,
            0x54, 0x78, 0x9C, 0x63, 0x00, 0x01, 0x00, 0x00,
            0x05, 0x00, 0x01, 0x0D, 0x0A, 0x2D, 0xB4, 0x00,
            0x00, 0x00, 0x00, 0x00, 0x49, 0x45, 0x4E, 0x44,
            0xAE, 0x42, 0x60, 0x82
        ])
        path.write_bytes(png_data)
        return path


def test_markdown_image_relative_paths():
    """Test that Markdown export uses correct relative image paths."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        
        # Create test images
        screenshot_dir = tmpdir / "screenshots"
        img1 = create_test_image(screenshot_dir / "section_001.png")
        img2 = create_test_image(screenshot_dir / "section_002.png")
        
        # Create video with transcript sections
        video = Video(
            video_id="test123",
            url="https://www.youtube.com/watch?v=test123",
            title="Test Video",
            channel="Test Channel",
            duration=300
        )
        
        section1 = TranscriptSection(
            start_time=0,
            end_time=150,
            content="First section content",
            title="Part 1",
            screenshot_path=str(img1)
        )
        
        section2 = TranscriptSection(
            start_time=150,
            end_time=300,
            content="Second section content",
            title="Part 2",
            screenshot_path=str(img2)
        )
        
        summary = Summary(
            brief="Brief summary",
            transcript_sections=[section1, section2]
        )
        
        video.summary = summary
        
        # Generate markdown
        markdown = MarkdownExporter.video_to_markdown(video, include_transcript=False)
        
        # Verify image paths are relative
        assert "screenshots/section_001.png" in markdown, \
            "Markdown should contain relative path for first screenshot"
        assert "screenshots/section_002.png" in markdown, \
            "Markdown should contain relative path for second screenshot"
        
        # Verify markdown links are valid
        assert "![Part 1](screenshots/section_001.png)" in markdown, \
            "Screenshot 1 should be embedded with proper markdown syntax"
        assert "![Part 2](screenshots/section_002.png)" in markdown, \
            "Screenshot 2 should be embedded with proper markdown syntax"
        
        print("✅ Markdown image paths test PASSED")


def test_obsidian_image_copying():
    """Test that Obsidian exporter copies images to vault correctly."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        vault_path = tmpdir / "vault"
        
        # Create test images in source location
        source_screenshots = tmpdir / "source_screenshots"
        img1 = create_test_image(source_screenshots / "moment_001.png")
        img2 = create_test_image(source_screenshots / "moment_002.png")
        
        # Create video with transcript sections
        video = Video(
            video_id="obsidian_test",
            url="https://www.youtube.com/watch?v=obsidian_test",
            title="Obsidian Test",
            channel="Test Channel",
            duration=300
        )
        
        section1 = TranscriptSection(
            start_time=0,
            end_time=150,
            content="Section 1",
            title="Part 1",
            screenshot_path=str(img1)
        )
        
        section2 = TranscriptSection(
            start_time=150,
            end_time=300,
            content="Section 2",
            title="Part 2",
            screenshot_path=str(img2)
        )
        
        summary = Summary(
            brief="Brief",
            transcript_sections=[section1, section2]
        )
        
        video.summary = summary
        
        # Export to Obsidian
        exporter = ObsidianExporter(vault_path, folder="YouTube")
        result = exporter.export_video(video, include_transcript=False)
        
        # Verify export succeeded
        assert result is not None, "Obsidian export should succeed"
        assert result.exists(), "Exported file should exist"
        
        # Verify screenshots were copied to vault
        vault_screenshots = vault_path / "YouTube" / "screenshots"
        assert vault_screenshots.exists(), "Screenshots folder should be created in vault"
        assert (vault_screenshots / f"{video.video_id}_moment_001.png").exists(), \
            "First screenshot should be copied to vault with video-prefixed name"
        assert (vault_screenshots / f"{video.video_id}_moment_002.png").exists(), \
            "Second screenshot should be copied to vault with video-prefixed name"
        
        # Verify markdown content
        content = result.read_text()
        assert f"![Part 1](screenshots/{video.video_id}_moment_001.png)" in content, \
            "Obsidian markdown should have relative image path for first screenshot (prefixed)"
        assert f"![Part 2](screenshots/{video.video_id}_moment_002.png)" in content, \
            "Obsidian markdown should have relative image path for second screenshot (prefixed)"
        
        print("✅ Obsidian image copying test PASSED")


def test_pdf_image_embedding():
    """Test that PDF exporter embeds images when they exist."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        
        # Create test images
        screenshot_dir = tmpdir / "screenshots"
        img1 = create_test_image(screenshot_dir / "pdf_section_001.png")
        img2 = create_test_image(screenshot_dir / "pdf_section_002.png")
        
        # Create video with transcript sections
        video = Video(
            video_id="pdf_test",
               url="https://www.youtube.com/watch?v=pdf_test",
               title="PDF Export Test",
               channel="Test Channel",
            duration=300
        )
        
        section1 = TranscriptSection(
            start_time=0,
            end_time=150,
            content="First section content with analysis",
            title="Introduction",
            key_point="Important introduction",
            screenshot_path=str(img1),
            screenshot_description="Screenshot showing intro slide"
        )
        
        section2 = TranscriptSection(
            start_time=150,
            end_time=300,
            content="Second section with more details",
            title="Details",
            key_point="Key details explained",
            screenshot_path=str(img2),
            screenshot_description="Screenshot showing detail slide"
        )
        
        summary = Summary(
            brief="Brief summary of content",
            transcript_sections=[section1, section2]
        )
        
        video.summary = summary
        
        # Export to PDF
        output_pdf = tmpdir / "test_export.pdf"
        result = PDFExporter.export_video(video, output_pdf, include_transcript=False)
        
        # Verify PDF was created
        assert result is True, "PDF export should succeed"
        assert output_pdf.exists(), "PDF file should be created"
        
        # Verify PDF has content (basic check - size should be > 1KB)
        pdf_size = output_pdf.stat().st_size
        assert pdf_size > 1000, f"PDF should have reasonable size, got {pdf_size} bytes"
        
        print(f"✅ PDF image embedding test PASSED (PDF size: {pdf_size} bytes)")


def test_image_validation_missing_file():
    """Test that exporters handle missing image files gracefully."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        
        # Create video with non-existent screenshot path
        video = Video(
            video_id="missing_test",
                url="https://www.youtube.com/watch?v=missing_test",
            title="Missing Image Test",
            channel="Test Channel",
            duration=300
        )
        
        section = TranscriptSection(
            start_time=0,
            end_time=300,
            content="Content without image",
            title="Section",
            screenshot_path="/nonexistent/path/image.png"  # This file doesn't exist
        )
        
        summary = Summary(
            brief="Brief",
            transcript_sections=[section]
        )
        
        video.summary = summary
        
        # Test Markdown export - should not crash
        try:
            markdown = MarkdownExporter.video_to_markdown(video, include_transcript=False)
            # Should succeed even with missing image
            assert "# Test Missing Image Test" in markdown or "Section" in markdown
            print("✅ Markdown handles missing images gracefully")
        except Exception as e:
            assert False, f"Markdown export should not crash with missing images: {e}"
        
        # Test Obsidian export - should not crash
        try:
            vault_path = tmpdir / "vault"
            exporter = ObsidianExporter(vault_path)
            result = exporter.export_video(video, include_transcript=False)
            # Should succeed even with missing image (returns None on failure)
            print("✅ Obsidian handles missing images gracefully")
        except Exception as e:
            assert False, f"Obsidian export should not crash with missing images: {e}"
        
        # Test PDF export - should not crash
        try:
            output_pdf = tmpdir / "missing_test.pdf"
            result = PDFExporter.export_video(video, output_pdf, include_transcript=False)
            # Should succeed even with missing image
            assert result is True or output_pdf.exists()
            print("✅ PDF handles missing images gracefully")
        except Exception as e:
            assert False, f"PDF export should not crash with missing images: {e}"


def test_image_path_consistency():
    """Test that all image paths in exports are consistent."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        
        # Create test images
        screenshot_dir = tmpdir / "screenshots"
        img1 = create_test_image(screenshot_dir / "consistency_001.png")
        img2 = create_test_image(screenshot_dir / "consistency_002.png")
        
        # Create video
        video = Video(
            video_id="consistency_test",
            url="https://www.youtube.com/watch?v=consistency_test",
            title="Path Consistency Test",
            channel="Test Channel",
            duration=300
        )
        
        section1 = TranscriptSection(
            start_time=0,
            end_time=150,
            content="Content 1",
            title="Section 1",
            screenshot_path=str(img1)
        )
        
        section2 = TranscriptSection(
            start_time=150,
            end_time=300,
            content="Content 2",
            title="Section 2",
            screenshot_path=str(img2)
        )
        
        summary = Summary(
            brief="Brief",
            transcript_sections=[section1, section2]
        )
        
        video.summary = summary
        
        # Generate Markdown
        markdown = MarkdownExporter.video_to_markdown(video, include_transcript=False)
        
        # Check path format consistency
        # Should all use forward slashes and be relative: screenshots/filename.png
        import re
        image_paths = re.findall(r'\!\[.*?\]\((.*?)\)', markdown)
        
        print(f"Found {len(image_paths)} image references: {image_paths}")
        
        for path in image_paths:
            # All paths should be relative and use forward slashes
            assert not path.startswith('/'), f"Path should be relative: {path}"
            assert not path.startswith('\\'), f"Path should use forward slashes: {path}"
            # All should be in screenshots folder
            assert path.startswith('screenshots/'), f"Path should be in screenshots folder: {path}"
            # Should not have double slashes or backslashes
            assert '//' not in path and '\\' not in path, f"Path has invalid separators: {path}"
        
        print(f"✅ Path consistency test PASSED - all paths use correct format")


if __name__ == "__main__":
    print("Running image embedding validation tests...\n")
    
    try:
        test_markdown_image_relative_paths()
        test_obsidian_image_copying()
        test_pdf_image_embedding()
        test_image_validation_missing_file()
        test_image_path_consistency()
        
        print("\n" + "="*50)
        print("✅ ALL IMAGE VALIDATION TESTS PASSED")
        print("="*50)
    except AssertionError as e:
        print(f"\n❌ TEST FAILED: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ UNEXPECTED ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
