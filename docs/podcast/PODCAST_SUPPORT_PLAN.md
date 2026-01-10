# Podcast Support Implementation Plan for Media-Flayer

## Executive Summary

This document outlines a comprehensive plan to add podcast support to Media-Flayer. The system will enable users to:
- Download podcasts from RSS feeds or direct URLs
- Transcribe audio using Whisper (industry standard as of Jan 2026)
- Identify speakers and timestamps using pyannote.audio speaker diarization
- Generate summaries, key points, and articles from podcast content
- Export in multiple formats (Markdown, PDF, Obsidian, OneNote)

---

## Current Technology Assessment (January 2026)

### Speech Recognition: OpenAI Whisper ✓ BEST CHOICE

**Why Whisper is the best option:**

✅ **Industry Standard**
- 93k+ GitHub stars
- Latest release: v20250625 (June 2025)
- Actively maintained with recent updates
- Proven in production at scale

✅ **Performance**
- 6 model sizes: tiny, base, small, medium, large, turbo
- Turbo model (809M, ~6GB): 8x faster than large with minimal accuracy loss
- Multilingual support (99 languages)
- Word Error Rate (WER) <5% for most languages
- Handles diverse audio quality well

✅ **Features**
- Language detection
- Translation to English
- Timestamps for each word/segment
- Voice activity detection
- Can specify language or auto-detect

✅ **Deployment**
- Pure Python (pip install -U openai-whisper)
- Optional GPU acceleration
- Works offline (no API calls)
- Local processing = privacy

✅ **Alternatives Considered**
- Google Cloud Speech-to-Text: Cloud-based (privacy risk), proprietary
- Azure Speech Services: Cloud-based, requires subscription
- AssemblyAI: Cloud API, costs money
- PocketSphinx: Outdated, poor accuracy
- Mozilla DeepSpeech: Abandoned/deprecated

**Conclusion**: Whisper remains the best choice for 2026. No better open-source alternative exists.

---

### Speaker Diarization: pyannote.audio

**Why pyannote.audio is the best option:**

✅ **State-of-the-Art Performance**
- Latest: pyannote.audio 4.0.3 (Dec 2025)
- Open source (MIT license)
- 8.9k GitHub stars
- Used by 632+ projects

✅ **Models Available (as of Jan 2026)**

1. **Community-1 (Free, Open-Source)**
   - Requires HuggingFace account + free token
   - Diarization Error Rate (DER) ~8.5% on benchmark datasets
   - Runs locally on GPU or CPU
   - Good accuracy for most podcasts

2. **Precision-2 (Premium via pyannoteAI)**
   - Cloud-based or self-hosted
   - ~2.6x faster than community models
   - DER ~7.4% (better accuracy)
   - Free credits available
   - Optional upgrade path

✅ **Capabilities**
- Identifies individual speakers
- Outputs timestamps (speaker_ID: start_time - end_time)
- Handles overlapping speech
- Configurable speaker count (auto-detect or specify)
- Supports multiple languages

✅ **Integration**
- Python API (clean and simple)
- Returns structured timeline data
- Can combine with Whisper transcript

✅ **Alternatives Considered**
- Resemblyzer: Limited, not actively maintained
- Google's Speech Commands: Not designed for diarization
- Custom RNN/LSTM: Requires training, complex
- Industry APIs (Rev, Descript): Cloud-only, expensive

**Conclusion**: pyannote.audio is the clear leader for speaker diarization in 2026.

---

## Architecture Overview

```
Podcast Processing Pipeline
│
├─ INPUT SOURCES
│  ├─ RSS Feed URL → RSS Parser → Extract episodes
│  ├─ Direct URL → Download audio
│  └─ Podcast description → Parse for metadata
│
├─ AUDIO PROCESSING
│  ├─ Download audio (ffmpeg, requests, or yt-dlp variant)
│  ├─ Audio format conversion if needed
│  └─ Cache audio files locally
│
├─ ANALYSIS STAGE 1: TRANSCRIPTION
│  ├─ OpenAI Whisper (transcription + timestamps)
│  └─ Output: Full transcript with word timestamps
│
├─ ANALYSIS STAGE 2: SPEAKER IDENTIFICATION
│  ├─ pyannote.audio speaker diarization
│  ├─ Match speakers to transcript segments
│  └─ Output: "Speaker_1: [start-end] - text"
│
├─ ANALYSIS STAGE 3: SPEAKER METADATA
│  ├─ Extract from podcast description (hosts, guests)
│  ├─ Match diarization speaker_IDs to names
│  └─ Output: Speaker names + bios (if available)
│
├─ PROCESSING STAGE 4: CONTENT GENERATION
│  ├─ AI Summarization (use LLM)
│  ├─ Key points extraction
│  ├─ Article generation
│  ├─ Topic identification
│  └─ Output: Structured content
│
└─ OUTPUT/EXPORT
   ├─ Markdown (.md)
   ├─ PDF
   ├─ Obsidian vault format
   └─ OneNote (existing support)
```

---

## Detailed Implementation Plan

### Phase 1: Podcast Ingestion (Foundation)

#### 1.1 Podcast Source Module
**File**: `src/core/podcast_ingestion.py`

```python
class PodcastSource:
    """Base class for podcast sources"""
    
    def fetch_episodes(self) -> List[PodcastEpisode]:
        """Fetch podcast episodes"""
        pass

class RSSFeedSource(PodcastSource):
    """RSS feed parser"""
    
    def __init__(self, feed_url: str):
        self.feed_url = feed_url
    
    def fetch_episodes(self) -> List[PodcastEpisode]:
        # Parse RSS feed
        # Extract episode metadata (title, description, audio URL, publish date)
        # Return list of episodes
        pass

class DirectURLSource(PodcastSource):
    """Direct audio URL"""
    
    def __init__(self, url: str, metadata: dict):
        self.url = url
        self.metadata = metadata
    
    def fetch_episodes(self) -> List[PodcastEpisode]:
        # Return single episode from URL
        pass

class PodcastEpisode:
    """Podcast episode metadata"""
    
    def __init__(self):
        self.id: str              # Unique ID
        self.title: str           # Episode title
        self.description: str     # Episode description
        self.audio_url: str       # Audio file URL
        self.podcast_title: str   # Podcast/Series name
        self.hosts: List[str]     # Known hosts/presenters
        self.guests: List[str]    # Known guests
        self.publish_date: str    # Publication date
        self.duration: float      # Duration in seconds
        self.language: str        # Language (auto-detect)
```

#### 1.2 Audio Downloader
**File**: `src/core/podcast_audio.py`

```python
class PodcastAudioDownloader:
    """Download and cache podcast audio"""
    
    def __init__(self, cache_dir: Path = None):
        self.cache_dir = cache_dir or Path.home() / ".config/media-flayer/podcasts"
    
    def download(self, episode: PodcastEpisode) -> Path:
        """Download audio, return local path"""
        # Use requests or yt-dlp for reliable downloads
        # Store in cache with episode ID
        # Return local file path
        pass
    
    def get_audio_format_info(self, audio_path: Path) -> dict:
        """Get audio format info (codec, bitrate, channels, etc.)"""
        # Use ffmpeg to probe audio
        # Return format details
        pass
    
    def convert_if_needed(self, audio_path: Path) -> Path:
        """Convert to standard format (16kHz mono WAV/MP3)"""
        # Use ffmpeg to resample to 16kHz mono
        # Required for Whisper and pyannote
        pass
```

#### 1.3 Dependencies
```
requests >= 2.28
feedparser >= 6.0
yt-dlp >= 2025.1  # For robust podcast audio extraction
ffmpeg >= 1.4     # Audio processing
pydub >= 0.25     # Audio manipulation
```

---

### Phase 2: Audio Transcription

#### 2.1 Whisper Transcription Module
**File**: `src/core/podcast_transcription.py`

```python
class PodcastTranscriber:
    """Transcribe podcast audio using Whisper"""
    
    def __init__(self, model_size: str = "turbo"):
        # Load Whisper model (tiny, base, small, medium, large, turbo)
        # turbo = 809MB, 8x faster, minimal accuracy loss
        self.model = whisper.load_model(model_size)
        self.model_size = model_size
    
    def transcribe(self, audio_path: Path, language: str = None) -> TranscriptResult:
        """
        Transcribe audio file
        
        Returns:
            TranscriptResult with:
            - full_text: Complete transcript
            - segments: List of segments with timestamps
            - language: Detected language
            - duration: Audio duration
        """
        pass
    
    def detect_language(self, audio_path: Path) -> str:
        """Auto-detect language of audio"""
        pass

class TranscriptResult:
    """Transcription output"""
    
    def __init__(self):
        self.full_text: str                    # Complete transcript
        self.segments: List[TranscriptSegment] # Segments with timestamps
        self.language: str                     # Detected language
        self.duration: float                   # Duration in seconds
        self.confidence: float                 # Overall confidence score

class TranscriptSegment:
    """Individual transcript segment"""
    
    def __init__(self):
        self.id: int              # Segment ID
        self.start: float         # Start time in seconds
        self.end: float           # End time in seconds
        self.text: str            # Text for this segment
        self.confidence: float    # Confidence score
```

#### 2.2 Configuration
```python
# Settings for Whisper
WHISPER_MODELS = {
    "tiny": {"size_mb": 39, "speed": 10},
    "base": {"size_mb": 74, "speed": 7},
    "small": {"size_mb": 244, "speed": 4},
    "medium": {"size_mb": 769, "speed": 2},
    "large": {"size_mb": 1550, "speed": 1},
    "turbo": {"size_mb": 809, "speed": 8},  # Recommended for podcasts
}
```

---

### Phase 3: Speaker Diarization

#### 3.1 Speaker Diarization Module
**File**: `src/core/podcast_speakers.py`

```python
class PodcastSpeakerDiarizer:
    """Identify speakers and when they speak"""
    
    def __init__(self, use_premium: bool = False, api_token: str = None):
        """
        Initialize diarizer
        
        Args:
            use_premium: Use pyannoteAI precision-2 (faster, more accurate)
            api_token: HuggingFace token for community, or pyannoteAI token
        """
        if use_premium and api_token:
            self.pipeline = Pipeline.from_pretrained(
                "pyannote/speaker-diarization-precision-2",
                token=api_token
            )
        else:
            self.pipeline = Pipeline.from_pretrained(
                "pyannote/speaker-diarization-community-1",
                token=api_token or "hf_default"
            )
        self.use_gpu = torch.cuda.is_available()
        if self.use_gpu:
            self.pipeline.to(torch.device("cuda"))
    
    def diarize(
        self,
        audio_path: Path,
        num_speakers: int = None,
        min_speakers: int = 1,
        max_speakers: int = 10
    ) -> DiarizationResult:
        """
        Identify speakers in audio
        
        Returns:
            DiarizationResult with:
            - speaker_timeline: List of (start, end, speaker_id) tuples
            - num_speakers_detected: Count of unique speakers
            - speaker_durations: Dict of speaker_id -> total speaking time
        """
        # Apply diarization pipeline
        # Handle speaker count constraints
        # Return structured results
        pass

class DiarizationResult:
    """Speaker diarization output"""
    
    def __init__(self):
        self.speaker_timeline: List[SpeakerTurn]  # (start, end, speaker_id)
        self.num_speakers_detected: int            # Count of unique speakers
        self.speaker_durations: Dict[str, float]   # Speaker ID -> duration
        self.confidence_scores: Dict[str, float]   # Speaker ID -> avg confidence

class SpeakerTurn:
    """One speaker's turn"""
    
    def __init__(self, start: float, end: float, speaker_id: str):
        self.start = start
        self.end = end
        self.speaker_id = speaker_id
        self.duration = end - start
```

#### 3.2 Speaker Naming
**File**: `src/core/podcast_speaker_names.py`

```python
class SpeakerIdentifier:
    """Match diarization speaker IDs to actual names"""
    
    def __init__(self):
        self.speaker_map: Dict[str, SpeakerInfo] = {}
    
    def extract_from_description(
        self,
        episode: PodcastEpisode
    ) -> Dict[str, str]:
        """
        Extract host/guest names from podcast description
        
        Common patterns:
        - "Hosted by John Smith and Jane Doe"
        - "Guest: Bob Johnson"
        - "with [Name]" 
        
        Returns:
            Dict of speaker_id -> name
        """
        pass
    
    def match_speakers(
        self,
        diarization: DiarizationResult,
        known_names: List[str],
        transcript: TranscriptResult
    ) -> Dict[str, SpeakerInfo]:
        """
        Match diarization speaker IDs to actual people
        
        Strategy:
        1. If 2 speakers and 2 known names -> match by speaking patterns
        2. Extract names from first mention in transcript
        3. Use confidence scoring
        """
        pass

class SpeakerInfo:
    """Information about a speaker"""
    
    def __init__(self):
        self.speaker_id: str       # "speaker_0", "speaker_1", etc.
        self.name: str             # Actual name (if known)
        self.bio: str              # Bio/description (if available)
        self.duration: float       # Total speaking time
        self.turn_count: int       # Number of speaking turns
        self.confidence: float     # ID confidence (0-1)
```

---

### Phase 4: Podcast-to-Transcript Integration

#### 4.1 Combined Analysis
**File**: `src/core/podcast_analysis.py`

```python
class PodcastAnalyzer:
    """Combine transcription and speaker diarization"""
    
    def __init__(self, transcriber, diarizer):
        self.transcriber = transcriber
        self.diarizer = diarizer
    
    def analyze_episode(
        self,
        episode: PodcastEpisode,
        audio_path: Path
    ) -> PodcastTranscript:
        """
        Complete analysis: transcribe + diarize + identify speakers
        
        Returns:
            Fully annotated transcript with speaker labels and timestamps
        """
        # Transcribe audio
        transcript = self.transcriber.transcribe(audio_path)
        
        # Identify speakers
        diarization = self.diarizer.diarize(audio_path)
        
        # Match speakers to names
        speaker_info = SpeakerIdentifier().extract_from_description(episode)
        
        # Combine: annotate transcript with speakers
        annotated = self._annotate_transcript(
            transcript,
            diarization,
            speaker_info
        )
        
        return annotated
    
    def _annotate_transcript(
        self,
        transcript: TranscriptResult,
        diarization: DiarizationResult,
        speaker_names: Dict[str, str]
    ) -> PodcastTranscript:
        """
        Create transcript with speaker labels
        
        Output example:
        00:00-00:15 | Host (John Smith): "Welcome to the podcast..."
        00:15-00:45 | Guest (Jane Doe): "Thanks for having me..."
        00:45-01:30 | Host (John Smith): "So tell us about..."
        """
        pass

class PodcastTranscript:
    """Complete annotated transcript"""
    
    def __init__(self):
        self.episode: PodcastEpisode
        self.speaker_segments: List[SpeakerSegment]  # Annotated segments
        self.full_text: str                          # Full transcript
        self.speakers: Dict[str, SpeakerInfo]       # Speaker directory
        self.metadata: dict                          # Episode metadata

class SpeakerSegment:
    """Transcript segment with speaker"""
    
    def __init__(self):
        self.start: float
        self.end: float
        self.speaker_id: str
        self.speaker_name: str
        self.text: str
        self.duration: float
```

---

### Phase 5: Content Generation

#### 5.1 Podcast Summarization
**File**: `src/core/podcast_summarization.py`

```python
class PodcastSummarizer:
    """Generate summaries and key points from podcast"""
    
    def __init__(self, llm_backend):
        """
        Initialize with LLM backend (Ollama or AnythingLLM)
        Same system already used for YouTube summaries
        """
        self.llm = llm_backend
    
    def generate_summary(
        self,
        transcript: PodcastTranscript,
        detail_level: str = "standard"
    ) -> PodcastSummary:
        """
        Generate AI summary
        
        Includes:
        - Executive summary
        - Key discussion points
        - Quotes (with speaker attribution and timestamps)
        - Topics covered
        """
        pass
    
    def extract_key_points(
        self,
        transcript: PodcastTranscript,
        max_points: int = 10
    ) -> List[KeyPoint]:
        """
        Extract key takeaways with timestamps
        
        Example:
        - [00:12:34] The future of AI in 2026
        - [00:25:18] Why remote work changed forever
        - [00:38:45] Tips for getting started
        """
        pass
    
    def generate_article(
        self,
        transcript: PodcastTranscript,
        style: str = "news"
    ) -> str:
        """
        Convert podcast to article format
        
        Styles:
        - news: News article format
        - blog: Blog post format
        - interview: Interview transcript format
        """
        pass

class PodcastSummary:
    """Summary output"""
    
    def __init__(self):
        self.title: str
        self.executive_summary: str
        self.key_points: List[KeyPoint]
        self.topics: List[str]
        self.quotes: List[Quote]
        self.duration: float
        self.speakers: List[SpeakerInfo]

class KeyPoint:
    """Single key point with timestamp"""
    
    def __init__(self):
        self.timestamp: float
        self.point: str
        self.speaker: str
        self.context: str  # Surrounding sentence for context

class Quote:
    """Direct quote with attribution"""
    
    def __init__(self):
        self.timestamp: float
        self.speaker: str
        self.text: str
```

---

### Phase 6: Export & Storage

#### 6.1 Podcast Export Module
**File**: `src/core/podcast_export.py`

```python
class PodcastMarkdownExporter:
    """Export podcast to Markdown format"""
    
    def export(self, transcript: PodcastTranscript, summary: PodcastSummary) -> str:
        """
        Export comprehensive podcast documentation
        
        Includes:
        - Metadata (title, date, duration, speakers)
        - Executive summary
        - Key points with timestamps
        - Full transcript with speaker labels
        - Timestamps for easy reference
        """
        output = []
        
        # Header
        output.append(f"# {transcript.episode.title}")
        output.append(f"**Podcast**: {transcript.episode.podcast_title}")
        output.append(f"**Date**: {transcript.episode.publish_date}")
        output.append(f"**Duration**: {self._format_duration(transcript.episode.duration)}")
        output.append("")
        
        # Speakers
        output.append("## Speakers")
        for speaker_id, info in transcript.speakers.items():
            output.append(f"- **{info.name}**: {info.bio or 'Guest'}")
        output.append("")
        
        # Summary
        output.append("## Summary")
        output.append(summary.executive_summary)
        output.append("")
        
        # Key Points
        output.append("## Key Points")
        for point in summary.key_points:
            timestamp = self._format_timestamp(point.timestamp)
            output.append(f"- [{timestamp}] {point.point}")
        output.append("")
        
        # Full Transcript
        output.append("## Full Transcript")
        for segment in transcript.speaker_segments:
            time_range = f"{self._format_timestamp(segment.start)}-{self._format_timestamp(segment.end)}"
            output.append(f"**{segment.speaker_name}** [{time_range}]")
            output.append(f"> {segment.text}")
            output.append("")
        
        return "\n".join(output)
```

#### 6.2 Data Storage
```python
# Storage structure
~/.config/media-flayer/podcasts/
├── feeds/
│   └── [feed_id]/
│       └── episodes.json      # Cached episode list
├── episodes/
│   └── [episode_id]/
│       ├── audio.mp3          # Downloaded audio
│       ├── metadata.json      # Episode info
│       ├── transcript.json    # Whisper output
│       ├── diarization.json   # pyannote output
│       └── analysis.json      # Combined analysis
├── cache/
│   └── models/
│       ├── whisper-turbo/     # Cached Whisper model
│       └── diarizer-community-1/  # Cached pyannote model
```

---

## Integration with Existing Media-Flayer Architecture

### Database Schema Updates
```python
# Extend Video model to support podcasts
class PodcastEpisode(Base):
    __tablename__ = "podcast_episodes"
    
    id: str = Column(String, primary_key=True)
    podcast_id: str = Column(String, ForeignKey("podcasts.id"))
    title: str = Column(String)
    description: str = Column(String)
    transcript: str = Column(Text)  # Full transcript
    summary: str = Column(Text)
    audio_url: str = Column(String)
    publish_date: datetime = Column(DateTime)
    
    # Podcast-specific fields
    speakers: JSON = Column(JSON)  # Speaker info
    is_analyzed: bool = Column(Boolean, default=False)
    analysis_date: datetime = Column(DateTime)

class Podcast(Base):
    __tablename__ = "podcasts"
    
    id: str = Column(String, primary_key=True)
    title: str = Column(String)
    description: str = Column(String)
    feed_url: str = Column(String)
    publisher: str = Column(String)
    image_url: str = Column(String)
```

### Settings Extension
```json
{
  "podcast": {
    "enabled": true,
    "whisper": {
      "model_size": "turbo",
      "language": "en",
      "cache_dir": "~/.config/media-flayer/podcasts"
    },
    "diarization": {
      "backend": "community-1",  // or "precision-2"
      "hf_token": "",
      "pyannote_token": "",
      "use_gpu": true,
      "num_speakers": null        // auto-detect
    },
    "sources": {
      "enabled_feeds": [
        "https://example.com/podcast/feed.xml"
      ]
    }
  }
}
```

### UI Integration
```
Settings Dialog
└── New Tab: "Podcasts"
    ├── Enable Podcasts
    ├── Podcast Feeds
    │   ├── Add Feed
    │   ├── Edit Feed
    │   └── Remove Feed
    ├── Transcription
    │   └── Whisper Model Size
    ├── Speaker Identification
    │   ├── Backend (community-1 / precision-2)
    │   └── HuggingFace Token (for models)
    └── Storage
        └── Cache Location
```

---

## Development Roadmap

### MVP (Minimum Viable Product) - Phase 1-3
**Timeline: 2-3 months**

✅ RSS feed parsing and episode fetching  
✅ Audio download and caching  
✅ Whisper transcription integration  
✅ pyannote speaker diarization  
✅ Speaker name extraction from descriptions  
✅ Basic UI to add podcast feeds  
✅ Store transcripts and analysis

### Phase 2: Content Generation
**Timeline: 1-2 months**

✅ Use existing LLM backend for summarization  
✅ Extract key points  
✅ Generate articles  
✅ Quote extraction with speaker attribution  

### Phase 3: Export & Polish
**Timeline: 1 month**

✅ Export to existing formats (Markdown, PDF, Obsidian, OneNote)  
✅ Podcast-specific UI in main window  
✅ Search/filter podcasts  
✅ Performance optimization  
✅ Error handling and logging  

### Phase 4: Advanced Features (Future)
**Timeline: Future releases**

- Full-text search across podcasts
- Episode comparison
- Automatic speaker recognition across episodes
- Podcast statistics (topics, speakers)
- Integration with podcast player apps
- Batch processing
- Scheduled downloads
- Transcript editing/correction UI

---

## Technical Requirements

### New Dependencies
```
# Transcription
openai-whisper>=1.0

# Speaker Diarization
pyannote.audio>=4.0.3
torch>=2.0

# Podcast Handling
feedparser>=6.0
yt-dlp>=2025.1
requests>=2.28
pydub>=0.25

# Optional: Performance
accelerate>=0.27  # For faster transformers
```

### Hardware Recommendations
- **CPU-only**: 2-4 hours per 1-hour podcast
- **GPU**: 30-45 minutes per 1-hour podcast (CUDA)
- **Storage**: ~500MB per hour of podcast (audio + models cache)
- **Memory**: 8GB minimum (16GB recommended for GPU)

### Model Sizes & Performance
```
Whisper Turbo:  809MB, ~8x faster than large
pyannote-community-1: Varies, ~100MB

Total model cache: ~1GB (downloaded once, reused)
```

---

## Quality & Performance Considerations

### Accuracy Targets
- Whisper: 2-5% WER (word error rate)
- Speaker Diarization: <10% DER (diarization error rate)
- Speaker ID: 85%+ accuracy for 2-speaker podcasts

### Optimization Strategies
- Model caching (load once, reuse)
- Segment processing for long podcasts
- GPU acceleration when available
- Audio preprocessing (normalization, silence removal)
- Concurrent analysis stages

### Error Handling
- Network failures (retry downloads)
- Invalid feeds (skip gracefully)
- OOM on low-memory systems (use smaller models)
- Corrupted audio (fallback to re-download)
- Incomplete analysis (resume from checkpoint)

---

## Comparison: Podcasts vs. YouTube Videos

| Feature | YouTube | Podcast |
|---------|---------|---------|
| Audio Source | Video + audio extraction | Direct audio/RSS |
| Primary Data | Transcript + screenshot | Full transcript + speaker attribution |
| Speakers | Typically 1 (presenter) | 2-N (hosts, guests, callers) |
| Duration | 10-60 min typical | 30 min - 3+ hours |
| Speaker ID | Often in title | Must be extracted/inferred |
| Processing Time | 5-20 min | 30 min - 2+ hours |
| Content Type | Videos, live streams | Episodes, series, archives |
| Metadata Source | YouTube API | RSS feed + description |

---

## Risk Mitigation

| Risk | Mitigation |
|------|-----------|
| Large model downloads | Lazy load, offer multiple sizes, cache aggressively |
| Slow processing | Show progress UI, allow background processing, batch jobs |
| Speaker ID errors | Show confidence scores, allow manual correction |
| Storage bloat | Configurable cache limits, cleanup old episodes |
| Memory issues | Offer CPU-only mode, segment processing, streaming |
| API rate limiting | RSS caching, respect feed update intervals |

---

## Success Metrics

✅ Can transcribe 1-hour podcast in <60 min (GPU)  
✅ Speaker identification >85% accurate for typical podcasts  
✅ Export to all formats (Markdown, PDF, Obsidian, OneNote)  
✅ Handles RSS feeds with 50+ episodes  
✅ Reasonable disk usage (<500MB per 1-hour episode)  
✅ Works on Windows, macOS, Linux  

---

## Conclusion

Adding podcast support is **highly feasible** with current open-source tools:

1. **Whisper** is definitively the best transcription solution (no better alternative exists)
2. **pyannote.audio** is the clear leader for speaker diarization
3. Integration with existing LLM backend for summarization
4. Can leverage existing export infrastructure

The implementation is well-scoped and can be done in phases. Start with MVP (transcription + speaker ID), then add content generation (summaries, articles).
