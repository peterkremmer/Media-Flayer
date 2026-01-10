"""Data models for YouTube Summarizer."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from pathlib import Path
from enum import Enum
import json


class MediaType(str, Enum):
    """Type of media being processed."""
    VIDEO = "video"
    AUDIO = "audio"
    UNKNOWN = "unknown"


class SourceType(str, Enum):
    """Source of media input."""
    YOUTUBE = "youtube"
    LOCAL = "local"


@dataclass
class Article:
    """A news-style article generated from video transcript."""

    headline: str
    subheadline: str
    content: str  # Full article in Markdown
    image_timestamps: list[float] = field(default_factory=list)  # Timestamps for screenshots
    image_paths: list[str] = field(default_factory=list)  # Paths to captured screenshots
    
    # Source attribution metadata
    video_url: Optional[str] = None  # YouTube URL for source
    video_title: Optional[str] = None  # Original video title
    channel_name: Optional[str] = None  # Creator/channel name
    creator: Optional[str] = None  # Creator/author name (may differ from channel)
    publish_date: Optional[str] = None  # Video publish date (ISO format)
    video_duration: Optional[int] = None  # Video duration in seconds

    def to_dict(self) -> dict:
        return {
            "headline": self.headline,
            "subheadline": self.subheadline,
            "content": self.content,
            "image_timestamps": self.image_timestamps,
            "image_paths": self.image_paths,
            "video_url": self.video_url,
            "video_title": self.video_title,
            "channel_name": self.channel_name,
            "creator": self.creator,
            "publish_date": self.publish_date,
            "video_duration": self.video_duration,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Article":
        return cls(
            headline=data.get("headline", ""),
            subheadline=data.get("subheadline", ""),
            content=data.get("content", ""),
            image_timestamps=data.get("image_timestamps", []),
            image_paths=data.get("image_paths", []),
            video_url=data.get("video_url"),
            video_title=data.get("video_title"),
            channel_name=data.get("channel_name"),
            creator=data.get("creator"),
            publish_date=data.get("publish_date"),
            video_duration=data.get("video_duration"),
        )
    
    def get_source_attribution(self) -> str:
        """Generate a formatted source attribution line."""
        if not self.video_url:
            return ""
        
        parts = []
        if self.creator:
            parts.append(self.creator)
        elif self.channel_name:
            parts.append(self.channel_name)
        
        if self.publish_date:
            parts.append(self.publish_date)
        
        attribution = " | ".join(parts) if parts else "Source: "
        return f"**Source:** [{self.video_title or 'YouTube'}]({self.video_url}) — {attribution}"


@dataclass
class TranscriptSection:
    """A logical section/paragraph of the transcript with associated visual."""

    start_time: float  # Start timestamp in seconds
    end_time: float  # End timestamp in seconds
    title: str  # Section title/topic (AI-generated)
    content: str  # The grouped transcript text (cleaned up)
    key_point: str = ""  # One sentence summary
    screenshot_path: Optional[str] = None
    screenshot_description: Optional[str] = None  # Vision AI description

    @property
    def timestamp_str(self) -> str:
        """Format as MM:SS - MM:SS range."""
        def fmt(secs):
            hours = int(secs // 3600)
            minutes = int((secs % 3600) // 60)
            seconds = int(secs % 60)
            if hours > 0:
                return f"{hours}:{minutes:02d}:{seconds:02d}"
            return f"{minutes}:{seconds:02d}"

        return f"{fmt(self.start_time)} - {fmt(self.end_time)}"

    @property
    def duration(self) -> float:
        """Duration of this section in seconds."""
        return self.end_time - self.start_time

    @property
    def midpoint(self) -> float:
        """Middle timestamp of this section."""
        return (self.start_time + self.end_time) / 2

    def youtube_url_param(self, base_url: str = "") -> str:
        """Return YouTube URL parameter for this section's start time.
        
        Args:
            base_url: Optional base YouTube URL (e.g., https://www.youtube.com/watch?v=abc123)
                     If provided, returns full URL with timestamp
                     If empty, returns just the t= parameter
        """
        t = int(self.start_time)
        if base_url:
            return f"{base_url}&t={t}"
        return f"t={t}"

    def to_dict(self) -> dict:
        return {
            "start_time": self.start_time,
            "end_time": self.end_time,
            "title": self.title,
            "content": self.content,
            "key_point": self.key_point,
            "screenshot_path": self.screenshot_path,
            "screenshot_description": self.screenshot_description,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "TranscriptSection":
        return cls(
            start_time=data.get("start_time", 0),
            end_time=data.get("end_time", 0),
            title=data.get("title", ""),
            content=data.get("content", ""),
            key_point=data.get("key_point", ""),
            screenshot_path=data.get("screenshot_path"),
            screenshot_description=data.get("screenshot_description"),
        )


@dataclass
class Quote:
    """Represents a notable quote from a video with timestamp and context."""

    text: str  # The actual quote (verbatim from transcript)
    timestamp: float  # Seconds from start of video where quote occurs
    section_index: Optional[int] = None  # Which transcript section this quote is from
    speaker: Optional[str] = None  # Who said it (if identifiable from context)
    importance_score: float = 0.0  # 0-1 score of how important this quote is
    context_before: str = ""  # Surrounding text for context (previous 1-2 sentences)
    context_after: str = ""  # Surrounding text for context (next 1-2 sentences)

    @property
    def timestamp_str(self) -> str:
        """Format timestamp as MM:SS or HH:MM:SS."""
        hours = int(self.timestamp // 3600)
        minutes = int((self.timestamp % 3600) // 60)
        seconds = int(self.timestamp % 60)

        if hours > 0:
            return f"{hours}:{minutes:02d}:{seconds:02d}"
        return f"{minutes}:{seconds:02d}"

    def youtube_url_at_quote(self, base_url: str) -> str:
        """Return YouTube URL that jumps to this quote.
        
        Args:
            base_url: Base YouTube URL (e.g., https://www.youtube.com/watch?v=abc123)
        
        Returns:
            Full URL with timestamp parameter
        """
        return f"{base_url}&t={int(self.timestamp)}"

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "timestamp": self.timestamp,
            "section_index": self.section_index,
            "speaker": self.speaker,
            "importance_score": self.importance_score,
            "context_before": self.context_before,
            "context_after": self.context_after,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Quote":
        return cls(
            text=data.get("text", ""),
            timestamp=data.get("timestamp", 0.0),
            section_index=data.get("section_index"),
            speaker=data.get("speaker"),
            importance_score=data.get("importance_score", 0.0),
            context_before=data.get("context_before", ""),
            context_after=data.get("context_after", ""),
        )


@dataclass
class KeyMoment:
    """Represents a key moment in a video with optional screenshot."""

    timestamp: float  # Seconds from start
    title: str
    description: str
    importance: str = ""
    screenshot_path: Optional[str] = None
    vision_description: Optional[str] = None  # Context-aware vision analysis
    is_ad: bool = False

    @property
    def timestamp_str(self) -> str:
        """Format timestamp as MM:SS or HH:MM:SS."""
        hours = int(self.timestamp // 3600)
        minutes = int((self.timestamp % 3600) // 60)
        seconds = int(self.timestamp % 60)

        if hours > 0:
            return f"{hours}:{minutes:02d}:{seconds:02d}"
        return f"{minutes}:{seconds:02d}"

    @property
    def youtube_link_param(self) -> str:
        """Return the t= parameter for YouTube URL."""
        return f"t={int(self.timestamp)}"

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp,
            "title": self.title,
            "description": self.description,
            "importance": self.importance,
            "screenshot_path": self.screenshot_path,
            "vision_description": self.vision_description,
            "is_ad": self.is_ad,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "KeyMoment":
        # Provide defaults for backward compatibility
        return cls(
            timestamp=data.get("timestamp", 0),
            title=data.get("title", ""),
            description=data.get("description", ""),
            importance=data.get("importance", ""),
            screenshot_path=data.get("screenshot_path"),
            vision_description=data.get("vision_description"),
            is_ad=data.get("is_ad", False),
        )


@dataclass
class Summary:
    """Represents the AI-generated summary of a video."""

    brief: str  # 2-3 sentence summary
    key_points: list[str] = field(default_factory=list)
    topics: list[str] = field(default_factory=list)
    key_moments: list[KeyMoment] = field(default_factory=list)  # Legacy, kept for compatibility
    transcript_sections: list[TranscriptSection] = field(default_factory=list)  # Grouped transcript
    quotes: list[Quote] = field(default_factory=list)  # Notable quotes with timestamps
    article: Optional[Article] = None  # News-style article output
    detail_level: str = "standard"  # brief, standard, detailed

    def to_dict(self) -> dict:
        return {
            "brief": self.brief,
            "key_points": self.key_points,
            "topics": self.topics,
            "key_moments": [km.to_dict() for km in self.key_moments],
            "transcript_sections": [ts.to_dict() for ts in self.transcript_sections],
            "quotes": [q.to_dict() for q in self.quotes],
            "article": self.article.to_dict() if self.article else None,
            "detail_level": self.detail_level,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Summary":
        key_moments = [KeyMoment.from_dict(km) for km in data.get("key_moments", [])]
        transcript_sections = [TranscriptSection.from_dict(ts) for ts in data.get("transcript_sections", [])]
        quotes = [Quote.from_dict(q) for q in data.get("quotes", [])]
        article = Article.from_dict(data["article"]) if data.get("article") else None
        return cls(
            brief=data.get("brief", ""),
            key_points=data.get("key_points", []),
            topics=data.get("topics", []),
            key_moments=key_moments,
            transcript_sections=transcript_sections,
            quotes=quotes,
            article=article,
            detail_level=data.get("detail_level", "standard"),
        )


@dataclass
class Video:
    """Represents a YouTube video or local audio file with its metadata and summary."""

    video_id: str
    url: str
    title: str
    channel: str
    duration: int  # Duration in seconds
    thumbnail_url: Optional[str] = None
    thumbnail_path: Optional[str] = None
    description: Optional[str] = None

    # Media type information
    media_type: MediaType = MediaType.VIDEO
    source_type: SourceType = SourceType.YOUTUBE

    # Processing data
    transcript_raw: Optional[list[dict]] = None  # Raw transcript with timestamps
    transcript_text: Optional[str] = None  # Clean text transcript
    summary: Optional[Summary] = None

    # Metadata
    processed_at: Optional[datetime] = None
    tags: list[str] = field(default_factory=list)

    # Storage paths (relative to data/videos/{video_id}/)
    data_dir: Optional[str] = None

    @property
    def youtube_url(self) -> str:
        """Return the full URL (YouTube for videos, file path for audio)."""
        if self.media_type == MediaType.AUDIO:
            return self.url  # For audio, url is the file path or download URL
        return f"https://www.youtube.com/watch?v={self.video_id}"

    @property
    def duration_str(self) -> str:
        """Format duration as MM:SS or HH:MM:SS."""
        hours = self.duration // 3600
        minutes = (self.duration % 3600) // 60
        seconds = self.duration % 60

        if hours > 0:
            return f"{hours}:{minutes:02d}:{seconds:02d}"
        return f"{minutes}:{seconds:02d}"

    def get_youtube_url_at_time(self, timestamp: float) -> str:
        """Return YouTube URL that starts at a specific timestamp."""
        return f"{self.youtube_url}&t={int(timestamp)}"

    def get_data_path(self, base_dir: Path) -> Path:
        """Get the data directory path for this video."""
        return base_dir / "videos" / self.video_id

    def to_dict(self) -> dict:
        return {
            "video_id": self.video_id,
            "url": self.url,
            "title": self.title,
            "channel": self.channel,
            "duration": self.duration,
            "thumbnail_url": self.thumbnail_url,
            "thumbnail_path": self.thumbnail_path,
            "description": self.description,
            "transcript_text": self.transcript_text,
            "summary": self.summary.to_dict() if self.summary else None,
            "processed_at": self.processed_at.isoformat() if self.processed_at else None,
            "tags": self.tags,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Video":
        summary = Summary.from_dict(data["summary"]) if data.get("summary") else None
        processed_at = datetime.fromisoformat(data["processed_at"]) if data.get("processed_at") else None

        return cls(
            video_id=data["video_id"],
            url=data["url"],
            title=data["title"],
            channel=data["channel"],
            duration=data["duration"],
            thumbnail_url=data.get("thumbnail_url"),
            thumbnail_path=data.get("thumbnail_path"),
            description=data.get("description"),
            transcript_text=data.get("transcript_text"),
            summary=summary,
            processed_at=processed_at,
            tags=data.get("tags", []),
        )

    def save_metadata(self, base_dir: Path) -> None:
        """Save video metadata to JSON file."""
        data_path = self.get_data_path(base_dir)
        data_path.mkdir(parents=True, exist_ok=True)

        metadata_file = data_path / "metadata.json"
        with open(metadata_file, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2, ensure_ascii=False)

    @classmethod
    def load_metadata(cls, base_dir: Path, video_id: str) -> Optional["Video"]:
        """Load video metadata from JSON file."""
        metadata_file = base_dir / "videos" / video_id / "metadata.json"

        if not metadata_file.exists():
            return None

        with open(metadata_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        video = cls.from_dict(data)

        # Also load raw transcript if available
        transcript_file = base_dir / "videos" / video_id / "transcript.json"
        if transcript_file.exists():
            try:
                with open(transcript_file, "r", encoding="utf-8") as f:
                    video.transcript_raw = json.load(f)
            except (json.JSONDecodeError, IOError):
                pass

        return video


@dataclass
class ProcessingStatus:
    """Tracks the processing status of a video."""

    video_id: str
    stage: str = "pending"  # pending, fetching_metadata, extracting_transcript, summarizing, extracting_screenshots, analyzing_screenshots, complete, error
    progress: float = 0.0  # 0.0 to 1.0
    message: str = ""
    error: Optional[str] = None

    STAGES = [
        ("pending", "Waiting..."),
        ("fetching_metadata", "Fetching video info..."),
        ("extracting_transcript", "Extracting transcript..."),
        ("summarizing", "Generating summary..."),
        ("extracting_screenshots", "Capturing screenshots..."),
        ("analyzing_screenshots", "Analyzing screenshots with AI..."),
        ("complete", "Complete"),
        ("error", "Error"),
    ]

    def get_stage_display(self) -> str:
        """Get human-readable stage name."""
        for stage_id, display in self.STAGES:
            if stage_id == self.stage:
                return display
        return self.stage
