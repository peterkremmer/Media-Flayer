"""Screenshot extraction from YouTube videos using yt-dlp and FFmpeg."""

import subprocess
import shutil
import logging
from pathlib import Path
from typing import Optional
import tempfile
import os
import requests

logger = logging.getLogger(__name__)


class ScreenshotExtractor:
    """Extract screenshots from YouTube videos at specific timestamps."""

    def __init__(self):
        self._check_dependencies()

    def _check_dependencies(self):
        """Check if required tools are available."""
        self.ffmpeg_available = shutil.which("ffmpeg") is not None
        self.ytdlp_available = shutil.which("yt-dlp") is not None

    @property
    def is_available(self) -> bool:
        """Check if screenshot extraction is available."""
        return self.ffmpeg_available and self.ytdlp_available

    def get_missing_dependencies(self) -> list[str]:
        """Get list of missing dependencies."""
        missing = []
        if not self.ffmpeg_available:
            missing.append("ffmpeg")
        if not self.ytdlp_available:
            missing.append("yt-dlp")
        return missing

    def download_segment(
        self,
        url: str,
        start_time: float,
        duration: float = 5.0,
        output_path: Optional[Path] = None,
    ) -> Optional[Path]:
        """
        Download a specific segment of a video.

        Args:
            url: YouTube video URL
            start_time: Start time in seconds
            duration: Duration of segment in seconds
            output_path: Output file path (optional, creates temp file if not provided)

        Returns:
            Path to downloaded segment or None if failed
        """
        if not self.ytdlp_available:
            return None

        # Format times
        start_str = self._format_time(start_time)
        end_time = start_time + duration
        end_str = self._format_time(end_time)

        # Create output path if not provided
        if output_path is None:
            temp_dir = Path(tempfile.gettempdir()) / "media_flayer"
            temp_dir.mkdir(exist_ok=True)
            # Use unique temp file to avoid collisions when extracting multiple screenshots
            import uuid
            unique_id = uuid.uuid4().hex[:8]
            output_path = temp_dir / f"segment_{int(start_time)}_{unique_id}.mp4"

        try:
            # Use yt-dlp to download just the segment
            cmd = [
                "yt-dlp",
                "--download-sections", f"*{start_str}-{end_str}",
                "-f", "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720][ext=mp4]/best",
                "--merge-output-format", "mp4",
                "-o", str(output_path),
                "--no-playlist",
                "--quiet",
                url,
            ]

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=60,
            )

            if result.returncode == 0 and output_path.exists():
                return output_path

            return None

        except subprocess.TimeoutExpired:
            return None
        except Exception:
            return None

    def extract_frame(
        self,
        video_path: Path,
        timestamp: float,
        output_path: Path,
        quality: int = 2,
    ) -> bool:
        """
        Extract a single frame from a video at a specific timestamp.

        Args:
            video_path: Path to video file
            timestamp: Timestamp in seconds
            output_path: Output image path
            quality: JPEG quality (1-31, lower is better)

        Returns:
            True if successful, False otherwise
        """
        if not self.ffmpeg_available:
            return False

        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)

            cmd = [
                "ffmpeg",
                "-y",  # Overwrite output
                "-ss", str(timestamp),  # Seek to timestamp
                "-i", str(video_path),  # Input file
                "-frames:v", "1",  # Extract 1 frame
                "-q:v", str(quality),  # Quality
                str(output_path),
            ]

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30,
            )

            return result.returncode == 0 and output_path.exists()

        except subprocess.TimeoutExpired:
            return False
        except Exception:
            return False

    def is_black_frame(self, image_path: Path, threshold: float = 15.0, dark_ratio: float = 0.95) -> bool:
        """
        Detect if an image is mostly black/dark (useless screenshot).

        Args:
            image_path: Path to image file
            threshold: Pixel brightness threshold (0-255). Pixels below this are "dark"
            dark_ratio: Ratio of dark pixels needed to consider frame "black"

        Returns:
            True if image is mostly black/dark
        """
        if not self.ffmpeg_available or not image_path.exists():
            return False

        try:
            # Use ffprobe to get image stats - specifically mean brightness
            cmd = [
                "ffprobe",
                "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "frame=pkt_pts_time",
                "-of", "default=noprint_wrappers=1",
                str(image_path),
            ]

            # Alternative: use ffmpeg to compute mean pixel value
            # This calculates the average brightness of the image
            cmd = [
                "ffmpeg",
                "-i", str(image_path),
                "-vf", "blackframe=threshold=32:amount=0",
                "-f", "null",
                "-",
            ]

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=10,
            )

            # Check stderr for blackframe detection output
            # blackframe filter outputs: "frame:X pblack:Y" where Y is percentage of black pixels
            output = result.stderr
            if "pblack:" in output:
                # Extract pblack percentage
                for line in output.split('\n'):
                    if "pblack:" in line:
                        try:
                            # Format: [blackframe @ ...] frame:0 pblack:99
                            pblack_str = line.split("pblack:")[1].split()[0]
                            pblack = float(pblack_str)
                            is_black = pblack >= (dark_ratio * 100)
                            if is_black:
                                logger.debug(f"Black frame detected: {image_path.name} (pblack={pblack}%)")
                            return is_black
                        except (IndexError, ValueError):
                            pass

            # Alternative method: use imagemagick-style check via ffmpeg
            # If blackframe didn't output anything, try mean brightness
            cmd2 = [
                "ffmpeg",
                "-i", str(image_path),
                "-vf", "signalstats",
                "-f", "null",
                "-frames:v", "1",
                "-",
            ]

            result2 = subprocess.run(
                cmd2,
                capture_output=True,
                text=True,
                timeout=10,
            )

            # Look for YAVG (luma average) in output
            for line in result2.stderr.split('\n'):
                if "YAVG:" in line or "Parsed_signalstats" in line:
                    try:
                        # Try to find YAVG value
                        if "YAVG:" in line:
                            yavg_str = line.split("YAVG:")[1].split()[0]
                            yavg = float(yavg_str)
                            is_black = yavg < threshold
                            if is_black:
                                logger.debug(f"Dark frame detected: {image_path.name} (YAVG={yavg})")
                            return is_black
                    except (IndexError, ValueError):
                        pass

            return False

        except subprocess.TimeoutExpired:
            return False
        except Exception as e:
            logger.debug(f"Error checking black frame: {e}")
            return False

    def is_white_frame(self, image_path: Path, threshold: float = 240.0, bright_ratio: float = 0.95) -> bool:
        """
        Detect if an image is mostly white/bright (useless screenshot).

        Args:
            image_path: Path to image file
            threshold: Pixel brightness threshold (0-255). Pixels above this are "bright"
            bright_ratio: Ratio of bright pixels needed to consider frame "white"

        Returns:
            True if image is mostly white/bright
        """
        if not self.ffmpeg_available or not image_path.exists():
            return False

        try:
            # Use signalstats to get average brightness
            cmd = [
                "ffmpeg",
                "-i", str(image_path),
                "-vf", "signalstats",
                "-f", "null",
                "-frames:v", "1",
                "-",
            ]

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=10,
            )

            # Look for YAVG (luma average) in output
            for line in result.stderr.split('\n'):
                if "YAVG:" in line:
                    try:
                        yavg_str = line.split("YAVG:")[1].split()[0]
                        yavg = float(yavg_str)
                        is_white = yavg > threshold
                        if is_white:
                            logger.debug(f"White frame detected: {image_path.name} (YAVG={yavg})")
                        return is_white
                    except (IndexError, ValueError):
                        pass

            return False

        except subprocess.TimeoutExpired:
            return False
        except Exception as e:
            logger.debug(f"Error checking white frame: {e}")
            return False

    def is_low_contrast(self, image_path: Path, threshold: float = 20.0) -> bool:
        """
        Detect if an image has low contrast (blurry or uninteresting).

        Args:
            image_path: Path to image file
            threshold: Standard deviation threshold. Below this is "low contrast"

        Returns:
            True if image has low contrast
        """
        if not self.ffmpeg_available or not image_path.exists():
            return False

        try:
            # Use signalstats to get standard deviation (contrast measure)
            cmd = [
                "ffmpeg",
                "-i", str(image_path),
                "-vf", "signalstats",
                "-f", "null",
                "-frames:v", "1",
                "-",
            ]

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=10,
            )

            # Look for YSTDEV (luma standard deviation) in output
            for line in result.stderr.split('\n'):
                if "YSTDEV:" in line:
                    try:
                        ystdev_str = line.split("YSTDEV:")[1].split()[0]
                        ystdev = float(ystdev_str)
                        is_low = ystdev < threshold
                        if is_low:
                            logger.debug(f"Low contrast detected: {image_path.name} (YSTDEV={ystdev})")
                        return is_low
                    except (IndexError, ValueError):
                        pass

            return False

        except subprocess.TimeoutExpired:
            return False
        except Exception as e:
            logger.debug(f"Error checking contrast: {e}")
            return False

    def is_quality_screenshot(self, image_path: Path) -> bool:
        """
        Check if a screenshot meets quality standards.

        Returns:
            True if screenshot is good quality, False if it should be rejected
        """
        if not image_path.exists():
            return False

        # Check for bad frame types
        if self.is_black_frame(image_path):
            logger.info(f"Rejecting black frame: {image_path.name}")
            return False

        if self.is_white_frame(image_path):
            logger.info(f"Rejecting white frame: {image_path.name}")
            return False

        if self.is_low_contrast(image_path):
            logger.info(f"Rejecting low contrast frame: {image_path.name}")
            return False

        return True

    def extract_screenshot_from_url(
        self,
        url: str,
        timestamp: float,
        output_path: Path,
        quality: int = 2,
    ) -> bool:
        """
        Extract a screenshot from a YouTube video at a specific timestamp.

        This downloads a small segment around the timestamp and extracts a frame.

        Args:
            url: YouTube video URL
            timestamp: Timestamp in seconds
            output_path: Output image path
            quality: JPEG quality (1-31, lower is better)

        Returns:
            True if successful, False otherwise
        """
        # Download a small segment (3 seconds before to 2 seconds after)
        segment_start = max(0, timestamp - 1)
        segment = self.download_segment(url, segment_start, duration=3.0)

        if segment is None:
            return False

        try:
            # Extract frame at the relative timestamp within the segment
            relative_timestamp = timestamp - segment_start
            success = self.extract_frame(segment, relative_timestamp, output_path, quality)

            return success

        finally:
            # Clean up temporary segment
            if segment and segment.exists():
                try:
                    segment.unlink()
                except Exception:
                    pass

    def extract_multiple_screenshots(
        self,
        url: str,
        timestamps: list[float],
        output_dir: Path,
        quality: int = 2,
        callback=None,
        enable_quality_filter: bool = True,
        max_attempts: int = 3,
    ) -> dict[float, Optional[Path]]:
        """
        Extract screenshots at multiple timestamps with quality filtering.

        Args:
            url: YouTube video URL
            timestamps: List of timestamps in seconds
            output_dir: Output directory for screenshots
            quality: JPEG quality (1-31, lower is better)
            callback: Optional callback(timestamp, success, path) for progress
            enable_quality_filter: If True, reject low-quality screenshots
            max_attempts: Max attempts per timestamp to find quality screenshot

        Returns:
            Dict mapping timestamps to output paths (or None if failed)
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        results = {}

        for i, timestamp in enumerate(timestamps):
            best_screenshot = None

            if enable_quality_filter and max_attempts > 1:
                # Try multiple timestamps around the target to find a quality frame
                # Try: exact timestamp, +0.5s, -0.5s, +1s, -1s
                offsets = [0.0, 0.5, -0.5, 1.0, -1.0][:max_attempts]

                for offset in offsets:
                    attempt_timestamp = max(0, timestamp + offset)
                    time_str = self._format_time_filename(timestamp)
                    temp_output = output_dir / f"{time_str}_attempt_{offset}.jpg"

                    # Extract screenshot
                    success = self.extract_screenshot_from_url(url, attempt_timestamp, temp_output, quality)

                    if success:
                        # Check quality
                        if self.is_quality_screenshot(temp_output):
                            # Good quality - use this one
                            final_path = output_dir / f"{time_str}.jpg"
                            if temp_output != final_path:
                                temp_output.rename(final_path)
                            best_screenshot = final_path
                            logger.info(f"Quality screenshot found at {timestamp}+{offset}s")
                            break
                        else:
                            # Bad quality - delete and try next
                            temp_output.unlink()
                            logger.debug(f"Screenshot at {timestamp}+{offset}s failed quality check")

                if best_screenshot:
                    results[timestamp] = best_screenshot
                    if callback:
                        callback(timestamp, True, best_screenshot)
                else:
                    logger.warning(f"Could not find quality screenshot for timestamp {timestamp}")
                    results[timestamp] = None
                    if callback:
                        callback(timestamp, False, None)
            else:
                # No quality filter - just extract single screenshot
                time_str = self._format_time_filename(timestamp)
                output_path = output_dir / f"{time_str}.jpg"

                success = self.extract_screenshot_from_url(url, timestamp, output_path, quality)

                if success:
                    results[timestamp] = output_path
                else:
                    results[timestamp] = None

                if callback:
                    callback(timestamp, success, output_path if success else None)

        return results

    def download_thumbnail(self, thumbnail_url: str, output_path: Path) -> Optional[Path]:
        """Download a video thumbnail image to `output_path` without downloading the whole video.

        Returns the Path if successful, or None on failure.
        """
        if not thumbnail_url:
            return None

        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)

            resp = requests.get(thumbnail_url, timeout=20)
            if resp.status_code == 200:
                with open(output_path, "wb") as f:
                    f.write(resp.content)
                return output_path

            return None
        except Exception:
            return None

    def _format_time(self, seconds: float) -> str:
        """Format seconds as HH:MM:SS or MM:SS for yt-dlp."""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)

        if hours > 0:
            return f"{hours}:{minutes:02d}:{secs:02d}"
        return f"{minutes}:{secs:02d}"

    def _format_time_filename(self, seconds: float) -> str:
        """Format seconds as safe filename string (MM_SS or HH_MM_SS)."""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)

        if hours > 0:
            return f"{hours:02d}_{minutes:02d}_{secs:02d}"
        return f"{minutes:02d}_{secs:02d}"


# Convenience function
def extract_screenshot(
    url: str,
    timestamp: float,
    output_path: Path,
    quality: int = 2,
) -> bool:
    """
    Extract a screenshot from a YouTube video.

    Args:
        url: YouTube video URL
        timestamp: Timestamp in seconds
        output_path: Output image path
        quality: JPEG quality (1-31, lower is better)

    Returns:
        True if successful, False otherwise
    """
    extractor = ScreenshotExtractor()
    return extractor.extract_screenshot_from_url(url, timestamp, output_path, quality)
