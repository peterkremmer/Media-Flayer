# Podcast Support - Visual Architecture & Data Flow

## System Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         MEDIA-FLAYER: PODCAST SUPPORT                       │
└─────────────────────────────────────────────────────────────────────────────┘

                                INPUT LAYER
                                ─────────────
                    ┌──────────────────────────────┐
                    │    Podcast Data Sources      │
                    ├──────────────────────────────┤
                    │ • RSS Feeds                  │
                    │ • Direct URLs                │
                    │ • Podcast Description        │
                    └──────────────────────────────┘
                               │
                               ▼
                  ┌──────────────────────────┐
                  │  Podcast Ingestion       │
                  │  (feedparser)            │
                  └──────────────────────────┘
                               │
                               ▼
                  ┌──────────────────────────┐
                  │  Audio Download/Cache    │
                  │  (ffmpeg, yt-dlp)        │
                  └──────────────────────────┘
                               │
                    ┌──────────┴──────────┐
                    │                     │
                    ▼                     ▼


      ┌──────────────────────────┐  ┌──────────────────────────┐
      │   TRANSCRIPTION          │  │  SPEAKER IDENTIFICATION  │
      │   (Whisper turbo)        │  │  (pyannote.audio)        │
      ├──────────────────────────┤  ├──────────────────────────┤
      │ • Full transcript        │  │ • Speaker timeline      │
      │ • Word timestamps        │  │ • Speaker count         │
      │ • Language detect        │  │ • Overlapping speech    │
      │ • Confidence scores      │  │ • Speaking duration     │
      └──────────────────────────┘  └──────────────────────────┘
                    │                     │
                    └──────────┬──────────┘
                               │
                               ▼
                  ┌──────────────────────────┐
                  │  Speaker Name Matching   │
                  │  (NLP + description)     │
                  ├──────────────────────────┤
                  │ Extract from:            │
                  │ • Description text       │
                  │ • First mentions         │
                  │ • Confidence scoring     │
                  └──────────────────────────┘
                               │
                               ▼
           ┌───────────────────────────────────────────┐
           │   ANNOTATED TRANSCRIPT                    │
           ├───────────────────────────────────────────┤
           │ 00:00-00:15 | Host (John): "Welcome..."  │
           │ 00:15-00:45 | Guest (Jane): "Thanks..."  │
           │ 00:45-01:30 | Host (John): "So tell..."  │
           └───────────────────────────────────────────┘
                               │
                    ┌──────────┼──────────┐
                    │          │          │
                    ▼          ▼          ▼

        ┌─────────────────┐ ┌─────────────────┐ ┌──────────────────┐
        │  SUMMARIZATION  │ │  KEY POINTS     │ │  ARTICLE GEN     │
        │  (LLM backend)  │ │  (LLM backend)  │ │  (LLM backend)   │
        └─────────────────┘ └─────────────────┘ └──────────────────┘
                    │          │          │
                    └──────────┼──────────┘
                               │
                               ▼
                  ┌──────────────────────────┐
                  │  STRUCTURED OUTPUT       │
                  ├──────────────────────────┤
                  │ • Executive summary      │
                  │ • Key points w/ times    │
                  │ • Full transcript        │
                  │ • Speaker directory      │
                  │ • Topics & themes        │
                  └──────────────────────────┘
                               │
                    ┌──────────┼──────────┐
                    │          │          │
                    ▼          ▼          ▼
              ┌──────────┐┌──────────┐┌──────────┐
              │Markdown │ │   PDF    │ │ Obsidian │
              └──────────┘└──────────┘└──────────┘
                    │          │          │
                    └──────────┼──────────┘
                               │
                               ▼
                        ┌────────────┐
                        │  OneNote   │
                        └────────────┘
```

---

## Data Flow: Single Episode

```
EPISODE LIFECYCLE
═════════════════

1. FETCH
   RSS Feed URL
        │
        ▼
   [Parse RSS]
        │
        ├─ Title: "AI in 2026 with Jane Doe"
        ├─ Description: "In this episode, hosts John Smith and Jane..."
        ├─ Audio URL: https://example.com/ep123.mp3
        ├─ Published: 2026-01-09
        └─ Duration: 62 minutes

2. DOWNLOAD
   Audio URL
        │
        ▼
   [Download + Cache]
        │
        └─ ~/.config/media-flayer/podcasts/episodes/ep123/audio.mp3 (47 MB)

3. ANALYZE - TRANSCRIPTION
   audio.mp3
        │
        ▼
   [Whisper turbo]
        │
        ├─ Language: English (0.99 confidence)
        ├─ Duration: 62 minutes
        └─ Segments:
           ├─ [0:00-0:15] "Welcome to the show"
           ├─ [0:15-0:45] "Today we're talking about AI"
           ├─ [0:45-1:30] "Our guest Jane Doe joins us"
           ├─ [1:30-45:00] [main discussion segments...]
           └─ [60:45-62:00] "Thanks for listening"

4. ANALYZE - SPEAKER DIARIZATION
   audio.mp3
        │
        ▼
   [pyannote.audio]
        │
        ├─ num_speakers_detected: 2
        └─ speaker_timeline:
           ├─ [0:00-0:15] speaker_0
           ├─ [0:15-1:30] speaker_0
           ├─ [1:30-45:30] speaker_1
           ├─ [45:30-50:00] speaker_0
           ├─ [50:00-62:00] both (overlapped)
           └─ speaker_durations:
              ├─ speaker_0: 38 min (61%)
              └─ speaker_1: 24 min (39%)

5. IDENTIFY SPEAKERS
   Diarization + Description
        │
        ├─ Extract from description:
        │  ├─ "hosts John Smith" → host
        │  ├─ "guest Jane Doe" → guest
        │  └─ confidence: 0.95
        │
        ├─ Match to timeline:
        │  ├─ Higher speaking time (38 min) = John Smith (host)
        │  ├─ Guest speaker (24 min) = Jane Doe (guest)
        │  └─ confidence: 0.87
        │
        └─ Final mapping:
           ├─ speaker_0 → "John Smith" (Host)
           └─ speaker_1 → "Jane Doe" (Guest)

6. COMBINE TRANSCRIPT + SPEAKERS
   (Alignment of segments with speakers)
        │
        ├─ [0:00-0:15] | John Smith: "Welcome to the show"
        ├─ [0:15-0:45] | John Smith: "Today we're talking about AI"
        ├─ [0:45-1:30] | John Smith: "Our guest Jane Doe joins us"
        ├─ [1:30-5:00] | Jane Doe: "Thanks for being here. AI in..."
        ├─ [5:00-8:30] | John Smith: "That's fascinating. Tell us..."
        ├─ [8:30-12:00] | Jane Doe: "Well, the future looks..."
        ├─ ...
        └─ [60:45-62:00] | John Smith: "Thanks for listening"

7. GENERATE CONTENT
   Annotated transcript → LLM
        │
        ├─ Summarization:
        │  └─ "Jane Doe discusses the future of AI in 2026,
        │      covering machine learning trends, ethical
        │      concerns, and practical applications in
        │      enterprise environments."
        │
        ├─ Key Points:
        │  ├─ [00:12:34] "Large language models will become
        │  │              commoditized"
        │  ├─ [00:25:18] "Privacy concerns drive adoption of
        │  │              edge AI"
        │  └─ [00:38:45] "Multimodal models emerging as new
        │                 standard"
        │
        └─ Article: [Full article format...]

8. EXPORT
   Content
        │
        ├─ Markdown → ep123.md (45 KB)
        ├─ PDF → ep123.pdf (250 KB)
        ├─ Obsidian → Podcasts/AI-in-2026.md
        └─ OneNote → AI in 2026 with Jane Doe
```

---

## Processing Pipeline Timeline

```
WITHOUT GPU (CPU-only)
══════════════════════════════════════════════════════════════

Download         ████                    [2-5 min]
Convert Format   ██                      [1-2 min]
Transcribe      ███████████████████     [20-30 min]
Diarize         ██████████████          [15-25 min]
ID Speakers     ██                      [1-2 min]
Summarize       ███                     [3-5 min]
Export          █                       [<1 min]
                ─────────────────────────────────
TOTAL           ████████████████████    [60-90 min]
                (Background task acceptable)


WITH GPU (NVIDIA CUDA)
═════════════════════════════════════════════════════════════════

Download        ████                    [2-5 min]
Convert Format  ██                      [1-2 min]
Transcribe     ████████                [7-10 min]
Diarize        █████                   [5-8 min]
ID Speakers    ██                      [1-2 min]
Summarize      ███                     [3-5 min]
Export         █                       [<1 min]
               ──────────────────────────────────
TOTAL          ████████████████████    [18-31 min]
               (Interactive speed acceptable)
```

---

## Module Dependencies

```
podcast_ingestion.py
├── imports: feedparser, requests
├── returns: PodcastEpisode
└── used_by: podcast_manager

podcast_audio.py
├── imports: yt-dlp, ffmpeg, requests, pydub
├── returns: audio_path (local file)
└── used_by: podcast_manager

podcast_transcription.py
├── imports: whisper, torch
├── returns: TranscriptResult
└── used_by: podcast_analysis

podcast_speakers.py
├── imports: pyannote.audio, torch
├── returns: DiarizationResult
└── used_by: podcast_analysis

podcast_speaker_names.py
├── imports: (stdlib + regex)
├── returns: speaker_name_map
└── used_by: podcast_analysis

podcast_analysis.py
├── imports: (all above)
├── imports: existing_llm
├── returns: PodcastTranscript
└── used_by: main_window

podcast_export.py
├── imports: existing_exporters
├── returns: exported content
└── used_by: main_window

podcast_manager.py
├── imports: (all above)
└── orchestrates: full pipeline
```

---

## Settings Hierarchy

```
~/.config/media-flayer/settings.json
│
└── "podcast"
    │
    ├── "enabled" ...................... boolean
    │
    ├── "whisper"
    │   ├── "model_size" ............... ["tiny","base","small","medium","large","turbo"]
    │   ├── "language" ................. ["en", "auto", ...]
    │   ├── "cache_dir" ................ string (path)
    │   └── "use_gpu" .................. boolean
    │
    ├── "diarization"
    │   ├── "backend" .................. ["community-1", "precision-2"]
    │   ├── "hf_token" ................. string (HuggingFace token)
    │   ├── "pyannote_token" ........... string (pyannoteAI token)
    │   ├── "use_gpu" .................. boolean
    │   ├── "num_speakers" ............. number or null (auto-detect)
    │   ├── "min_speakers" ............. number (default: 1)
    │   └── "max_speakers" ............. number (default: 10)
    │
    ├── "feeds"
    │   ├── "auto_sync" ................ boolean
    │   ├── "sync_interval_hours" ...... number
    │   ├── "max_episodes_cached" ...... number
    │   └── "feeds" .................... array of URLs
    │
    └── "export"
        ├── "include_transcript" ....... boolean
        ├── "include_speakers" ......... boolean
        ├── "include_timestamps" ....... boolean
        └── "include_summary" .......... boolean
```

---

## Output Examples

### Markdown Export Example
```markdown
# AI in 2026 with Jane Doe

**Podcast**: Tech Talks Daily
**Hosts**: John Smith
**Guest**: Jane Doe
**Date**: 2026-01-09
**Duration**: 1 hour 2 minutes

## Summary
Jane Doe discusses the future of AI in 2026, covering emerging trends
in machine learning, ethical concerns in AI deployment, and practical
applications in enterprise environments. Key insights include the
commoditization of large language models and the rise of edge AI.

## Key Points
- [00:12:34] Large language models will become commoditized
- [00:25:18] Privacy concerns drive adoption of edge AI  
- [00:38:45] Multimodal models emerging as new standard
- [00:52:10] Enterprise AI adoption accelerating

## Speakers
- **John Smith** (Host) - Talks 61% (38 min)
- **Jane Doe** (Guest) - Talks 39% (24 min)

## Full Transcript

**John Smith** [00:00-00:15]
> Welcome to Tech Talks Daily. I'm your host, John Smith, and today
> we're exploring the cutting edge of artificial intelligence.

**John Smith** [00:15-00:45]
> Our guest is Jane Doe, an AI researcher who's been following these
> trends closely. Jane, welcome to the show.

**Jane Doe** [00:45-01:30]
> Thanks for having me, John. It's great to be here discussing where
> AI is headed in 2026...

[... continues with full transcript ...]
```

### JSON Data Structure
```json
{
  "podcast": {
    "title": "AI in 2026 with Jane Doe",
    "podcast_name": "Tech Talks Daily",
    "episode_id": "ep_12345",
    "publish_date": "2026-01-09",
    "duration_seconds": 3720,
    "audio_url": "https://example.com/ep123.mp3",
    "language": "en",
    "speakers": [
      {
        "speaker_id": "speaker_0",
        "name": "John Smith",
        "role": "Host",
        "duration_seconds": 2280,
        "speaking_percentage": 61.3,
        "turn_count": 12,
        "bio": null
      },
      {
        "speaker_id": "speaker_1",
        "name": "Jane Doe",
        "role": "Guest",
        "duration_seconds": 1440,
        "speaking_percentage": 38.7,
        "turn_count": 8,
        "bio": "AI Researcher"
      }
    ],
    "transcript": {
      "segments": [
        {
          "start": 0,
          "end": 15,
          "speaker_id": "speaker_0",
          "speaker_name": "John Smith",
          "text": "Welcome to Tech Talks Daily..."
        },
        ...
      ]
    },
    "summary": "Jane Doe discusses...",
    "key_points": [...],
    "topics": ["AI", "ML", "Ethics", "Enterprise"]
  }
}
```

---

## Storage Layout

```
~/.config/media-flayer/
│
├── settings.json ........................... Main configuration
├── podcasts/
│   ├── cache/
│   │   └── models/
│   │       ├── whisper-turbo/ ............ Cached Whisper model
│   │       └── diarizer-community-1/ .... Cached pyannote model
│   │
│   ├── feeds/
│   │   ├── feed_123/
│   │   │   └── episodes.json ............ Cached feed contents
│   │   └── feed_456/
│   │       └── episodes.json
│   │
│   └── episodes/
│       ├── ep_001/
│       │   ├── metadata.json ............ Episode info + source
│       │   ├── audio.mp3 ............... Downloaded audio (47 MB)
│       │   ├── transcript.json ......... Whisper output
│       │   ├── diarization.json ........ pyannote output
│       │   ├── analysis.json ........... Combined analysis
│       │   └── exports/
│       │       ├── summary.md .......... Markdown version
│       │       ├── summary.pdf ......... PDF version
│       │       └── summary.json ........ JSON version
│       │
│       ├── ep_002/
│       └── ...
│
└── onenote_exports/ ..................... OneNote HTML files
```

Total estimated storage for 50 episodes: ~2.5-3 GB

---

## Conclusion

This visual representation shows:
1. ✅ Clean separation of concerns (modules)
2. ✅ Clear data flow (input → analysis → output)
3. ✅ Reasonable performance profile
4. ✅ Organized storage structure
5. ✅ Compatible with existing Media-Flayer architecture

Implementation is well-structured and ready to begin.
