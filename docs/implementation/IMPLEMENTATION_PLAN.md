# Media Flayer - Transcript Grouping Implementation Plan

## Status: IMPLEMENTED ✓ (Fixed 2026-01-07)

All phases have been implemented. The application now:
- Groups transcript into logical sections using AI
- Captures inline screenshots for each section
- Displays grouped content with inline images
- Exports to Markdown, PDF, and Obsidian with inline images

### Recent Fixes (2026-01-07)
- **Improved AI prompt** - More explicit instructions with examples for section count
- **Added fallback mechanism** - Automatically creates time-based sections if AI returns too few
- **Better JSON parsing** - Handles markdown code blocks and various response formats
- **Minimum section enforcement** - Based on video duration (3-20+ sections depending on length)

## Previous State
The application previously:
- Extracted raw transcript segments (individual phrases with timestamps)
- Identified "key moments" via AI for screenshot capture
- Displayed transcript as individual timestamped lines
- Screenshots were tied to key moments, not the transcript flow

## Goal
Transform the output to show:
1. Video metadata (title, channel, duration, link)
2. AI-generated summary of the entire video
3. **Grouped transcript paragraphs** - AI groups related transcript segments into logical paragraphs/sections based on grammar and ideas
4. **Inline screenshots** - Each paragraph section includes a relevant screenshot showing what's on screen during that content
5. Adaptive screenshot count based on video complexity and length

## Implementation Steps

### Phase 1: New Data Model for Grouped Transcript

**File: `src/core/models.py`**

Add new dataclass:
```python
@dataclass
class TranscriptSection:
    """A logical section/paragraph of the transcript with associated visual."""
    start_time: float          # Start timestamp in seconds
    end_time: float            # End timestamp in seconds
    title: str                 # Section title/topic (AI-generated)
    content: str               # The grouped transcript text (cleaned up)
    screenshot_path: Optional[str] = None
    screenshot_description: Optional[str] = None  # Vision AI description

    @property
    def timestamp_str(self) -> str:
        """Format as MM:SS - MM:SS range."""
        ...
```

Update `Summary` dataclass:
```python
@dataclass
class Summary:
    brief: str
    key_points: list[str]
    topics: list[str]
    key_moments: list[KeyMoment]  # Keep for backwards compatibility
    transcript_sections: list[TranscriptSection] = field(default_factory=list)  # NEW
```

### Phase 2: AI Prompt for Transcript Grouping

**File: `config/prompts.json`**

Add new prompt:
```json
{
  "transcript_grouping": "Analyze this video transcript and group it into logical sections/paragraphs.

Each section should:
- Cover a single topic, idea, or segment of discussion
- Be 30 seconds to 3 minutes of content typically
- Have clear boundaries where the speaker transitions topics
- Include a descriptive title summarizing that section

For a SHORT video (under 10 minutes) with static visuals:
- Create 2-5 sections
- Each section covers a major point

For a LONGER video (10-60 minutes):
- Create 8-20 sections
- Each section covers a distinct subtopic or segment

For COMPLEX videos (tutorials, presentations with many visuals):
- Create more sections (15-30)
- Break at visual transitions (new slides, demos, etc.)

Return a JSON array where each item has:
- start_time: timestamp in seconds where this section begins
- end_time: timestamp in seconds where this section ends
- title: descriptive title for this section (5-10 words)
- key_point: one sentence summarizing what's covered

The sections should cover the ENTIRE transcript with no gaps."
}
```

### Phase 3: Processing Pipeline Changes

**File: `src/core/processor.py`**

Modify `ProcessingWorker.run()` to add new stage:

```python
# After SUMMARIZING stage, before key moments:

# Stage 3.5: Group transcript into sections
self._emit_progress(ProcessingStage.GROUPING_TRANSCRIPT, 0.40, "Grouping transcript...")
transcript_sections = self._group_transcript(clean_text, raw_transcript, metadata["duration"])
```

Add new method:
```python
def _group_transcript(self, transcript_text: str, raw_transcript: list, duration: int) -> list[TranscriptSection]:
    """Use AI to group transcript into logical sections."""

    # Determine expected section count based on duration and complexity
    if duration < 600:  # Under 10 min
        expected_sections = "2-5"
    elif duration < 1800:  # Under 30 min
        expected_sections = "8-15"
    else:
        expected_sections = "15-25"

    prompt = self.prompts.get("transcript_grouping", "...")
    prompt = prompt.replace("{expected_sections}", expected_sections)

    response = self.llm_client.chat(
        prompt=f"Video duration: {duration} seconds\n\nTranscript:\n{transcript_text[:20000]}",
        system_prompt=prompt,
        format_json=True,
    )

    sections = []
    if response.success:
        # Parse JSON response into TranscriptSection objects
        # Map raw_transcript segments to each section
        # Clean up and format the text content
        ...

    return sections
```

### Phase 4: Smart Screenshot Placement

**File: `src/core/processor.py`**

Modify screenshot extraction to work with sections:

```python
def _extract_section_screenshots(self, video: Video, sections: list[TranscriptSection]):
    """Extract one screenshot per transcript section."""

    for section in sections:
        # Calculate optimal timestamp for screenshot
        # Use middle of section, or detect scene changes
        screenshot_time = (section.start_time + section.end_time) / 2

        # Extract screenshot with black frame detection
        # Try multiple timestamps within section if needed
        ...

        section.screenshot_path = output_path
```

Add scene change detection (optional enhancement):
```python
def _find_best_screenshot_time(self, url: str, start: float, end: float) -> float:
    """Find the best timestamp for a screenshot within a time range.

    Looks for:
    - Visual changes (new slides, demos)
    - Avoids black frames and transitions
    - Prefers informative frames over talking heads
    """
    ...
```

### Phase 5: Update Display and Export

**File: `src/gui/main_window.py`**

Update `_display_video_summary()`:
```python
# Instead of separate Key Moments and Transcript sections:

if video.summary.transcript_sections:
    html.append('<h2>Content</h2>')

    for section in video.summary.transcript_sections:
        html.append('<div class="section">')

        # Section header with timestamp link
        html.append(f'<h3>[{section.timestamp_str}] {section.title}</h3>')

        # Screenshot if available
        if section.screenshot_path:
            html.append(f'<img src="file:///{section.screenshot_path}" />')
            if section.screenshot_description:
                html.append(f'<p class="caption">{section.screenshot_description}</p>')

        # Section content (the grouped transcript text)
        html.append(f'<p>{section.content}</p>')

        html.append('</div>')
```

**File: `src/core/export.py`**

Update `MarkdownExporter.video_to_markdown()`:
```markdown
## Content

### [00:00 - 02:30] Introduction to the Topic

![Section screenshot](screenshots/00000.jpg)

*Visual: Speaker introduces the main concept with a title slide showing...*

The speaker begins by explaining the fundamental concepts of...
This section covers the background and motivation for...

---

### [02:30 - 05:15] First Key Point

![Section screenshot](screenshots/00150.jpg)

*Visual: Diagram showing the relationship between...*

Moving into the first major topic, we learn that...
The key insight here is...
```

### Phase 6: Settings Integration

**File: `config/settings.json`**

Add new settings:
```json
{
  "processing": {
    "transcript_grouping": true,
    "min_section_duration": 30,
    "max_section_duration": 300,
    "adaptive_screenshots": true
  }
}
```

## File Changes Summary (COMPLETED)

| File | Changes | Status |
|------|---------|--------|
| `src/core/models.py` | Add `TranscriptSection` dataclass, update `Summary` | ✓ Done |
| `src/core/processor.py` | Add transcript grouping stage, modify screenshot logic | ✓ Done |
| `config/prompts.json` | Add `transcript_grouping` prompt | ✓ Done |
| `src/gui/main_window.py` | Update display to show sections with inline images | ✓ Done |
| `src/core/export.py` | Update markdown/obsidian/PDF export format | ✓ Done |
| `config/settings.json` | Add transcript grouping settings | ✓ Done |

## Migration Notes

- Existing videos will still work (backwards compatible)
- `key_moments` kept for legacy support
- New videos will have `transcript_sections` populated
- "Reprocess" option available in context menu to regenerate with new format

## Testing Checklist

- [ ] Short video (< 5 min) - should have 2-4 sections
- [ ] Medium video (10-20 min) - should have 6-12 sections
- [ ] Long video (30+ min) - should have 10-25 sections
- [ ] Tutorial video - sections should align with demos/slides
- [ ] Talking head video - fewer sections, screenshots less critical
- [ ] Export to Obsidian - verify inline images copied and work
- [ ] Export to PDF - verify layout renders correctly with images
- [ ] In-app display - verify sections show with inline screenshots
