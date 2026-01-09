# Media Flayer - Project Plan & Documentation

> **Project Location**: `c:\ai\YouTube-Summarizer\` (to be renamed to `c:\ai\Media-Flayer\`)
> **Status**: Phase 5 In Progress - Extended Media Support
> **Last Updated**: 2026-01-06

---

## Project Rename

**Old Name**: YouTube Summarizer
**New Name**: **Media Flayer**

### Name Rationale
"Media Flayer" - Flays open media content to extract the essential information, like flaying removes the outer layer to reveal what's inside.

---

## Changelog

| Date | Version | Changes |
|------|---------|---------|
| 2026-01-06 | 0.1.0 | Initial plan created |
| 2026-01-06 | 0.2.0 | Added user preferences: equal LLM priority, segment downloads, portable storage |
| 2026-01-06 | 0.3.0 | Added context-aware vision model integration (MiniCPM-V) |
| 2026-01-06 | 0.3.1 | Added Ollama/AnythingLLM setup commands and model requirements |
| 2026-01-06 | 0.4.0 | **Phase 1 Complete**: Core models, transcript extraction, Ollama client, basic GUI |
| 2026-01-06 | 0.5.0 | **Phase 2 Complete**: Screenshot extraction, vision analysis, video card, AnythingLLM |
| 2026-01-06 | 0.6.0 | **Phase 3 Complete**: URL validation, processing queue, background workers, queue panel |
| 2026-01-06 | 0.7.0 | **Bug Fixes**: Fixed radio button styling, Ollama model detection, youtube_transcript_api compatibility |
| 2026-01-06 | 0.8.0 | **Phase 4 Complete**: SQLite FTS5 search, PDF export, Obsidian export, channel filters |
| 2026-01-06 | 0.9.0 | **Bug Fixes**: Fixed thumbnail not saving (now downloads independently of screenshots), increased max key moments to 25 |
| 2026-01-06 | 0.10.0 | **Planning**: Added Phase 6 (Extended Media Support) - auto-chapters, audio-only, multi-site support |
| 2026-01-06 | 0.11.0 | **UI Improvements**: Renamed to Media Flayer, fixed queue button, added delete/delete all/reprocess, overflow menu, images in summary view |

---

## Project Overview

A Windows-native PySide6 GUI application that:
1. Downloads transcripts from **YouTube, podcasts, and other video/audio platforms**
2. Generates AI summaries with key moments
3. Captures screenshots at key timestamps (for video content)
4. **Uses vision AI to describe screenshots WITH transcript context** (not just "man stands in front of window")
5. **Supports audio-only content** (podcasts, music discussions, audiobooks)
6. **Leverages auto-chapters** when available from the source
7. Facilitates export to note-taking apps (Obsidian, OneNote, clipboard)

### Inspiration
Based on workflow from [It's FOSS Community](https://itsfoss.community/t/summarize-youtube-videos-with-ollama-and-fabric/13653) but built as a native Windows GUI without WSL dependencies.

---

## User Preferences (Confirmed)

| Preference | Choice | Notes |
|------------|--------|-------|
| LLM Priority | Equal | User chooses on first run |
| Screenshot Strategy | Segment download | Less disk space |
| Storage Location | App folder | Portable installation |
| Note App Integration | Clipboard (primary), Obsidian, OneNote | |
| Vision Enhancement | Yes | Context-aware screenshot descriptions |
| Max Key Moments | 25 | Increased from 10 |

---

## Context-Aware Vision Analysis

### The Problem
Basic vision model output: *"A man stands in front of a window with a laptop"*

### The Solution
Pass transcript context + screenshot to vision model together:

```python
# Extract surrounding transcript context (±30 seconds from timestamp)
context = get_transcript_context(timestamp, window=30)

# Build context-aware prompt
prompt = f"""You are analyzing a screenshot from a YouTube video.

VIDEO CONTEXT (transcript from around this moment):
{context}

Based on both what you SEE in the image and the CONTEXT from the transcript,
describe what is being shown or demonstrated. Focus on:
- What concepts/information is being presented
- Any text, code, diagrams, or visuals on screen
- How this relates to the speaker's discussion

Provide a detailed, informative description."""

response = ollama.chat(
    model='minicpm-v',
    messages=[{
        'role': 'user',
        'content': prompt,
        'images': [screenshot_path]
    }]
)
```

### Example Output (Context-Aware)
*"The presenter is demonstrating Python list comprehension syntax. The screen shows VS Code with a code example: `squares = [x**2 for x in range(10)]`. The terminal output below displays `[0, 1, 4, 9, 16, 25, 36, 49, 64, 81]`. This corresponds to the explanation about how list comprehensions provide a concise way to create lists based on existing sequences."*

### Vision Model Options for RTX 4070 Ti (12GB VRAM)

| Model | VRAM | Speed | Quality | Command |
|-------|------|-------|---------|---------|
| **minicpm-v** (recommended) | ~4GB (int4) | ~2-5s/img | Excellent | `ollama pull minicpm-v` |
| llava:7b | ~8GB | ~3-6s/img | Good | `ollama pull llava:7b` |
| moondream | ~2GB | ~1-2s/img | Basic | `ollama pull moondream` |
| llama3.2-vision:11b | ~8-10GB | ~4-7s/img | Very Good | `ollama pull llama3.2-vision:11b` |

---

## Setup Instructions

### Prerequisites

#### 1. Install Python 3.11+
```cmd
winget install Python.Python.3.11
```

#### 2. Install FFmpeg (required for screenshots)
```cmd
winget install Gyan.FFmpeg
```
Or download from https://ffmpeg.org/download.html and add to PATH.

#### 3. Install Ollama
```cmd
winget install Ollama.Ollama
```
Or download from https://ollama.com/download

### Ollama Model Setup

```cmd
# Start Ollama service (runs in background)
ollama serve

# Pull text summarization model (choose one)
ollama pull llama3.1:8b          # Recommended: good balance
ollama pull mistral:7b           # Alternative: fast
ollama pull qwen2.5:7b           # Alternative: good for technical content

# Pull vision model for screenshot analysis
ollama pull minicpm-v            # Recommended: best quality/size ratio
ollama pull llava:7b             # Alternative: good general purpose

# Verify models are installed
ollama list
```

### AnythingLLM Setup (Alternative)

1. **Install AnythingLLM Desktop**
   - Download from https://anythingllm.com/ or use existing installation at `c:\ai\AnythingLLM\`

2. **Configure Local LLM Provider**
   - Open AnythingLLM → Settings → LLM Provider
   - Select "Ollama" and set URL to `http://localhost:11434`
   - Or use built-in LLM

3. **Get API Key**
   - Settings → Developer → API Keys → Create new key
   - Save the key for app configuration

4. **AnythingLLM API Endpoint**
   ```
   Base URL: http://localhost:3001/api
   ```

### Application Setup

```cmd
# Clone/create project directory
cd c:\ai
mkdir MediaMind
cd MediaMind

# Create virtual environment
python -m venv venv
venv\Scripts\activate

# Install dependencies (after requirements.txt is created)
pip install -r requirements.txt

# Run the application
python src/main.py
```

---

## Architecture

```
MediaMind/
├── .claude/
│   └── settings.local.json     # Claude Code settings
├── config/
│   ├── settings.json           # App settings (theme, LLM config, paths)
│   └── prompts.json            # Custom AI prompts
├── src/
│   ├── __init__.py
│   ├── main.py                 # Entry point
│   ├── core/
│   │   ├── __init__.py
│   │   ├── models.py           # Data models (Video, Summary, KeyMoment)
│   │   ├── transcript.py       # yt-dlp transcript extraction
│   │   ├── screenshot.py       # FFmpeg frame extraction
│   │   ├── vision.py           # Vision model integration
│   │   ├── search.py           # Full-text search (SQLite FTS5)
│   │   ├── chapters.py         # Auto-chapter detection (NEW)
│   │   ├── audio.py            # Audio-only processing (NEW)
│   │   └── export.py           # PDF/Markdown export
│   ├── llm/
│   │   ├── __init__.py
│   │   ├── base.py             # Abstract LLM interface
│   │   ├── ollama_client.py    # Ollama API client (text + vision)
│   │   └── anythingllm_client.py  # AnythingLLM API client
│   ├── gui/
│   │   ├── __init__.py
│   │   ├── main_window.py      # Main application window
│   │   ├── video_card.py       # Video item widget
│   │   ├── settings_dialog.py  # Settings configuration (with tooltips)
│   │   ├── queue_panel.py      # Processing queue
│   │   ├── first_run.py        # First-run LLM selection dialog
│   │   └── styles.py           # Theme styles (dark/light)
│   └── utils/
│       ├── __init__.py
│       ├── clipboard.py        # Clipboard operations
│       ├── url_parser.py       # Multi-site URL validation (RENAMED)
│       └── notifications.py    # System notifications
├── data/
│   ├── database.db             # SQLite database
│   └── media/                  # Per-media folders (RENAMED from videos/)
│       └── {media_id}/
│           ├── transcript.json # Raw transcript with timestamps
│           ├── transcript.txt  # Clean text transcript
│           ├── summary.md      # Generated summary
│           ├── thumbnail.jpg   # Video/podcast thumbnail
│           ├── screenshots/    # Key moment screenshots (video only)
│           │   ├── 02_15.jpg
│           │   └── 05_42.jpg
│           └── metadata.json   # Media metadata
├── docs/
│   └── PLAN.md                 # This file (copy for reference)
├── requirements.txt
├── setup.bat                   # Windows setup script
└── run.bat                     # Windows run script
```

---

## Implementation Phases

### Phase 1: Core Foundation (MVP) - COMPLETE
**Goal**: Basic working application with single video processing

| Step | Task | Files | Status |
|------|------|-------|--------|
| 1.1 | Project structure & dependencies | `requirements.txt`, `setup.bat`, `run.bat` | Done |
| 1.2 | Data models | `src/core/models.py` | Done |
| 1.3 | Transcript extraction | `src/core/transcript.py` | Done |
| 1.4 | LLM abstraction + Ollama client | `src/llm/base.py`, `src/llm/ollama_client.py` | Done |
| 1.5 | Basic GUI with paste button | `src/gui/main_window.py`, `src/main.py` | Done |
| 1.6 | First-run LLM selection | `src/gui/first_run.py` | Done |

### Phase 2: Screenshots & Vision - COMPLETE
**Goal**: Visual content with context-aware descriptions

| Step | Task | Files | Status |
|------|------|-------|--------|
| 2.1 | Screenshot extraction (FFmpeg + yt-dlp) | `src/core/screenshot.py` | Done |
| 2.2 | Context-aware vision analysis | `src/core/vision.py` | Done |
| 2.3 | Video card widget with key moments | `src/gui/video_card.py` | Done |
| 2.4 | Video list with persistence (SQLite) | `src/core/models.py` (expand) | Partial (metadata JSON) |
| 2.5 | AnythingLLM client | `src/llm/anythingllm_client.py` | Done |

### Phase 3: Queue & Batch Processing - COMPLETE
**Goal**: Handle multiple videos and playlists

| Step | Task | Files | Status |
|------|------|-------|--------|
| 3.1 | URL validation & playlist extraction | `src/utils/youtube.py` | Done |
| 3.2 | Processing queue with progress | `src/gui/queue_panel.py` | Done |
| 3.3 | Background processing (QThread) | `src/core/processor.py` | Done |
| 3.4 | Retry mechanism | `src/core/processor.py` | Done |
| 3.5 | System notifications | `src/utils/notifications.py` | Pending |

### Phase 4: Search & Export - COMPLETE
**Goal**: Find past summaries and export content

| Step | Task | Files | Status |
|------|------|-------|--------|
| 4.1 | Full-text search (SQLite FTS5) | `src/core/search.py` | Done |
| 4.2 | Filters (date, channel, duration, tags) | `src/gui/main_window.py` | Done (channel filter) |
| 4.3 | Markdown export | `src/core/export.py` | Done |
| 4.4 | PDF export | `src/core/export.py` | Done |
| 4.5 | Clipboard copy (formatted text + images) | `src/utils/clipboard.py` | Done |

### Phase 5: Integration & Customization - IN PROGRESS
**Goal**: Note app integration and user preferences

| Step | Task | Files | Status |
|------|------|-------|--------|
| 5.1 | Obsidian export (direct to vault) | `src/core/export.py` | Done |
| 5.2 | OneNote integration | `src/core/export.py` | Pending |
| 5.3 | Dark/light theme toggle | `src/gui/styles.py` | Done (in settings) |
| 5.4 | Custom prompts editor | `config/prompts.json`, `src/gui/settings_dialog.py` | Pending |
| 5.5 | Settings dialog (complete with tooltips) | `src/gui/settings_dialog.py` | **In Progress** |

### Phase 6: Extended Media Support - PLANNED
**Goal**: Support beyond YouTube - podcasts, other platforms, audio-only

| Step | Task | Files | Status |
|------|------|-------|--------|
| 6.1 | Auto-chapters detection | `src/core/chapters.py` | Pending |
| 6.2 | Audio-only mode (podcasts) | `src/core/audio.py`, `src/core/processor.py` | Pending |
| 6.3 | Multi-site URL support | `src/utils/url_parser.py` | Pending |
| 6.4 | Podcast RSS feed support | `src/utils/url_parser.py` | Pending |
| 6.5 | Local file support (mp3, mp4, wav) | `src/core/processor.py` | Pending |

---

## Phase 6 Details: Extended Media Support

### 6.1 Auto-Chapters Detection

**Goal**: Use YouTube's chapter markers (or other platform's chapters) as key moments instead of LLM detection.

**Implementation**:
```python
def get_chapters(video_id: str) -> list[dict]:
    """Extract chapters from video metadata using yt-dlp."""
    cmd = ['yt-dlp', '--dump-json', '--skip-download', url]
    result = subprocess.run(cmd, capture_output=True, text=True)
    data = json.loads(result.stdout)

    chapters = data.get('chapters', [])
    # Returns: [{'start_time': 0, 'end_time': 120, 'title': 'Introduction'}, ...]
    return chapters
```

**UI Changes**:
- Add toggle in settings: "Use auto-chapters when available"
- Show chapter source indicator (Auto vs AI-generated)
- Fall back to LLM key moments if no chapters exist

### 6.2 Audio-Only Mode

**Goal**: Process podcasts and audio content without screenshot extraction.

**Supported Sources**:
- YouTube audio-only (music, podcasts)
- Podcast RSS feeds (Spotify, Apple Podcasts links)
- Direct MP3/WAV/M4A URLs
- Local audio files

**Implementation**:
```python
def is_audio_only(url: str, metadata: dict) -> bool:
    """Detect if content is audio-only."""
    # Check if it's a known podcast platform
    audio_domains = ['podcasts.apple.com', 'open.spotify.com', 'soundcloud.com']
    if any(domain in url for domain in audio_domains):
        return True

    # Check metadata for audio-only indicators
    if metadata.get('categories', []) == ['Music'] or 'podcast' in metadata.get('tags', []):
        return True

    return False
```

**Processing Changes**:
- Skip screenshot extraction for audio-only
- Use Whisper for transcription if no captions available (future)
- Generate waveform visualization instead of screenshots (optional)

### 6.3 Multi-Site URL Support

**Goal**: Support URLs from platforms other than YouTube.

**Supported Platforms** (via yt-dlp):
| Platform | URL Pattern | Notes |
|----------|-------------|-------|
| YouTube | youtube.com, youtu.be | Full support |
| Vimeo | vimeo.com | Video + transcripts |
| Twitch | twitch.tv | VODs, clips |
| Dailymotion | dailymotion.com | Video |
| SoundCloud | soundcloud.com | Audio-only |
| Spotify | open.spotify.com | Podcast episodes only |
| Apple Podcasts | podcasts.apple.com | Via RSS feed |
| Twitter/X | twitter.com, x.com | Video tweets |
| TikTok | tiktok.com | Short videos |
| Local files | file:// or drag-drop | MP4, MP3, WAV |

**Implementation**:
```python
def parse_url(url: str) -> dict:
    """Parse URL and detect platform type."""
    # Use yt-dlp to extract info
    cmd = ['yt-dlp', '--dump-json', '--skip-download', url]
    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode != 0:
        raise ValueError(f"Unsupported URL: {url}")

    data = json.loads(result.stdout)
    return {
        'platform': data.get('extractor', 'unknown'),
        'id': data.get('id'),
        'title': data.get('title'),
        'is_audio': is_audio_only(url, data),
        'has_chapters': bool(data.get('chapters')),
        'has_subtitles': bool(data.get('subtitles') or data.get('automatic_captions')),
    }
```

---

## Settings Dialog Enhancements

### Current Settings (to complete)

| Section | Setting | Tooltip |
|---------|---------|---------|
| **LLM** | Provider | "Choose between Ollama (local) or AnythingLLM" |
| **LLM** | Text Model | "Model used for summarization (e.g., llama3.1:8b)" |
| **LLM** | Vision Model | "Model used for screenshot analysis (e.g., minicpm-v)" |
| **Processing** | Max Key Moments | "Maximum screenshots to capture per video (1-50)" |
| **Processing** | Screenshot Quality | "JPEG quality: 1=best, 31=smallest file size" |
| **Processing** | Use Auto-Chapters | "Prefer video chapters over AI-detected key moments" |
| **Processing** | Enable Screenshots | "Capture screenshots at key moments (disable for audio)" |
| **Processing** | Enable Vision Analysis | "Analyze screenshots with AI vision model" |
| **Export** | Default Format | "Default export format (Markdown, PDF, Obsidian)" |
| **Export** | Obsidian Vault Path | "Path to your Obsidian vault folder" |
| **Export** | Include Transcript | "Include full transcript in exports" |
| **UI** | Theme | "Light or Dark theme" |
| **UI** | Window Size | "Default window dimensions" |
| **Advanced** | Data Directory | "Where to store processed media files" |
| **Advanced** | Context Window | "Seconds of transcript context for vision analysis (10-60)" |

---

## Key Technical Decisions

### Transcript Extraction
```python
# Using youtube-transcript-api for simplicity
from youtube_transcript_api import YouTubeTranscriptApi

def get_transcript(video_id: str) -> list[dict]:
    """Returns list of {'text': str, 'start': float, 'duration': float}"""
    return YouTubeTranscriptApi.get_transcript(video_id)

def get_transcript_context(transcript: list, timestamp: float, window: int = 30) -> str:
    """Get transcript text within ±window seconds of timestamp"""
    context_parts = []
    for segment in transcript:
        seg_start = segment['start']
        seg_end = seg_start + segment['duration']
        if (seg_start >= timestamp - window) and (seg_end <= timestamp + window):
            context_parts.append(segment['text'])
    return ' '.join(context_parts)
```

### LLM Integration (Ollama)
```python
import ollama

# Text summarization
def summarize_transcript(transcript_text: str, detail_level: str = "standard") -> dict:
    response = ollama.chat(
        model='llama3.1:8b',
        messages=[
            {'role': 'system', 'content': PROMPTS[detail_level]},
            {'role': 'user', 'content': transcript_text}
        ],
        format='json'  # Request structured output
    )
    return json.loads(response['message']['content'])

# Vision analysis with context
def analyze_screenshot(image_path: str, transcript_context: str) -> str:
    response = ollama.chat(
        model='minicpm-v',
        messages=[{
            'role': 'user',
            'content': VISION_PROMPT.format(context=transcript_context),
            'images': [image_path]
        }]
    )
    return response['message']['content']
```

### Screenshot Extraction
```python
import subprocess

def download_segment(url: str, start: float, duration: float, output: str):
    """Download only the needed segment using yt-dlp"""
    start_str = f"{int(start//60)}:{int(start%60):02d}"
    end_time = start + duration
    end_str = f"{int(end_time//60)}:{int(end_time%60):02d}"

    subprocess.run([
        'yt-dlp',
        '--download-sections', f'*{start_str}-{end_str}',
        '-o', output,
        url
    ])

def extract_frame(video_path: str, timestamp: float, output_path: str):
    """Extract single frame at timestamp using FFmpeg"""
    subprocess.run([
        'ffmpeg', '-y',
        '-ss', str(timestamp),
        '-i', video_path,
        '-frames:v', '1',
        '-q:v', '2',
        output_path
    ])
```

---

## Dependencies (requirements.txt)

```
# GUI Framework
PySide6>=6.6.0

# YouTube/Video Processing
yt-dlp>=2024.1.0
youtube-transcript-api>=0.6.0

# LLM Integration
ollama>=0.3.0
requests>=2.31.0

# Image Processing
Pillow>=10.0.0

# Export
reportlab>=4.0.0
markdown>=3.5.0

# Utilities
python-dateutil>=2.8.0

# Windows notifications
win10toast-click>=0.1.2

# Audio processing (Phase 6)
# pydub>=0.25.0          # Audio file handling
# feedparser>=6.0.0      # Podcast RSS parsing
```

**System Requirements**:
- Python 3.11+
- FFmpeg (for screenshots)
- Ollama running locally OR AnythingLLM
- NVIDIA GPU with 8GB+ VRAM recommended (works on CPU, slower)

---

## Default Prompts (config/prompts.json)

```json
{
  "summary": {
    "brief": "Summarize this video transcript in 2-3 sentences. Focus on the main topic and key takeaway.",
    "standard": "Analyze this video transcript and provide:\n1. A brief summary (2-3 sentences)\n2. Key points (bullet list)\n3. Main topics covered\n4. Important timestamps with descriptions (format: MM:SS - description)\n\nReturn as JSON with keys: summary, key_points, topics, timestamps",
    "detailed": "Provide a comprehensive analysis of this video transcript including:\n1. Executive summary\n2. Detailed key points with explanations\n3. Topics and subtopics covered\n4. Important timestamps with detailed descriptions\n5. Notable quotes or statements\n6. Actionable takeaways\n\nReturn as JSON."
  },
  "key_moments": "Analyze this transcript and identify the 5-25 most important moments. For each moment provide:\n- timestamp (in seconds)\n- title (short description)\n- importance (why this moment matters)\n\nReturn as JSON array.",
  "vision": "You are analyzing a screenshot from a YouTube video.\n\nVIDEO CONTEXT (transcript from around this moment):\n{context}\n\nBased on both what you SEE in the image and the CONTEXT from the transcript, describe what is being shown or demonstrated. Focus on:\n- What concepts/information is being presented\n- Any text, code, diagrams, or visuals on screen\n- How this relates to the speaker's discussion\n\nProvide a detailed, informative description."
}
```

---

## UI Mockup

```
┌─────────────────────────────────────────────────────────────────┐
│ MediaMind                                           [─] [□] [×] │
├─────────────────────────────────────────────────────────────────┤
│ [📋 Paste Link]  [⚙ Settings]              🔍 [Search...]      │
├─────────────────────────────────────────────────────────────────┤
│ ┌─────────────────────────────────────────────────────────────┐ │
│ │ 📹 Processing: "Python List Comprehensions Tutorial"       │ │
│ │ [████████████░░░░░░░░] 60%                                  │ │
│ │ Stage: Analyzing screenshots with vision AI...              │ │
│ └─────────────────────────────────────────────────────────────┘ │
├─────────────────────────────────────────────────────────────────┤
│ Recent Media                               [Filter ▼] [Sort ▼]  │
├─────────────────────────────────────────────────────────────────┤
│ ┌─────────────────────────────────────────────────────────────┐ │
│ │ [Thumbnail]  Video Title Here                   Jan 6 2026  │ │
│ │              Channel Name • 15:32              📹 YouTube   │ │
│ │                                                             │ │
│ │ Summary: This video explains Python list comprehensions,    │ │
│ │ demonstrating how to create lists efficiently...            │ │
│ │                                                             │ │
│ │ ▼ Key Moments (5)  [Auto-chapters ✓]                        │ │
│ │ ┌─────────────────────────────────────────────────────────┐ │ │
│ │ │ [🖼 img] 2:15 - Introduction                            │ │ │
│ │ │ "The presenter introduces the concept of list           │ │ │
│ │ │ comprehensions, showing a comparison with traditional   │ │ │
│ │ │ for loops on the VS Code editor..."                     │ │ │
│ │ │                                    [📋 Copy] [▶ Play]   │ │ │
│ │ └─────────────────────────────────────────────────────────┘ │ │
│ │                                                             │ │
│ │ [📄 Export PDF] [📝 Copy Markdown] [🔗 Obsidian] [📋 Copy] │ │
│ └─────────────────────────────────────────────────────────────┘ │
│ ┌─────────────────────────────────────────────────────────────┐ │
│ │ [🎧 icon]  Podcast Episode Title                Jan 5 2026  │ │
│ │            Podcast Name • 1:23:45              🎙 Podcast   │ │
│ │                                                             │ │
│ │ Summary: In this episode, the hosts discuss the future of   │ │
│ │ AI development and its implications for software...         │ │
│ └─────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

---

## Processing Pipeline

```
User pastes URL (YouTube, Podcast, etc.)
        │
        ▼
┌───────────────────┐
│ 1. Parse URL      │ ─→ Detect platform, extract ID
│    (Multi-site)   │    Determine: video/audio-only
└───────────────────┘
        │
        ▼
┌───────────────────┐
│ 2. Fetch Metadata │ ─→ Title, channel, duration, thumbnail
│    + Chapters     │    Extract auto-chapters if available
└───────────────────┘
        │
        ▼
┌───────────────────┐
│ 3. Get Transcript │ ─→ youtube-transcript-api / yt-dlp subtitles
│                   │    (Future: Whisper for audio-only)
└───────────────────┘
        │
        ▼
┌───────────────────┐
│ 4. LLM Summary    │ ─→ Ollama/AnythingLLM (text model)
│    + Key Moments  │    Use chapters OR AI-detected moments
└───────────────────┘
        │
        ▼ (Video only, skip for audio)
┌───────────────────┐
│ 5. For each key   │
│    moment:        │
│    ├─ Download    │ ─→ yt-dlp --download-sections
│    │  segment     │
│    ├─ Extract     │ ─→ FFmpeg frame extraction
│    │  screenshot  │
│    └─ Vision      │ ─→ Ollama vision model + transcript context
│       analysis    │
└───────────────────┘
        │
        ▼
┌───────────────────┐
│ 6. Save to DB &   │ ─→ SQLite + file storage
│    Display in UI  │
└───────────────────┘
```

---

## Research Notes

### Why Not Fabric?
- Fabric CAN run on Windows natively (binary or Go install)
- However, has quirks: path issues (~), config problems, some commands fail
- Using Ollama Python API directly gives us:
  - More control over prompts
  - Better error handling
  - No extra dependencies
  - Same quality results with custom prompts

### Vision Model Performance (RTX 4070 Ti)
- **MiniCPM-V**: Best choice - GPT-4V level quality, only ~4GB VRAM (int4)
- Can run text model (llama3.1:8b ~8GB) + vision model simultaneously
- Total VRAM usage: ~10-12GB when both active

### AnythingLLM Integration
- Already installed at `c:\ai\AnythingLLM\`
- Provides REST API at `http://localhost:3001/api`
- Can use same Ollama models through AnythingLLM
- Adds RAG capabilities if needed later

### yt-dlp Multi-Site Support
- yt-dlp supports 1000+ sites out of the box
- Most sites work for video download and metadata extraction
- Subtitle/transcript availability varies by platform
- Some sites require authentication (cookies)

---

## Open Questions / Future Enhancements

1. ~~**Auto-chapters**: Use YouTube's chapter markers if available~~ → Phase 6.1
2. **Speaker diarization**: Identify different speakers in podcasts/interviews (skipped - complex)
3. **Translation**: Summarize non-English videos
4. ~~**Audio-only**: Handle podcasts and audio content~~ → Phase 6.2
5. **Live streams**: Handle ongoing/recent live streams
6. **Batch import**: Import from YouTube history or subscriptions
7. **Whisper integration**: Local speech-to-text for content without captions
8. **Mobile companion**: View summaries on phone

---

## References

- [It's FOSS - YouTube Summarizer with Ollama](https://itsfoss.community/t/summarize-youtube-videos-with-ollama-and-fabric/13653)
- [Ollama Vision Models](https://ollama.com/blog/vision-models)
- [MiniCPM-V GitHub](https://github.com/OpenBMB/MiniCPM-V)
- [yt-dlp Documentation](https://github.com/yt-dlp/yt-dlp)
- [yt-dlp Supported Sites](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md)
- [youtube-transcript-api](https://pypi.org/project/youtube-transcript-api/)
- [AnythingLLM API Docs](https://docs.useanything.com/features/api)
