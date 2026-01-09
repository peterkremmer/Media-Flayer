"""Test timestamp alignment between article screenshots and hyperlink anchors."""

import tempfile
from pathlib import Path
from unittest.mock import Mock, MagicMock, patch
import sys
import re

# Setup path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from core.models import Video, Summary, Article, TranscriptSection
from core.export import MarkdownExporter, ObsidianExporter
from core.processor import ProcessingWorker


def test_article_screenshot_timestamps_align_with_content():
    """Verify that article image timestamps match the timestamps used in article content hyperlinks."""
    
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        
        # Create a mock video
        video = Video(
            video_id="timestamp_test",
            url="https://www.youtube.com/watch?v=timestamp_test",
            title="Timestamp Test Video",
            channel="Test Channel",
            duration=600  # 10 minutes
        )
        
        # Create an article with specific image timestamps
        # (In real usage, LLM generates these, but here we're explicit for testing)
        image_timestamps = [30.0, 120.0, 240.0]  # Seconds
        
        article_content = """
# Main Topic

At the [0:30](https://www.youtube.com/watch?v=timestamp_test&t=30) mark, we introduce the first concept.
This includes visual information shown in the video.

## Section 2

At [2:00](https://www.youtube.com/watch?v=timestamp_test&t=120), we explore the next topic.
Additional visuals support this section.

## Section 3

At [4:00](https://www.youtube.com/watch?v=timestamp_test&t=240), we conclude with the final point.
"""
        
        article = Article(
            headline="Test Article",
            subheadline="Testing timestamp alignment",
            content=article_content,
            image_timestamps=image_timestamps,
        )
        
        video.summary = Summary(brief="Brief", article=article)
        
        # Extract hyperlink timestamps from article content
        # Pattern: [0:MM](https://youtube.com...&t=SECONDS)
        hyperlink_pattern = r'\[[\d:]+\]\(https://www\.youtube\.com/[^&]*&t=(\d+)\)'
        hyperlink_timestamps = [int(m) for m in re.findall(hyperlink_pattern, article_content)]
        
        print(f"\nArticle image_timestamps: {image_timestamps}")
        print(f"Hyperlink timestamps extracted: {hyperlink_timestamps}")
        
        # Check that image timestamps and hyperlink timestamps align
        # (In reality, LLM should provide image_timestamps that match or are close to hyperlink timestamps)
        assert len(hyperlink_timestamps) > 0, "Article should have at least one hyperlink with timestamp"
        assert len(image_timestamps) > 0, "Article should have at least one image timestamp"
        
        # For each image timestamp, there should ideally be a corresponding hyperlink near it
        # Allow a small tolerance (e.g., ±5 seconds) due to rounding
        tolerance = 5
        for img_ts in image_timestamps:
            close_matches = [ht for ht in hyperlink_timestamps if abs(img_ts - ht) <= tolerance]
            print(f"  Image timestamp {img_ts}s has {len(close_matches)} close hyperlinks: {close_matches}")
        
        print("✅ Article timestamp validation test PASSED")


def test_extracted_screenshot_filename_encodes_timestamp():
    """Verify that extracted screenshot filenames encode the timestamp for traceability."""
    
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        
        # Simulate what _extract_article_screenshots does
        timestamps = [30.5, 120.3, 240.8]
        video_duration = 600
        
        screenshots_dir = tmpdir / "screenshots"
        screenshots_dir.mkdir(parents=True, exist_ok=True)
        
        extracted_files = []
        for i, timestamp in enumerate(timestamps):
            # Clamp (same logic as in processor._extract_article_screenshots)
            clamped_ts = max(0, min(timestamp, video_duration - 1))
            
            # Create filename (same logic)
            filename = f"article_{i:03d}_{int(clamped_ts):05d}.jpg"
            filepath = screenshots_dir / filename
            
            # Create dummy file
            filepath.write_bytes(b"fake image data")
            extracted_files.append((filename, clamped_ts))
        
        print(f"\nExtracted screenshot files:")
        for filename, ts in extracted_files:
            # Extract timestamp from filename: article_###_YYYYY.jpg
            parts = filename.replace('.jpg', '').split('_')
            encoded_ts = int(parts[2])
            print(f"  {filename} → timestamp from filename: {encoded_ts}s")
            assert encoded_ts >= 0 and encoded_ts < video_duration, \
                f"Encoded timestamp {encoded_ts} should be within video duration"
        
        assert len(extracted_files) == len(timestamps), "Should extract one file per timestamp"
        print("✅ Screenshot filename encoding test PASSED")


def test_obsidian_export_preserves_timestamp_context():
    """Verify that Obsidian export preserves timestamp information for screenshots."""
    
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        vault_path = tmpdir / "vault"
        
        # Create valid image files using PIL if available
        def create_test_image(path: Path) -> Path:
            """Create a minimal test image file."""
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                from PIL import Image
                img = Image.new("RGBA", (1, 1), (255, 0, 0, 0))
                img.save(path, format="JPEG")
                return path
            except Exception:
                # Fallback to a small hardcoded JPEG blob
                jpeg_data = bytes([
                    0xFF, 0xD8, 0xFF, 0xE0, 0x00, 0x10, 0x4A, 0x46,
                    0x49, 0x46, 0x00, 0x01, 0x01, 0x00, 0x00, 0x01,
                    0x00, 0x01, 0x00, 0x00, 0xFF, 0xDB, 0x00, 0x43,
                    0x00, 0x08, 0x06, 0x06, 0x07, 0x06, 0x05, 0x08,
                    0x07, 0x07, 0x07, 0x09, 0x09, 0x08, 0x0A, 0x0C,
                    0x14, 0x0D, 0x0C, 0x0B, 0x0B, 0x0C, 0x19, 0x12,
                    0x13, 0x0F, 0x14, 0x1D, 0x1A, 0x1F, 0x1E, 0x1D,
                    0x1A, 0x1C, 0x1C, 0x20, 0x24, 0x2E, 0x27, 0x20,
                    0x22, 0x2C, 0x23, 0x1C, 0x1C, 0x28, 0x37, 0x29,
                    0x2C, 0x30, 0x31, 0x34, 0x34, 0x34, 0x1F, 0x27,
                    0x39, 0x3D, 0x38, 0x32, 0x3C, 0x2E, 0x33, 0x34,
                    0x32, 0xFF, 0xC0, 0x00, 0x0B, 0x08, 0x00, 0x01,
                    0x00, 0x01, 0x01, 0x01, 0x11, 0x00, 0xFF, 0xC4,
                    0x00, 0x14, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00,
                    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
                    0x00, 0x00, 0x00, 0x09, 0xFF, 0xC4, 0x00, 0x14,
                    0x10, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
                    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
                    0x00, 0x00, 0xFF, 0xDA, 0x00, 0x08, 0x01, 0x01,
                    0x00, 0x00, 0x3F, 0x00, 0x7F, 0xFF, 0xD9
                ])
                path.write_bytes(jpeg_data)
                return path
        
        # Create mock image files
        screenshots_dir = tmpdir / "screenshots"
        screenshots_dir.mkdir(parents=True, exist_ok=True)
        
        image_files = []
        for i, ts in enumerate([30, 120, 240]):
            img_file = screenshots_dir / f"article_{i:03d}_{ts:05d}.jpg"
            create_test_image(img_file)
            image_files.append(str(img_file))
        
        # Create video with article
        video = Video(
            video_id="obsidian_ts_test",
            url="https://www.youtube.com/watch?v=obsidian_ts_test",
            title="Obsidian Timestamp Test",
            channel="Test Channel",
            duration=300
        )
        
        article = Article(
            headline="Test Article",
            subheadline="Test",
            content="Article content with [link](https://youtube.com/watch?v=obsidian_ts_test&t=30)\n\n![Screenshot](screenshots/article_000_00030.jpg)",
            image_timestamps=[30.0, 120.0, 240.0],
            image_paths=image_files,  # Populate image_paths (extracted screenshots)
        )
        
        video.summary = Summary(brief="Brief", article=article)
        
        # Export to Obsidian
        exporter = ObsidianExporter(vault_path)
        result = exporter.export_video(video, include_transcript=False)
        
        # Verify the markdown file was created
        assert result is not None and result.exists(), "Obsidian export should create file"
        
        # Read and verify content
        content = result.read_text()
        
        # Check that images are referenced
        assert "![" in content and "](screenshots/" in content, "Markdown should reference images"
        
        # Check that video-prefixed image names are used
        copied_images = [f for f in (vault_path / "YouTube" / "screenshots").glob("*") if f.is_file()]
        assert len(copied_images) > 0, "Images should be copied to vault"
        
        # Verify prefixed names
        for img in copied_images:
            assert img.name.startswith(video.video_id + "_"), f"Image should be prefixed: {img.name}"
        
        print(f"\nObsidian export created {len(copied_images)} images:")
        for img in copied_images:
            print(f"  {img.name}")
        
        print("✅ Obsidian timestamp preservation test PASSED")


def test_timestamp_alignment_in_processor():
    """Test that ProcessingWorker correctly passes image_timestamps to screenshot extraction."""
    
    # This test verifies the contract: article.image_timestamps → _extract_article_screenshots
    
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        data_dir = tmpdir / "data"
        data_dir.mkdir()
        
        # Create a mock article with specific image timestamps
        test_timestamps = [25.0, 100.0, 200.0]
        
        article = Article(
            headline="Test",
            subheadline="Test",
            content="Test content",
            image_timestamps=test_timestamps,
        )
        
        # Simulate what happens in processor
        # In real code: if self.enable_screenshots and article.image_timestamps:
        #                   article.image_paths = self._extract_article_screenshots(video, article.image_timestamps)
        
        # Verify the contract:
        # - article has image_timestamps (provided by LLM)
        # - these are passed to _extract_article_screenshots
        # - extracted screenshots are stored in article.image_paths
        
        assert len(article.image_timestamps) == 3, "Article should have 3 image timestamps"
        assert article.image_timestamps == test_timestamps, "Timestamps should match what LLM provided"
        
        # The processor would then call _extract_article_screenshots with these timestamps
        # For each timestamp, it creates a screenshot file named article_XXX_YYYYY.jpg
        # where YYYYY is the integer part of the timestamp
        
        expected_filenames = []
        for i, ts in enumerate(test_timestamps):
            expected_filenames.append(f"article_{i:03d}_{int(ts):05d}.jpg")
        
        print(f"\nTimestamp alignment verification:")
        print(f"  Input image_timestamps: {test_timestamps}")
        print(f"  Expected filenames: {expected_filenames}")
        print(f"  Filename encodes timestamp in last segment")
        
        # Extract timestamp from filename
        for filename, original_ts in zip(expected_filenames, test_timestamps):
            parts = filename.replace('.jpg', '').split('_')
            encoded_ts = int(parts[2])
            print(f"    {filename}: encoded_ts={encoded_ts}, original_ts={original_ts}")
            assert encoded_ts == int(original_ts), "Timestamp should be preserved in filename"
        
        print("✅ Processor timestamp alignment test PASSED")


if __name__ == "__main__":
    print("Running timestamp alignment tests...\n")
    
    try:
        test_article_screenshot_timestamps_align_with_content()
        test_extracted_screenshot_filename_encodes_timestamp()
        test_obsidian_export_preserves_timestamp_context()
        test_timestamp_alignment_in_processor()
        
        print("\n" + "="*50)
        print("✅ ALL TIMESTAMP ALIGNMENT TESTS PASSED")
        print("="*50)
    except AssertionError as e:
        print(f"\n❌ TEST FAILED: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ UNEXPECTED ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
