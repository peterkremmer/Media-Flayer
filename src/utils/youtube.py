"""YouTube URL utilities - validation, playlist extraction, etc."""

import re
from typing import Optional
import yt_dlp
from urllib.parse import urlparse


class AudioURL:
    """Utilities for working with audio file URLs."""

    AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".flac", ".aac", ".ogg", ".opus", ".wma"}

    @classmethod
    def is_audio_url(cls, url: str) -> bool:
        """Check if URL points to an audio file."""
        try:
            parsed = urlparse(url.lower())
            path = parsed.path
            return any(path.endswith(ext) for ext in cls.AUDIO_EXTENSIONS)
        except Exception:
            return False

    @classmethod
    def get_audio_filename(cls, url: str) -> str:
        """Extract filename from audio URL."""
        try:
            parsed = urlparse(url)
            path = parsed.path
            return path.split("/")[-1] or "audio"
        except Exception:
            return "audio"


class YouTubeURL:
    """Utilities for working with YouTube URLs."""

    # Regex patterns for different YouTube URL formats
    VIDEO_PATTERNS = [
        r"(?:youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/embed\/|youtube\.com\/v\/)([a-zA-Z0-9_-]{11})",
        r"^([a-zA-Z0-9_-]{11})$",  # Just the ID
    ]

    PLAYLIST_PATTERNS = [
        r"(?:youtube\.com\/playlist\?list=|youtube\.com\/watch\?.*list=)([a-zA-Z0-9_-]+)",
    ]

    CHANNEL_PATTERNS = [
        r"youtube\.com\/(?:channel|c|user)\/([a-zA-Z0-9_-]+)",
        r"youtube\.com\/@([a-zA-Z0-9_-]+)",
    ]

    @classmethod
    def extract_video_id(cls, url: str) -> Optional[str]:
        """Extract video ID from a YouTube URL."""
        for pattern in cls.VIDEO_PATTERNS:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
        return None

    @classmethod
    def extract_playlist_id(cls, url: str) -> Optional[str]:
        """Extract playlist ID from a YouTube URL."""
        for pattern in cls.PLAYLIST_PATTERNS:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
        return None

    @classmethod
    def is_video_url(cls, url: str) -> bool:
        """Check if URL is a valid YouTube video URL."""
        return cls.extract_video_id(url) is not None

    @classmethod
    def is_playlist_url(cls, url: str) -> bool:
        """Check if URL contains a playlist."""
        return cls.extract_playlist_id(url) is not None

    @classmethod
    def is_valid_url(cls, url: str) -> bool:
        """Check if URL is any valid YouTube URL."""
        return cls.is_video_url(url) or cls.is_playlist_url(url)

    @classmethod
    def get_url_type(cls, url: str) -> Optional[str]:
        """
        Determine the type of YouTube URL.

        Returns:
            'video', 'playlist', 'video_in_playlist', or None
        """
        has_video = cls.is_video_url(url)
        has_playlist = cls.is_playlist_url(url)

        if has_video and has_playlist:
            return "video_in_playlist"
        elif has_video:
            return "video"
        elif has_playlist:
            return "playlist"
        return None

    @classmethod
    def normalize_video_url(cls, url_or_id: str) -> Optional[str]:
        """Convert any video URL or ID to standard format."""
        video_id = cls.extract_video_id(url_or_id)
        if video_id:
            return f"https://www.youtube.com/watch?v={video_id}"
        return None

    @classmethod
    def get_video_url_at_time(cls, url_or_id: str, seconds: int) -> Optional[str]:
        """Get a YouTube URL that starts at a specific time."""
        video_id = cls.extract_video_id(url_or_id)
        if video_id:
            return f"https://www.youtube.com/watch?v={video_id}&t={seconds}"
        return None


class PlaylistExtractor:
    """Extract video information from YouTube playlists."""

    def __init__(self):
        self.ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": True,  # Don't download, just get info
            "ignoreerrors": True,
        }

    def get_playlist_info(self, playlist_url: str) -> Optional[dict]:
        """
        Get playlist metadata and video list.

        Returns:
            Dict with 'title', 'channel', 'video_count', and 'videos' list
        """
        try:
            with yt_dlp.YoutubeDL(self.ydl_opts) as ydl:
                info = ydl.extract_info(playlist_url, download=False)

                if not info:
                    return None

                videos = []
                entries = info.get("entries", [])

                for entry in entries:
                    if entry:  # Skip None entries (unavailable videos)
                        videos.append({
                            "video_id": entry.get("id"),
                            "title": entry.get("title", "Unknown"),
                            "url": entry.get("url") or f"https://www.youtube.com/watch?v={entry.get('id')}",
                            "duration": entry.get("duration"),
                            "channel": entry.get("uploader", entry.get("channel")),
                        })

                return {
                    "title": info.get("title", "Unknown Playlist"),
                    "channel": info.get("uploader", info.get("channel", "Unknown")),
                    "video_count": len(videos),
                    "videos": videos,
                }

        except Exception as e:
            print(f"Error extracting playlist: {e}")
            return None

    def get_video_ids(self, playlist_url: str) -> list[str]:
        """Get just the video IDs from a playlist."""
        info = self.get_playlist_info(playlist_url)
        if info:
            return [v["video_id"] for v in info["videos"] if v.get("video_id")]
        return []

    def get_video_urls(self, playlist_url: str) -> list[str]:
        """Get video URLs from a playlist."""
        info = self.get_playlist_info(playlist_url)
        if info:
            return [v["url"] for v in info["videos"] if v.get("url")]
        return []


class URLParser:
    """Parse and validate URLs from user input."""

    def __init__(self):
        self.playlist_extractor = PlaylistExtractor()

    def parse(self, text: str) -> list[dict]:
        """
        Parse user input and extract all valid YouTube URLs and audio URLs.

        Handles:
        - Single video URLs
        - Playlist URLs (extracts all videos)
        - Multiple URLs separated by newlines or spaces
        - Video IDs
        - Audio file URLs (.mp3, .wav, .m4a, .flac, .aac, .ogg, .opus, .wma)

        Returns:
            List of dicts with 'url', 'video_id', 'type', and 'source'
        """
        results = []
        seen_ids = set()

        # Split by common separators
        potential_urls = re.split(r'[\s,\n]+', text.strip())

        for item in potential_urls:
            if not item:
                continue

            # Check if it's an audio URL first
            if AudioURL.is_audio_url(item):
                # Generate ID from URL filename
                import hashlib
                audio_id = hashlib.md5(item.encode()).hexdigest()[:12]
                if audio_id not in seen_ids:
                    seen_ids.add(audio_id)
                    filename = AudioURL.get_audio_filename(item)
                    results.append({
                        "url": item,
                        "video_id": audio_id,
                        "type": "audio",
                        "source": item,
                        "title": filename,
                    })
                continue

            url_type = YouTubeURL.get_url_type(item)

            if url_type == "video" or url_type == "video_in_playlist":
                video_id = YouTubeURL.extract_video_id(item)
                if video_id and video_id not in seen_ids:
                    seen_ids.add(video_id)
                    results.append({
                        "url": YouTubeURL.normalize_video_url(item),
                        "video_id": video_id,
                        "type": "video",
                        "source": item,
                    })

            elif url_type == "playlist":
                # Extract all videos from playlist
                playlist_info = self.playlist_extractor.get_playlist_info(item)
                if playlist_info:
                    for video in playlist_info["videos"]:
                        video_id = video.get("video_id")
                        if video_id and video_id not in seen_ids:
                            seen_ids.add(video_id)
                            results.append({
                                "url": video["url"],
                                "video_id": video_id,
                                "type": "playlist_video",
                                "source": item,
                                "playlist_title": playlist_info["title"],
                            })

        return results

    def parse_single(self, url: str) -> Optional[dict]:
        """Parse a single URL."""
        results = self.parse(url)
        return results[0] if results else None


# Convenience functions
def is_valid_youtube_url(url: str) -> bool:
    """Check if URL is a valid YouTube URL."""
    return YouTubeURL.is_valid_url(url)


def extract_video_id(url: str) -> Optional[str]:
    """Extract video ID from URL."""
    return YouTubeURL.extract_video_id(url)


def get_playlist_videos(playlist_url: str) -> list[str]:
    """Get all video URLs from a playlist."""
    extractor = PlaylistExtractor()
    return extractor.get_video_urls(playlist_url)
