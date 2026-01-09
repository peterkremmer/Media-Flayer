"""Transcript extraction from YouTube videos."""

import logging
import re
from pathlib import Path
from typing import Optional
import yt_dlp

logger = logging.getLogger(__name__)

# Handle different versions of youtube_transcript_api
try:
    from youtube_transcript_api import YouTubeTranscriptApi
    # Try to import error classes - they may be at different locations
    try:
        from youtube_transcript_api._errors import (
            TranscriptsDisabled,
            NoTranscriptFound,
            VideoUnavailable,
        )
    except ImportError:
        from youtube_transcript_api import (
            TranscriptsDisabled,
            NoTranscriptFound,
            VideoUnavailable,
        )
    TRANSCRIPT_API_AVAILABLE = True
except ImportError:
    YouTubeTranscriptApi = None
    TranscriptsDisabled = Exception
    NoTranscriptFound = Exception
    VideoUnavailable = Exception
    TRANSCRIPT_API_AVAILABLE = False


class TranscriptExtractor:
    """Extract transcripts and metadata from YouTube videos."""

    @staticmethod
    def extract_video_id(url: str) -> Optional[str]:
        """Extract video ID from various YouTube URL formats."""
        patterns = [
            r"(?:youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/embed\/|youtube\.com\/v\/)([a-zA-Z0-9_-]{11})",
            r"^([a-zA-Z0-9_-]{11})$",  # Just the ID
        ]

        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)

        return None

    @staticmethod
    def is_valid_youtube_url(url: str) -> bool:
        """Check if the URL is a valid YouTube video URL."""
        return TranscriptExtractor.extract_video_id(url) is not None

    @staticmethod
    def get_video_metadata(url: str, cookies_from_browser: str = None, cookies_file: str = None) -> dict:
        """Fetch video metadata using yt-dlp.

        Args:
            url: YouTube video URL
            cookies_from_browser: Browser name to extract cookies from (chrome, firefox, edge)
            cookies_file: Path to a Netscape-format cookies file
        """
        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": False,
        }

        # Add cookie options if specified
        if cookies_from_browser:
            ydl_opts["cookiesfrombrowser"] = (cookies_from_browser,)
            logger.info(f"Using cookies from browser: {cookies_from_browser}")
        elif cookies_file and Path(cookies_file).exists():
            ydl_opts["cookiefile"] = cookies_file
            logger.info(f"Using cookies file: {cookies_file}")

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

            metadata = {
                "video_id": info.get("id"),
                "title": info.get("title", "Unknown Title"),
                "channel": info.get("uploader", info.get("channel", "Unknown Channel")),
                "channel_id": info.get("channel_id", ""),
                "uploader_id": info.get("uploader_id", ""),
                "duration": info.get("duration", 0),
                "thumbnail_url": info.get("thumbnail"),
                "description": info.get("description", ""),
                "view_count": info.get("view_count"),
                "upload_date": info.get("upload_date"),
                "tags": info.get("tags", []),
            }

            # Extract top comments (especially from OP)
            try:
                comments = TranscriptExtractor._extract_comments(
                    url,
                    metadata["channel_id"] or metadata["uploader_id"],
                    cookies_from_browser=cookies_from_browser,
                    cookies_file=cookies_file
                )
                metadata["comments"] = comments
            except Exception as e:
                logger.warning(f"Could not extract comments: {e}")
                metadata["comments"] = []

            return metadata

    @staticmethod
    def get_transcript(
        video_id: str, languages: list[str] = None
    ) -> tuple[list[dict], str]:
        """
        Fetch transcript from YouTube video.

        Args:
            video_id: YouTube video ID
            languages: List of language codes to try (default: ['en'])

        Returns:
            Tuple of (raw_transcript, clean_text)
            raw_transcript: List of {'text': str, 'start': float, 'duration': float}
            clean_text: Joined transcript text
        """
        if languages is None:
            languages = ["en"]

        if not TRANSCRIPT_API_AVAILABLE:
            raise ValueError("youtube_transcript_api package not installed")

        try:
            # Create API instance (new style API in 0.6.3+)
            api = YouTubeTranscriptApi()

            # Try to fetch transcript - the API will auto-select best available
            try:
                # fetch() returns FetchedTranscript which is iterable
                fetched = api.fetch(video_id, languages=languages)
                # Convert to list of dicts
                raw_transcript = [
                    {
                        "text": snippet.text,
                        "start": snippet.start,
                        "duration": snippet.duration,
                    }
                    for snippet in fetched
                ]
            except TypeError:
                # Older API or different method signature - try without languages kwarg
                fetched = api.fetch(video_id)
                raw_transcript = [
                    {
                        "text": snippet.text,
                        "start": snippet.start,
                        "duration": snippet.duration,
                    }
                    for snippet in fetched
                ]

            clean_text = TranscriptExtractor.clean_transcript(raw_transcript)
            return raw_transcript, clean_text

        except TranscriptsDisabled:
            raise ValueError(f"Transcripts are disabled for video {video_id}")
        except VideoUnavailable:
            raise ValueError(f"Video {video_id} is unavailable")
        except NoTranscriptFound:
            raise ValueError(f"No transcript found for video {video_id}")
        except Exception as e:
            # Try alternate approach with list() method
            try:
                api = YouTubeTranscriptApi()
                transcript_list = api.list(video_id)

                # Get the first available transcript
                for transcript in transcript_list:
                    # Check if it's in our preferred languages
                    if hasattr(transcript, 'language_code'):
                        if transcript.language_code in languages:
                            fetched = transcript.fetch()
                            raw_transcript = [
                                {
                                    "text": snippet.text,
                                    "start": snippet.start,
                                    "duration": snippet.duration,
                                }
                                for snippet in fetched
                            ]
                            clean_text = TranscriptExtractor.clean_transcript(raw_transcript)
                            return raw_transcript, clean_text

                # If no preferred language, use first available
                for transcript in transcript_list:
                    fetched = transcript.fetch()
                    raw_transcript = [
                        {
                            "text": snippet.text,
                            "start": snippet.start,
                            "duration": snippet.duration,
                        }
                        for snippet in fetched
                    ]
                    clean_text = TranscriptExtractor.clean_transcript(raw_transcript)
                    return raw_transcript, clean_text

                raise ValueError(f"No transcript found for video {video_id}")
            except Exception as inner_e:
                raise ValueError(f"Error fetching transcript for {video_id}: {str(e)} / {str(inner_e)}")

    @staticmethod
    def clean_transcript(raw_transcript: list[dict]) -> str:
        """Clean and format transcript text."""
        # Join all text segments
        text_parts = [segment["text"] for segment in raw_transcript]
        text = " ".join(text_parts)

        # Clean up common issues
        # Remove multiple spaces
        text = re.sub(r"\s+", " ", text)

        # Remove [Music], [Applause], etc.
        text = re.sub(r"\[.*?\]", "", text)

        # Fix common transcription artifacts
        text = text.replace("  ", " ")

        return text.strip()

    @staticmethod
    def get_transcript_context(
        raw_transcript: list[dict], timestamp: float, window: int = 30
    ) -> str:
        """
        Get transcript text within a time window around a timestamp.

        Args:
            raw_transcript: Raw transcript with timestamps
            timestamp: Target timestamp in seconds
            window: Number of seconds before and after to include

        Returns:
            Transcript text within the time window
        """
        context_parts = []

        for segment in raw_transcript:
            seg_start = segment["start"]
            seg_end = seg_start + segment["duration"]

            # Check if segment overlaps with our window
            window_start = timestamp - window
            window_end = timestamp + window

            if seg_end >= window_start and seg_start <= window_end:
                context_parts.append(segment["text"])

        return " ".join(context_parts).strip()

    @staticmethod
    def _extract_comments(
        url: str,
        uploader_id: str,
        max_comments: int = 10,
        cookies_from_browser: str = None,
        cookies_file: str = None
    ) -> list[dict]:
        """
        Extract top comments from YouTube video.

        Args:
            url: YouTube video URL
            uploader_id: Channel/uploader ID to identify OP comments
            max_comments: Maximum number of comments to extract
            cookies_from_browser: Browser to extract cookies from
            cookies_file: Path to cookies file

        Returns:
            List of comment dicts with author, text, is_op, likes, etc.
        """
        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "getcomments": True,
            "max_comments": max_comments,
            "skip_download": True,
            "extract_flat": False,
        }

        # Add cookie options
        if cookies_from_browser:
            ydl_opts["cookiesfrombrowser"] = (cookies_from_browser,)
        elif cookies_file and Path(cookies_file).exists():
            ydl_opts["cookiefile"] = cookies_file

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)

                raw_comments = info.get("comments", [])
                if not raw_comments:
                    return []

                # Sort by: OP first, then by likes
                comments = []
                for comment in raw_comments[:max_comments * 2]:  # Get more than needed for filtering
                    author_id = comment.get("author_id", "")
                    is_op = (author_id == uploader_id) if uploader_id else False

                    comments.append({
                        "author": comment.get("author", "Unknown"),
                        "author_id": author_id,
                        "text": comment.get("text", ""),
                        "likes": comment.get("like_count", 0),
                        "is_pinned": comment.get("is_pinned", False),
                        "is_op": is_op,
                        "timestamp": comment.get("timestamp"),
                    })

                # Sort: pinned first, then OP, then by likes
                comments.sort(
                    key=lambda x: (
                        not x["is_pinned"],  # Pinned first
                        not x["is_op"],      # OP second
                        -x["likes"]           # Then by likes descending
                    )
                )

                return comments[:max_comments]

        except Exception as e:
            logger.warning(f"Failed to extract comments: {e}")
            return []

    @staticmethod
    def get_transcript_at_time(
        raw_transcript: list[dict], timestamp: float
    ) -> Optional[str]:
        """Get the transcript text at a specific timestamp."""
        for segment in raw_transcript:
            seg_start = segment["start"]
            seg_end = seg_start + segment["duration"]

            if seg_start <= timestamp <= seg_end:
                return segment["text"]

        return None
