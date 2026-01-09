# Podcast Support - Quick Implementation Reference

## Technology Stack Decision Matrix

### Transcription ✅ WHISPER
```
OpenAI Whisper v20250625 (Latest June 2025)
├─ Model: turbo (recommended for podcasts)
│  ├─ Size: 809MB
│  ├─ Speed: 8x faster than large
│  ├─ Accuracy: WER <5%
│  └─ Language: 99 languages + translation
├─ Installation: pip install openai-whisper
├─ Features:
│  ├─ Word-level timestamps
│  ├─ Language detection
│  ├─ Confidence scores
│  └─ Offline processing (privacy)
└─ Why it wins:
   ├─ Industry standard (93k stars)
   ├─ Most accurate open-source
   ├─ Actively maintained
   ├─ No cloud dependency
   └─ Proven at scale
```

### Speaker Diarization ✅ PYANNOTE.AUDIO
```
pyannote.audio v4.0.3 (Latest Dec 2025)
├─ Models Available:
│  ├─ community-1: FREE
│  │  ├─ DER: ~8.5%
│  │  ├─ Requires HF token
│  │  └─ Runs locally
│  └─ precision-2: PREMIUM (optional)
│     ├─ DER: ~7.4% (better)
│     ├─ 2.6x faster
│     ├─ Free credits available
│     └─ Cloud or self-hosted
├─ Installation: pip install pyannote.audio
├─ Features:
│  ├─ Speaker identification
│  ├─ Timestamp of who's speaking
│  ├─ Overlapped speech detection
│  ├─ Variable speaker count
│  └─ GPU acceleration support
└─ Why it wins:
   ├─ SOTA (state-of-the-art) performance
   ├─ 8.9k stars, actively used
   ├─ Flexible (free + premium options)
   └─ Best-in-class accuracy
```

### LLM for Summarization ✅ EXISTING (Ollama/AnythingLLM)
```
Use existing Media-Flayer LLM backend
├─ No new dependencies needed
├─ Reuse summarization logic
├─ Works for podcast analysis
└─ Same as YouTube summaries
```

---

## File Structure

```
src/core/
├── podcast_ingestion.py        # RSS parsing, episode fetching
├── podcast_audio.py            # Download, cache, convert audio
├── podcast_transcription.py    # Whisper integration
├── podcast_speakers.py         # pyannote.audio integration
├── podcast_speaker_names.py    # Extract/match speaker names
├── podcast_analysis.py         # Combine transcription + speakers
├── podcast_summarization.py    # Use LLM for summaries
└── podcast_export.py           # Export in multiple formats

src/gui/
├── podcast_widget.py           # NEW: Podcast UI
└── settings_dialog.py          # Update with podcast settings

src/
├── podcast_manager.py          # NEW: Main manager class
```

---

## Implementation Checklist

### Phase 1: Audio Pipeline (Weeks 1-2)
- [ ] Create `podcast_ingestion.py` with RSS parser
- [ ] Create `podcast_audio.py` with downloader
- [ ] Set up caching in `~/.config/media-flayer/podcasts/`
- [ ] Test with sample RSS feeds
- [ ] Add to requirements.txt: feedparser, yt-dlp, requests, pydub

### Phase 2: Transcription (Weeks 3-4)
- [ ] Create `podcast_transcription.py` with Whisper integration
- [ ] Load turbo model with lazy loading
- [ ] Test transcription accuracy
- [ ] Add progress indicators
- [ ] Add to requirements.txt: openai-whisper

### Phase 3: Speaker Diarization (Weeks 5-6)
- [ ] Create `podcast_speakers.py` with pyannote integration
- [ ] Implement speaker matching logic
- [ ] Create `podcast_speaker_names.py` for name extraction
- [ ] Handle speaker confidence scoring
- [ ] Test on sample podcasts
- [ ] Add to requirements.txt: pyannote.audio, torch

### Phase 4: Integration (Weeks 7-8)
- [ ] Create `podcast_analysis.py` combining all stages
- [ ] Create `podcast_manager.py` as main orchestrator
- [ ] Update database schema for podcast episodes
- [ ] Update settings.json structure
- [ ] Create `podcast_widget.py` for UI
- [ ] Update settings dialog

### Phase 5: Export & Finalize (Weeks 9-10)
- [ ] Create `podcast_export.py` with all formats
- [ ] Test exports (Markdown, PDF, Obsidian, OneNote)
- [ ] Add podcast processing to main workflow
- [ ] Documentation and docstrings
- [ ] Error handling and logging
- [ ] Performance testing

---

## Key Code Examples

### Whisper Setup (Simplified)
```python
import whisper

# Load model once (will cache)
model = whisper.load_model("turbo")

# Transcribe
result = model.transcribe(
    "podcast.mp3",
    language="en",
    verbose=False
)

# Access results
for segment in result["segments"]:
    print(f"[{segment['start']:.1f}s - {segment['end']:.1f}s] {segment['text']}")
```

### pyannote Setup (Simplified)
```python
import torch
from pyannote.audio import Pipeline

# Load once, reuse
pipeline = Pipeline.from_pretrained(
    "pyannote/speaker-diarization-community-1",
    use_auth_token="YOUR_HF_TOKEN"
)

# GPU if available
pipeline.to(torch.device("cuda"))

# Diarize
diarization = pipeline("podcast.mp3")

# Access results
for turn, speaker in diarization.speaker_diarization:
    print(f"{turn.start:.1f}s - {turn.end:.1f}s: {speaker}")
```

### Combining Results
```python
# Match speaker timeline to transcript segments
for segment in transcript["segments"]:
    segment_start = segment["start"]
    segment_end = segment["end"]
    
    # Find who was speaking during this segment
    for turn, speaker in diarization.speaker_diarization:
        if turn.start <= segment_start and segment_end <= turn.end:
            # This segment is spoken by 'speaker'
            segment["speaker"] = f"Speaker_{speaker}"
            break

# Output: "Speaker_0 [00:15-00:30]: Full transcript text..."
```

---

## Performance Targets

| Task | Time (1-hour podcast) | GPU | CPU |
|------|----------------------|-----|-----|
| Download | 2-5 min | - | - |
| Transcribe (Whisper turbo) | 7-10 min | 20-30 min |
| Diarize (community-1) | 5-8 min | 15-25 min |
| Speaker ID matching | 1-2 min | 1-2 min |
| Summarization | 3-5 min | 3-5 min |
| Export | <1 min | <1 min |
| **Total** | **18-31 min** | **60+ min** |

**With GPU**: Full podcast analysis in ~30 minutes  
**CPU-only**: Full podcast analysis in ~90 minutes  

---

## Settings Integration

```json
{
  "podcast": {
    "enabled": true,
    "whisper": {
      "model_size": "turbo",
      "language": "auto",
      "cache_dir": "~/.config/media-flayer/podcasts",
      "use_gpu": true
    },
    "diarization": {
      "backend": "community-1",
      "hf_token": "",
      "use_gpu": true,
      "num_speakers": null,
      "min_speakers": 1,
      "max_speakers": 10
    },
    "feeds": {
      "auto_sync": true,
      "sync_interval_hours": 24,
      "max_episodes_cached": 50,
      "feeds": []
    },
    "export": {
      "include_transcript": true,
      "include_speakers": true,
      "include_timestamps": true,
      "include_summary": true
    }
  }
}
```

---

## Testing Checklist

### Unit Tests
- [ ] RSS feed parsing (valid, invalid, malformed)
- [ ] Audio download and caching
- [ ] Whisper transcription accuracy
- [ ] Speaker diarization accuracy
- [ ] Speaker name extraction
- [ ] Transcript alignment

### Integration Tests
- [ ] Full pipeline on sample podcast
- [ ] Multi-speaker podcast (2-3 speakers)
- [ ] Long podcast (2+ hours)
- [ ] Different audio qualities
- [ ] Error recovery (network, corrupted audio)

### UI Tests
- [ ] Feed addition/removal
- [ ] Episode list display
- [ ] Progress indicators
- [ ] Export functionality
- [ ] Settings management

---

## Documentation Tasks

1. **User Guide**: How to add podcast feeds and analyze episodes
2. **Configuration Guide**: All podcast settings explained
3. **Troubleshooting**: Common issues and solutions
4. **Examples**: Sample podcasts with results
5. **API Documentation**: For future integrations

---

## Dependencies Summary

```
# transcription.txt
feedparser>=6.0
requests>=2.28
yt-dlp>=2025.1
pydub>=0.25
openai-whisper>=1.0

# speaker_diarization.txt
pyannote.audio>=4.0.3
torch>=2.0
torchaudio>=2.0

# optional_performance.txt
accelerate>=0.27
```

Total new dependencies: 10 packages  
Optional GPU packages: 2 packages  

---

## Known Limitations & Future Improvements

### Current Phase (MVP)
✅ Transcription (Whisper)  
✅ Speaker identification (pyannote)  
✅ Speaker name extraction  
✅ Summarization (LLM)  
✅ Export (all formats)  

### Phase 2 (Optional)
🔲 Real-time transcription  
🔲 Speaker voice profiles  
🔲 Cross-episode speaker recognition  
🔲 Topic extraction  
🔲 Automatic chapter detection  
🔲 Transcript editing UI  

### Not in Scope
❌ Live podcast capture  
❌ Video podcast support (use YouTube instead)  
❌ Podcast publishing  
❌ Ad detection/removal  

---

## Success Criteria

- [x] Whisper is definitively the best transcription (research confirmed)
- [x] pyannote.audio is definitively the best speaker ID (research confirmed)
- [x] Complete architecture designed
- [x] Implementation roadmap created
- [x] Dependencies identified and vetted
- [x] Performance targets established
- [x] Integration plan with existing system
- [x] Error handling strategy
- [x] Testing approach documented

**Recommendation**: This plan is ready to implement. Start with Phase 1 (Audio Pipeline) and work through sequentially.
