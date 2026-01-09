# Podcast Support Plan - Executive Summary

## Overview

Media-Flayer can be extended to support podcast analysis with minimal additional complexity. The plan integrates best-in-class open-source tools for transcription and speaker identification.

---

## Key Finding: Technology Validation ✅

### Best-of-Breed Tools (Confirmed via Research, Jan 2026)

#### 1. Whisper for Transcription ✅ BEST CHOICE
- **Status**: Latest release June 2025 (v20250625)
- **Performance**: <5% word error rate, 99 languages
- **Model**: turbo (809MB) - 8x faster than large with minimal accuracy loss
- **Why Winner**: 93k GitHub stars, industry standard, actively maintained, offline processing
- **Alternatives Researched**: Google Cloud Speech, Azure, AssemblyAI, DeepSpeech - all inferior or cloud-dependent

#### 2. pyannote.audio for Speaker Diarization ✅ BEST CHOICE
- **Status**: Latest version 4.0.3 (Dec 2025)
- **Performance**: ~8.5% DER (community-1), ~7.4% DER (precision-2)
- **Models**: Free community + premium options with free credits
- **Why Winner**: State-of-the-art performance, 8.9k stars, flexible deployment (local + cloud)
- **Alternatives**: No viable competitors for open-source speaker ID

#### 3. Existing LLM Backend for Summarization ✅ REUSE
- Use existing Ollama/AnythingLLM integration
- No new tools needed for content generation
- Same prompts/logic as YouTube videos

### Verdict
**YES - Whisper remains the best solution** (no better open-source alternative exists as of Jan 2026)

---

## What Gets Added

### Input Processing
```
Podcast Feed/URL
    ↓ Download & cache audio
    ↓ Convert to standard format (16kHz mono)
    ↓ Extract episode metadata
```

### Analysis Pipeline
```
1. Transcription (Whisper turbo)
   → Full transcript + word-level timestamps
   
2. Speaker Diarization (pyannote.audio)
   → Who is speaking at each time
   
3. Speaker Identification (NLP)
   → Extract names from description + transcript
   → Match speaker_0, speaker_1 to actual names
   
4. Content Generation (Existing LLM)
   → Summaries, key points, article (same as YouTube)
```

### Output Formats
```
Same as existing exports:
  ✓ Markdown
  ✓ PDF
  ✓ Obsidian
  ✓ OneNote
  
Plus podcast-specific:
  ✓ Transcript with speaker labels and timestamps
  ✓ Speaker directory
  ✓ Timeline of topics
```

---

## Architecture

```
New Modules (6 files):
├─ podcast_ingestion.py      (RSS + episode fetching)
├─ podcast_audio.py          (Download + format conversion)
├─ podcast_transcription.py  (Whisper integration)
├─ podcast_speakers.py       (pyannote integration)
├─ podcast_speaker_names.py  (Speaker name extraction)
├─ podcast_analysis.py       (Combine all stages)
└─ podcast_export.py         (Export in all formats)

Extended Modules (3 files):
├─ settings_dialog.py        (Add podcast settings tab)
├─ main_window.py            (Add podcast processing)
└─ Database               (Add podcast tables)

UI Integration:
└─ podcast_widget.py         (New tab/panel for podcasts)
```

---

## Performance & Resources

### Processing Time (1-hour podcast)
```
With GPU (NVIDIA):
├─ Download:          2-5 min
├─ Transcribe:        7-10 min
├─ Diarize:           5-8 min
├─ ID speakers:       1-2 min
├─ Summarize:         3-5 min
└─ TOTAL:             18-31 minutes

CPU-only:
├─ Download:          2-5 min
├─ Transcribe:        20-30 min
├─ Diarize:           15-25 min
├─ ID speakers:       1-2 min
├─ Summarize:         3-5 min
└─ TOTAL:             60+ minutes

With optimization: 12-20 min (GPU) / 45-60 min (CPU)
```

### Storage & Memory
```
Model Cache:         ~1GB (downloaded once)
Per Episode:         ~500MB (audio + analysis)
Memory Usage:        4-8GB (CPU), 6-12GB (GPU)
```

### Hardware Requirements
```
Minimum:             CPU with 8GB RAM
Recommended:         GPU (NVIDIA, 8GB+ VRAM)
Optional:            SSD for caching
```

---

## Comparison: YouTube vs Podcasts

| Aspect | YouTube | Podcast |
|--------|---------|---------|
| **Audio Source** | Extract from video | Direct audio/RSS |
| **Primary Content** | Text + visuals | Full audio transcript |
| **Speakers** | Usually 1 (presenter) | 2-N (hosts, guests) |
| **Duration** | 10-60 min | 30 min - 3 hrs |
| **Speaker ID** | From title/description | Must detect + extract |
| **Complexity** | Low | Medium |
| **Processing Time** | 5-20 min | 15-30 min |
| **Content Type** | Video-centric | Audio-centric |

---

## Implementation Roadmap

### Phase 1: MVP (2-3 months)
```
✓ RSS feed parsing
✓ Audio download + caching
✓ Whisper transcription
✓ pyannote speaker identification
✓ Speaker name extraction
✓ Basic UI
✓ Database storage
```

### Phase 2: Content (1-2 months)
```
✓ Summarization (use existing LLM)
✓ Key points extraction
✓ Article generation
✓ Quote extraction with attribution
```

### Phase 3: Export (1 month)
```
✓ Markdown export
✓ PDF export
✓ Obsidian export
✓ OneNote export
✓ Performance optimization
✓ Error handling
```

### Phase 4: Advanced (Future)
```
○ Search across episodes
○ Episode comparison
○ Topic tracking
○ Automatic scheduling
○ Transcript editing UI
```

---

## New Dependencies (10 packages)

### Core Functionality
```
feedparser>=6.0           # RSS feed parsing
requests>=2.28            # HTTP downloads
yt-dlp>=2025.1           # Robust audio extraction
pydub>=0.25              # Audio processing
openai-whisper>=1.0      # Speech transcription
pyannote.audio>=4.0.3    # Speaker diarization
torch>=2.0               # Deep learning
```

### Optional Performance
```
accelerate>=0.27         # Faster inference
torchaudio>=2.0          # Audio processing
```

**Total Impact**: +7-10 new packages (relatively lightweight)

---

## Key Design Decisions

### 1. Whisper Model Size
✅ **Decision**: Use "turbo" model
- Reasoning: 8x faster than large, <5% WER, good balance for podcasts
- Alternative: "medium" for higher accuracy at cost of speed
- Configurable in settings

### 2. Speaker Diarization Backend
✅ **Decision**: Start with community-1 (free), offer precision-2 (premium)
- Reasoning: Free option available, premium option for better accuracy
- HuggingFace token required (free to create)
- Optional pyannoteAI token for premium

### 3. Speaker Name Extraction
✅ **Decision**: Multi-strategy approach
- Extract from podcast description (title pattern matching)
- Extract from transcript (first mentions)
- Allow manual override in UI
- Confidence scoring for each approach

### 4. Storage Location
✅ **Decision**: `~/.config/media-flayer/podcasts/`
- Consistent with existing config management
- Platform-aware (Windows/Mac/Linux)
- User-writable location
- Separate from application code

### 5. LLM Integration
✅ **Decision**: Reuse existing Ollama/AnythingLLM
- No new LLM needed
- Same summarization logic as YouTube
- Inherit all existing settings

---

## Risk Assessment & Mitigation

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|-----------|
| Large model downloads (2GB+) | High | Medium | Lazy loading, multiple sizes, aggressive caching |
| Slow processing on CPU | High | Low | Show progress, allow background processing |
| Speaker ID errors | Medium | Low | Confidence scoring, manual correction UI |
| Storage bloat | Medium | Low | Configurable retention, automatic cleanup |
| Memory issues on weak systems | Medium | Medium | CPU-only mode, segment processing |
| API rate limiting | Low | Low | RSS caching, respect feed intervals |

---

## Success Metrics

```
Functional Requirements:
✓ Transcribe 1-hour podcast in <60 min (GPU) / <120 min (CPU)
✓ Speaker identification >85% accurate
✓ Export to all 4 formats (MD, PDF, Obsidian, OneNote)
✓ Handle 50+ episode feeds
✓ Reasonable disk usage (<500MB per 1-hour episode)
✓ Cross-platform (Windows, macOS, Linux)

Non-Functional:
✓ <10% code duplication with YouTube analysis
✓ Clear error messages for failures
✓ Graceful degradation on low-resource systems
✓ Comprehensive logging for debugging
✓ Documented architecture and APIs
```

---

## Recommendation

### ✅ PROCEED WITH PODCAST SUPPORT

**Rationale**:
1. ✅ Technology validated (Whisper + pyannote are definitive choices)
2. ✅ Architecture designed and sound
3. ✅ Integration with existing codebase is straightforward
4. ✅ Effort is well-scoped (3-4 month MVP)
5. ✅ Dependencies are production-ready
6. ✅ Resource requirements are reasonable
7. ✅ Risk profile is low-medium (manageable)
8. ✅ Feature adds significant value (YouTube + Podcasts = comprehensive media analysis)

### Suggested Timeline

```
Current:  Finish YouTube/OneNote/GUI cleanup (Jan 2026)
Month 2:  Podcast MVP (Phase 1) - March 2026
Month 3:  Content generation (Phase 2) - April 2026  
Month 4:  Export & Polish (Phase 3) - May 2026
Final:    Release with full podcast support - Summer 2026
```

### Next Steps

1. ✅ Create podcast_ingestion.py (RSS parser)
2. ✅ Create podcast_audio.py (downloader)
3. ✅ Create podcast_transcription.py (Whisper wrapper)
4. ✅ Create podcast_speakers.py (pyannote wrapper)
5. ✅ Integrate with existing database and LLM
6. ✅ Build UI components
7. ✅ Test end-to-end on sample podcasts

---

## Questions Answered

### "Is Whisper the best?"
✅ **YES** - Research confirms. Latest (June 2025), best accuracy, actively maintained, no competitor comes close.

### "What about speaker ID?"
✅ **pyannote.audio is definitive choice** - State-of-the-art with flexible deployment.

### "How much complexity?"
✅ **Manageable** - 6-7 new modules, reuse existing LLM/export infrastructure.

### "What about performance?"
✅ **Acceptable** - 18-31 min with GPU (reasonable for background processing), ~60-90 min CPU.

### "Will it work on all platforms?"
✅ **YES** - Both Whisper and pyannote are cross-platform, no platform-specific code needed.

### "What about privacy?"
✅ **Better than YouTube** - All processing local, no cloud APIs (unless premium speaker ID chosen).

---

## Conclusion

Media-Flayer is well-positioned to become a comprehensive media analysis platform supporting both:
- YouTube Videos (existing)
- Podcasts (proposed)

The podcast support implementation is **technically sound, feasible, and recommended**.
