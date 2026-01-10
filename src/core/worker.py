"""Worker thread for processing individual videos."""

import json
import logging
import re
from typing import List, Optional
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from core.models import Video, Summary, KeyMoment, TranscriptSection, Article, Quote, MediaType, SourceType
from core.transcript import TranscriptExtractor
from core.screenshot import ScreenshotExtractor
from core.vision import VisionAnalyzer
from core.quotes import QuoteExtractor
from core.queue import QueueItem, ProcessingStage
from core.prompt_provider import PromptProvider
from utils.media_utils import is_audio_file, get_audio_duration
from llm.ollama_client import OllamaClient

logger = logging.getLogger(__name__)


class ProcessingWorker(QThread):
    """Worker thread for processing a single video."""

    # Signals
    progress = Signal(str, ProcessingStage, float, str)  # video_id, stage, progress, message
    title_fetched = Signal(str, str)  # video_id, title
    completed = Signal(str, Video)  # video_id, video
    error = Signal(str, str)  # video_id, error_message
    screenshot_progress = Signal(str, int, int)  # video_id, current, total

    def __init__(
        self,
        queue_item: QueueItem,
        llm_client: OllamaClient,
        prompt_provider: PromptProvider,
        data_dir: Path,
        enable_screenshots: bool = True,
        enable_vision: bool = True,
        enable_key_moments: bool = True,
        output_mode: str = "summary",  # "summary" or "article"
        cookies_from_browser: str = None,
        cookies_file: str = None,
        detail_level: str = "standard",
        settings: dict = None,
    ):
        super().__init__()
        self.queue_item = queue_item
        self.llm_client = llm_client
        self.prompt_provider = prompt_provider
        self.data_dir = data_dir
        self.enable_screenshots = enable_screenshots
        self.enable_vision = enable_vision
        self.enable_key_moments = enable_key_moments
        self.output_mode = output_mode
        self.cookies_from_browser = cookies_from_browser
        self.cookies_file = cookies_file
        self.detail_level = detail_level
        self.settings = settings or {}
        self._cancelled = False

    def run(self):
        """Process the video or audio file."""
        video_id = self.queue_item.video_id
        url = self.queue_item.url

        logger.info(f"Starting processing for: {video_id} (mode: {self.output_mode})")

        try:
            # Detect if this is an audio file or YouTube URL
            is_audio = False
            audio_path = None
            
            if url.endswith(('.mp3', '.wav', '.m4a', '.flac', '.aac', '.ogg', '.opus', '.wma')):
                # Check if it's a file path
                try:
                    audio_path = Path(url)
                    if audio_path.exists() and is_audio_file(audio_path):
                        is_audio = True
                except (OSError, ValueError):
                    pass
            
            if is_audio and audio_path:
                self._process_audio_file(audio_path, video_id)
            else:
                self._process_youtube_video(video_id, url)

        except Exception as e:
            logger.error(f"[{video_id}] Processing failed: {e}", exc_info=True)
            self.error.emit(video_id, str(e))

    def _process_audio_file(self, audio_path: Path, video_id: str):
        """Process a local audio file."""
        logger.info(f"[{video_id}] Processing as audio file: {audio_path}")
        
        try:
            # Stage 1: Get audio metadata
            self._emit_progress(ProcessingStage.FETCHING_METADATA, 0.1, "Reading audio file...")
            title = audio_path.stem
            duration = get_audio_duration(audio_path)
            
            # Emit title
            self.title_fetched.emit(video_id, title)
            
            if self._cancelled:
                return
            
            # Stage 2: Transcribe audio with Whisper
            self._emit_progress(ProcessingStage.EXTRACTING_TRANSCRIPT, 0.2, "Transcribing audio...")
            clean_text = self.llm_client.transcribe_audio(audio_path)
            
            if not clean_text:
                raise ValueError("Whisper transcription failed or returned empty text")
            
            logger.info(f"[{video_id}] Audio transcribed: {len(clean_text)} chars")
            
            if self._cancelled:
                return
            
            # Create video object (as audio)
            video = Video(
                video_id=video_id,
                url=str(audio_path),
                title=title,
                channel="Local Audio",
                duration=duration,
                description="",
                transcript_raw=[],
                transcript_text=clean_text,
                media_type=MediaType.AUDIO,
                source_type=SourceType.LOCAL,
                processed_at=datetime.now(),
            )
            
            # Prepare metadata for LLM processing
            metadata = {
                "title": title,
                "channel": "Local Audio",
                "duration": duration,
                "description": ""
            }
            
            # ARTICLE MODE: Generate news-style article
            if self.output_mode == "article":
                self._emit_progress(ProcessingStage.GROUPING_TRANSCRIPT, 0.40, "Organizing content...")
                transcript_sections = self._group_transcript(clean_text, [], duration)
                
                if self._cancelled:
                    return
                
                self._emit_progress(ProcessingStage.SUMMARIZING, 0.45, "Generating article...")
                article = self._generate_article(clean_text, metadata, video, transcript_sections)
                logger.info(f"[{video_id}] Article generated: {article.headline}")
                
                if self._cancelled:
                    return
                
                # Extract quotes
                self._emit_progress(ProcessingStage.SUMMARIZING, 0.55, "Extracting key quotes...")
                quotes = self._extract_quotes(clean_text, [], transcript_sections)
                logger.info(f"[{video_id}] Extracted {len(quotes)} key quotes")
                
                summary = Summary(
                    brief=article.subheadline,
                    article=article,
                    transcript_sections=transcript_sections,
                    quotes=quotes,
                )
            else:
                # SUMMARY MODE
                self._emit_progress(ProcessingStage.SUMMARIZING, 0.50, "Generating summary...")
                summary_data = self._generate_summary(clean_text)
                
                self._emit_progress(ProcessingStage.GROUPING_TRANSCRIPT, 0.60, "Grouping content...")
                transcript_sections = self._group_transcript(clean_text, [], duration)
                
                self._emit_progress(ProcessingStage.SUMMARIZING, 0.70, "Extracting quotes...")
                quotes = self._extract_quotes(clean_text, [], transcript_sections)
                
                summary = Summary(
                    brief=summary_data.get("summary", ""),
                    key_points=summary_data.get("key_points", []),
                    topics=summary_data.get("topics", []),
                    transcript_sections=transcript_sections,
                    quotes=quotes,
                )
            
            video.summary = summary
            
            # Save to database
            self._emit_progress(ProcessingStage.SAVING, 0.90, "Saving results...")
            video.save_metadata(self.data_dir)
            self._save_transcript(video, [], clean_text)
            logger.info(f"[{video_id}] Completed: {video.title}")
            
            self._emit_progress(ProcessingStage.COMPLETE, 1.0, "Complete!")
            self.completed.emit(video_id, video)
            
        except Exception as e:
            logger.exception(f"[{video_id}] Error processing audio: {e}")
            self.error.emit(video_id, f"Audio processing error: {str(e)}")

    def _process_youtube_video(self, video_id: str, url: str):
        """Process a YouTube video."""
        try:
            # Stage 1: Fetch metadata
            self._emit_progress(ProcessingStage.FETCHING_METADATA, 0.1, "Fetching video info...")
            metadata = TranscriptExtractor.get_video_metadata(
                url,
                cookies_from_browser=self.cookies_from_browser,
                cookies_file=self.cookies_file,
            )
            logger.info(f"[{video_id}] Metadata fetched: {metadata.get('title', 'Unknown')}")

            # Emit title so queue can display it instead of video_id
            title = metadata.get("title", video_id)
            self.title_fetched.emit(video_id, title)

            if self._cancelled:
                logger.info(f"[{video_id}] Processing cancelled after metadata")
                return

            # Stage 2: Extract transcript
            self._emit_progress(ProcessingStage.EXTRACTING_TRANSCRIPT, 0.2, "Extracting transcript...")
            raw_transcript, clean_text = TranscriptExtractor.get_transcript(video_id)
            logger.info(f"[{video_id}] Transcript extracted: {len(clean_text)} chars, {len(raw_transcript)} segments")

            if self._cancelled:
                logger.info(f"[{video_id}] Processing cancelled after transcript")
                return

            # Create video object early
            video = Video(
                video_id=video_id,
                url=url,
                title=metadata["title"],
                channel=metadata["channel"],
                duration=metadata["duration"],
                thumbnail_url=metadata.get("thumbnail_url"),
                description=metadata.get("description"),
                transcript_raw=raw_transcript,
                transcript_text=clean_text,
                processed_at=datetime.now(),
                media_type=MediaType.VIDEO,
                source_type=SourceType.YOUTUBE,
            )

            # Download thumbnail (always)
            self._download_thumbnail(video)
            logger.debug(f"[{video_id}] Thumbnail downloaded: {video.thumbnail_path}")

            # ARTICLE MODE: Generate news-style article
            if self.output_mode == "article":
                # Stage 3: Group transcript into sections (for section-aware article generation)
                self._emit_progress(ProcessingStage.GROUPING_TRANSCRIPT, 0.40, "Organizing content by sections...")
                transcript_sections = self._group_transcript(clean_text, raw_transcript, metadata["duration"])
                logger.info(f"[{video_id}] Grouped transcript into {len(transcript_sections)} sections")

                if self._cancelled:
                    return

                # Stage 4: Generate article with section awareness
                self._emit_progress(ProcessingStage.SUMMARIZING, 0.45, "Generating article...")
                article = self._generate_article(clean_text, metadata, video, transcript_sections)
                logger.info(f"[{video_id}] Article generated: {article.headline}")

                if self._cancelled:
                    return

                # Extract screenshots at article's suggested timestamps
                if self.enable_screenshots and article.image_timestamps:
                    self._emit_progress(ProcessingStage.EXTRACTING_SCREENSHOTS, 0.60, "Capturing screenshots...")
                    article.image_paths = self._extract_article_screenshots(video, article.image_timestamps)
                    logger.info(f"[{video_id}] Extracted {len(article.image_paths)} article screenshots")

                # Extract quotes
                self._emit_progress(ProcessingStage.SUMMARIZING, 0.55, "Extracting key quotes...")
                quotes = self._extract_quotes(clean_text, raw_transcript, transcript_sections)
                logger.info(f"[{video_id}] Extracted {len(quotes)} key quotes")

                # Create summary with article
                summary = Summary(
                    brief=article.subheadline,
                    article=article,
                    transcript_sections=transcript_sections,
                    quotes=quotes,
                )
                video.summary = summary

            # SUMMARY MODE: Traditional summary with sections
            else:
                # Stage 3: Generate summary
                self._emit_progress(ProcessingStage.SUMMARIZING, 0.30, "Generating summary...")
                summary_data = self._generate_summary(clean_text)
                logger.info(f"[{video_id}] Summary generated: {len(summary_data.get('key_points', []))} key points")

                if self._cancelled:
                    return

                # Stage 4: Group transcript into sections
                self._emit_progress(ProcessingStage.GROUPING_TRANSCRIPT, 0.40, "Grouping transcript...")
                transcript_sections = self._group_transcript(clean_text, raw_transcript, metadata["duration"])
                logger.info(f"[{video_id}] Grouped transcript into {len(transcript_sections)} sections")

                if self._cancelled:
                    return

                # Stage 5: Identify key moments (only if enabled)
                key_moments = []
                if self.enable_key_moments:
                    self._emit_progress(ProcessingStage.IDENTIFYING_MOMENTS, 0.50, "Identifying key moments...")
                    key_moments = self._identify_key_moments(clean_text, raw_transcript)
                    logger.info(f"[{video_id}] Identified {len(key_moments)} key moments")

                    # Detect and mark ad moments
                    ad_count = 0
                    for km in key_moments:
                        try:
                            if self._is_ad_moment(km, raw_transcript):
                                km.is_ad = True
                                km.title = "Advertisement"
                                km.description = "[Ad skipped]"
                                ad_count += 1
                        except Exception:
                            continue
                    if ad_count > 0:
                        logger.info(f"[{video_id}] Marked {ad_count} moments as ads")

                if self._cancelled:
                    return

                # Stage 6: Extract quotes
                self._emit_progress(ProcessingStage.SUMMARIZING, 0.55, "Extracting key quotes...")
                quotes = self._extract_quotes(clean_text, raw_transcript, transcript_sections)
                logger.info(f"[{video_id}] Extracted {len(quotes)} key quotes")

                if self._cancelled:
                    return

                # Create summary object
                summary = Summary(
                    brief=summary_data.get("summary", ""),
                    key_points=summary_data.get("key_points", []),
                    topics=summary_data.get("topics", []),
                    key_moments=key_moments,
                    transcript_sections=transcript_sections,
                    quotes=quotes,
                )
                video.summary = summary

                # Stage 7: Extract screenshots for transcript sections (if enabled)
                if self.enable_screenshots and transcript_sections:
                    self._emit_progress(ProcessingStage.EXTRACTING_SCREENSHOTS, 0.60, "Capturing screenshots...")
                    logger.info(f"[{video_id}] Extracting screenshots for {len(transcript_sections)} sections")
                    self._extract_section_screenshots(video, transcript_sections)
                    screenshots_count = sum(1 for s in transcript_sections if s.screenshot_path)
                    logger.info(f"[{video_id}] Extracted {screenshots_count} section screenshots")

                if self._cancelled:
                    return

                # Stage 8: Analyze section screenshots with vision (if enabled)
                if self.enable_vision and self.enable_screenshots and transcript_sections:
                    self._emit_progress(ProcessingStage.ANALYZING_SCREENSHOTS, 0.80, "Analyzing screenshots...")
                    logger.info(f"[{video_id}] Analyzing section screenshots with vision model")
                    self._analyze_section_screenshots(video, raw_transcript)

            if self._cancelled:
                return

            # Save
            self._emit_progress(ProcessingStage.SAVING, 0.95, "Saving...")
            video.save_metadata(self.data_dir)
            self._save_transcript(video, raw_transcript, clean_text)
            logger.info(f"[{video_id}] Saved metadata and transcript")

            # Complete
            self._emit_progress(ProcessingStage.COMPLETE, 1.0, "Complete!")
            logger.info(f"[{video_id}] Processing complete!")
            self.completed.emit(video_id, video)

        except Exception as e:
            logger.error(f"[{video_id}] Processing failed: {e}", exc_info=True)
            self.error.emit(video_id, str(e))
    def _emit_progress(self, stage: ProcessingStage, progress: float, message: str):
        """Emit progress signal."""
        self.progress.emit(self.queue_item.video_id, stage, progress, message)

    def _generate_article(
        self,
        transcript_text: str,
        metadata: dict,
        video: Optional["Video"] = None,
        transcript_sections: Optional[List[TranscriptSection]] = None,
    ) -> Article:
        """Generate a news-style article from the transcript.

        Args:
            transcript_text: Clean transcript text
            metadata: Dict with title, channel, duration, etc.
            video: Optional Video object for source attribution (url, title, channel, duration)
            transcript_sections: Optional list of TranscriptSection for section-aware generation
        """
        # Choose prompt based on whether we have sections
        use_sections = transcript_sections and len(transcript_sections) > 0
        prompt = self.prompt_provider.get_article_prompt(section_aware=use_sections)

        # For very long transcripts, use chunking or summarize first
        transcript_len = len(transcript_text)
        duration = metadata.get("duration", 0)

        # For longer videos, truncate but keep a good portion
        if transcript_len > 30000:
            # Keep first 15k and last 5k to get intro and conclusion
            truncated_text = (
                transcript_text[:15000] + "\n\n[...middle section condensed...]\n\n" + transcript_text[-5000:]
            )
            logger.info(f"Truncated transcript from {transcript_len} to ~20k chars for article generation")
        else:
            truncated_text = transcript_text

        # Build section context if available
        sections_context = ""
        if use_sections:
            section_lines = ["TRANSCRIPT SECTIONS:"]
            for i, section in enumerate(transcript_sections, 1):
                section_lines.append(
                    f"\n{i}. [{section.timestamp_str}] {section.title}\n"
                    f"   Key Point: {section.key_point}\n"
                    f"   Content: {section.content[:300]}{'...' if len(section.content) > 300 else ''}"
                )
            sections_context = "\n".join(section_lines) + "\n\n"

        # Add video context
        context = f"""VIDEO INFO:
- Title: {metadata.get('title', 'Unknown')}
- Channel: {metadata.get('channel', 'Unknown')}
- Duration: {duration} seconds ({duration // 60} minutes)
- Video URL: {metadata.get('url', 'N/A')}

{sections_context}TRANSCRIPT:
{truncated_text}"""

        logger.info(
            f"Generating {'section-aware ' if use_sections else ''}article for: {metadata.get('title', 'Unknown')} "
            f"(sections: {len(transcript_sections) if use_sections else 0}, context: {len(context)} chars)"
        )

        response = self.llm_client.chat(
            prompt=context,
            system_prompt=prompt,
            format_json=True,
        )

        if response.success:
            logger.debug(f"Article LLM response received: {len(response.content)} chars")
            try:
                # Try to extract JSON from response
                content = response.content.strip()

                if not content:
                    logger.warning("Empty response from LLM for article generation")
                    return self._generate_fallback_article(transcript_text, metadata, video, transcript_sections)

                # Handle markdown code blocks
                if content.startswith("```"):
                    lines = content.split("\n")
                    json_lines = []
                    in_block = False
                    for line in lines:
                        if line.startswith("```"):
                            in_block = not in_block
                            continue
                        if in_block:
                            json_lines.append(line)
                    content = "\n".join(json_lines)

                data = json.loads(content)

                article_content = data.get("article", "")

                # Verify we got actual content
                if not article_content or len(article_content) < 100:
                    logger.warning(f"Article content too short ({len(article_content)} chars), using fallback")
                    return self._generate_fallback_article(transcript_text, metadata, video)

                logger.info(f"Article generated successfully: {len(article_content)} chars")

                # Get screenshot count from settings and limit image_timestamps
                screenshot_count = self.settings.get("processing", {}).get("screenshot_count", 5)
                suggested_timestamps = [float(t) for t in data.get("image_timestamps", [])]

                # Limit to user-configured screenshot count
                if len(suggested_timestamps) > screenshot_count:
                    # Use evenly distributed selection
                    step = len(suggested_timestamps) / screenshot_count
                    image_timestamps = [suggested_timestamps[int(i * step)] for i in range(screenshot_count)]
                    logger.info(f"Limited screenshots from {len(suggested_timestamps)} to {screenshot_count}")
                else:
                    image_timestamps = suggested_timestamps

                # Create Article with source attribution metadata
                article = Article(
                    headline=data.get("headline", metadata.get("title", "Untitled")),
                    subheadline=data.get("subheadline", ""),
                    content=article_content,
                    image_timestamps=image_timestamps,
                )
                
                # Populate source metadata if video object available
                if video:
                    article.video_url = video.url
                    article.video_title = video.title
                    article.channel_name = video.channel
                    article.video_duration = video.duration
                    # creator field could be enhanced from channel name or video description parsing
                    article.creator = video.channel
                
                return article
            except (json.JSONDecodeError, ValueError, TypeError) as e:
                logger.warning(f"Failed to parse article JSON: {e}")
                logger.debug(f"Raw response: {response.content[:500]}...")

                # If the response looks like an article (has paragraphs), use it directly
                if response.content and len(response.content) > 200 and "\n" in response.content:
                    logger.info("Using raw LLM response as article content")
                    article = Article(
                        headline=metadata.get("title", "Untitled"),
                        subheadline="",
                        content=response.content,
                        image_timestamps=[],
                    )
                    # Still populate source metadata
                    if video:
                        article.video_url = video.url
                        article.video_title = video.title
                        article.channel_name = video.channel
                        article.video_duration = video.duration
                        article.creator = video.channel
                    return article

                # Otherwise generate fallback
                return self._generate_fallback_article(transcript_text, metadata, video, transcript_sections)
        else:
            logger.error(f"Article generation failed: {response.error}")
            return self._generate_fallback_article(transcript_text, metadata, video, transcript_sections)

    def _generate_fallback_article(
        self,
        transcript_text: str,
        metadata: dict,
        video: Optional["Video"] = None,
        transcript_sections: Optional[List[TranscriptSection]] = None,
    ) -> Article:
        """Generate a simple article when full generation fails.
        
        Args:
            transcript_text: Clean transcript text
            metadata: Dict with title, channel, duration, etc.
            video: Optional Video object for source attribution
            transcript_sections: Optional sections for section-aware fallback
        """
        logger.info("Generating fallback article from transcript")

        title = metadata.get("title", "Untitled Video")
        channel = metadata.get("channel", "Unknown")
        duration = metadata.get("duration", 0)

        # If we have sections, use them to structure the fallback article
        if transcript_sections:
            article_parts = [f"# {title}\n"]

            # Add introduction
            article_parts.append(f"*From {channel} ({duration // 60} minutes)*\n")
            article_parts.append("## Overview\n")
            article_parts.append(f"This video covers {len(transcript_sections)} main topics.\n\n")

            # Add a section for each transcript section
            for i, section in enumerate(transcript_sections, 1):
                article_parts.append(f"## {section.title}\n")
                article_parts.append(f"*[{section.timestamp_str}]*\n\n")
                article_parts.append(f"{section.content[:500]}{'...' if len(section.content) > 500 else ''}\n")
                article_parts.append(f"**Key Point:** {section.key_point}\n\n")

            content = "\n".join(article_parts)
            # Get screenshot count from settings
            screenshot_count = self.settings.get("processing", {}).get("screenshot_count", 5)
            image_timestamps = [s.midpoint for s in transcript_sections[:screenshot_count]]

        else:
            # Original fallback without sections
            # Split into paragraphs (roughly every 500 chars)
            words = transcript_text.split()
            paragraphs = []
            current_para = []
            char_count = 0

            for word in words[:3000]:  # Limit to first ~3000 words
                current_para.append(word)
                char_count += len(word) + 1

                if char_count > 400:
                    paragraphs.append(" ".join(current_para))
                    current_para = []
                    char_count = 0

            if current_para:
                paragraphs.append(" ".join(current_para))

            # Build a simple article
            article_parts = [
                f"# {title}\n",
                f"*From {channel} ({duration // 60} minutes)*\n",
                "## Overview\n",
            ]

            # Add paragraphs with occasional headers
            for i, para in enumerate(paragraphs[:20]):  # Limit to 20 paragraphs
                if i > 0 and i % 4 == 0:
                    article_parts.append(f"\n## Part {i // 4 + 1}\n")
                article_parts.append(para + "\n")

            content = "\n".join(article_parts)

            # Generate evenly-spaced timestamps respecting screenshot_count setting
            screenshot_count = self.settings.get("processing", {}).get("screenshot_count", 5)
            image_timestamps = []
            if duration > 60:
                interval = duration / (screenshot_count + 1)
                for i in range(1, screenshot_count + 1):
                    image_timestamps.append(i * interval)

        article = Article(
            headline=title,
            subheadline=f"Content from {channel}",
            content=content,
            image_timestamps=image_timestamps,
        )
        
        # Populate source metadata if video object available
        if video:
            article.video_url = video.url
            article.video_title = video.title
            article.channel_name = video.channel
            article.video_duration = video.duration
            article.creator = video.channel
        
        return article

    def _extract_article_screenshots(self, video: Video, timestamps: list[float]) -> list[str]:
        """Extract screenshots at specific timestamps for the article with quality filtering."""
        paths = []
        video_dir = video.get_data_path(self.data_dir)
        screenshots_dir = video_dir / "screenshots"
        screenshots_dir.mkdir(parents=True, exist_ok=True)

        # Get quality filter setting
        enable_quality_filter = self.settings.get("processing", {}).get("enable_quality_filter", True)
        extractor = ScreenshotExtractor()

        for i, timestamp in enumerate(timestamps):
            # Clamp timestamp to video duration
            timestamp = max(0, min(timestamp, video.duration - 1))

            screenshot_success = False

            # Try multiple offsets to find quality screenshot
            offsets = [0, 0.5, -0.5, 1.0, -1.0] if enable_quality_filter else [0]

            for offset in offsets:
                try_timestamp = max(0, min(timestamp + offset, video.duration - 1))
                output_path = screenshots_dir / f"article_{i:03d}_{int(timestamp):05d}.jpg"

                try:
                    success = extractor.extract_screenshot_from_url(
                        video.url,
                        try_timestamp,
                        output_path,
                    )

                    if success and output_path.exists():
                        # Check quality if filter enabled
                        if enable_quality_filter:
                            if extractor.is_quality_screenshot(output_path):
                                paths.append(str(output_path))
                                screenshot_success = True
                                logger.debug(f"Quality article screenshot at {timestamp}s")
                                break
                            else:
                                # Failed quality check
                                logger.debug(f"Article screenshot at {try_timestamp}s failed quality check")
                                try:
                                    output_path.unlink()
                                except Exception:
                                    pass
                        else:
                            # No quality filter - accept first success
                            paths.append(str(output_path))
                            screenshot_success = True
                            break
                except Exception as e:
                    logger.warning(f"Failed to extract screenshot at {try_timestamp}s: {e}")

            if not screenshot_success:
                logger.warning(f"Could not get quality article screenshot at {timestamp}s")

        return paths

    def _generate_summary(self, transcript_text: str) -> dict:
        """Generate summary using LLM."""
        # Use detail level from settings (brief, standard, detailed)
        prompt = self.prompt_provider.get_summary_prompt(detail_level=self.detail_level)

        # For detailed mode, allow more transcript text
        max_transcript_len = 25000 if self.detail_level == "detailed" else 15000

        response = self.llm_client.chat(
            prompt=f"Transcript:\n\n{transcript_text[:max_transcript_len]}",
            system_prompt=prompt,
            format_json=True,
        )

        if response.success:
            try:
                result = json.loads(response.content)
                # Ensure we have expected fields
                if isinstance(result, dict):
                    result.setdefault("summary", "")
                    result.setdefault("key_points", [])
                    result.setdefault("topics", [])
                    return result
                return {"summary": str(result), "key_points": [], "topics": []}
            except json.JSONDecodeError:
                return {"summary": response.content[:500], "key_points": [], "topics": []}
        else:
            return {"summary": f"Error: {response.error}", "key_points": [], "topics": []}

    def _group_transcript(self, transcript_text: str, raw_transcript: list, duration: int) -> list[TranscriptSection]:
        """Use AI to group transcript into logical sections/paragraphs."""
        prompt = self.prompt_provider.get_transcript_grouping_prompt()
        if not prompt:
            logger.warning("No transcript_grouping prompt found, using fallback")
            return self._create_fallback_sections(raw_transcript, duration)

        # Determine expected section count based on video duration
        if duration < 300:  # Under 5 min
            min_sections = 3
            expected_range = "3-5"
        elif duration < 600:  # Under 10 min
            min_sections = 4
            expected_range = "4-8"
        elif duration < 1200:  # Under 20 min
            min_sections = 8
            expected_range = "8-12"
        elif duration < 2400:  # Under 40 min
            min_sections = 12
            expected_range = "12-20"
        else:
            min_sections = 20
            expected_range = "20-30"

        # Add duration context to prompt
        duration_context = f"Video duration: {duration} seconds ({duration // 60} minutes {duration % 60} seconds).\nYou MUST create {expected_range} sections. Minimum required: {min_sections} sections."

        response = self.llm_client.chat(
            prompt=f"{duration_context}\n\nTranscript:\n\n{transcript_text[:20000]}",
            system_prompt=prompt,
            format_json=True,
        )

        sections = []
        if response.success:
            try:
                # Try to extract JSON from response
                content = response.content.strip()

                # Sometimes LLMs wrap JSON in markdown code blocks
                if content.startswith("```"):
                    # Extract content between code blocks
                    lines = content.split("\n")
                    json_lines = []
                    in_block = False
                    for line in lines:
                        if line.startswith("```"):
                            in_block = not in_block
                            continue
                        if in_block:
                            json_lines.append(line)
                    content = "\n".join(json_lines)

                data = json.loads(content)

                # Handle various response formats
                section_data = None
                if isinstance(data, list):
                    section_data = data
                elif isinstance(data, dict):
                    for key in ["sections", "transcript_sections", "items", "paragraphs", "data"]:
                        if key in data and isinstance(data[key], list):
                            section_data = data[key]
                            break
                    if not section_data and "start_time" in data:
                        section_data = [data]

                if section_data:
                    for s in section_data:
                        if not isinstance(s, dict):
                            continue

                        start_time = float(s.get("start_time", 0))
                        end_time = float(s.get("end_time", start_time + 60))
                        title = s.get("title", "Section")
                        key_point = s.get("key_point", s.get("summary", ""))

                        # Get the actual transcript content for this time range
                        content = self._get_transcript_content_for_range(
                            raw_transcript, start_time, end_time
                        )

                        if content:
                            sections.append(TranscriptSection(
                                start_time=start_time,
                                end_time=end_time,
                                title=title,
                                content=content,
                                key_point=key_point,
                            ))

                logger.info(f"AI grouped transcript into {len(sections)} sections")

            except (json.JSONDecodeError, ValueError, TypeError) as e:
                logger.warning(f"Failed to parse transcript grouping response: {e}")
                logger.debug(f"Raw response: {response.content[:500]}")

        # Fallback: if AI returned too few sections, create sections automatically
        if len(sections) < min_sections:
            logger.warning(f"AI returned only {len(sections)} sections, expected at least {min_sections}. Using fallback.")
            sections = self._create_fallback_sections(raw_transcript, duration)

        return sections

    def _create_fallback_sections(self, raw_transcript: list, duration: int) -> list[TranscriptSection]:
        """Create sections automatically by splitting transcript into time-based chunks."""
        # Target section length: 90 seconds for shorter videos, up to 150 seconds for longer
        if duration < 600:
            target_section_length = 90
        elif duration < 1200:
            target_section_length = 120
        else:
            target_section_length = 150

        num_sections = max(3, duration // target_section_length)
        section_length = duration / num_sections

        sections = []
        for i in range(num_sections):
            start_time = i * section_length
            end_time = min((i + 1) * section_length, duration)

            content = self._get_transcript_content_for_range(raw_transcript, start_time, end_time)

            if content:
                # Generate a simple title based on position
                if i == 0:
                    title = "Introduction"
                elif i == num_sections - 1:
                    title = "Conclusion"
                else:
                    title = f"Part {i + 1}"

                sections.append(TranscriptSection(
                    start_time=start_time,
                    end_time=end_time,
                    title=title,
                    content=content,
                    key_point="",
                ))

        logger.info(f"Created {len(sections)} fallback sections")
        return sections

    def _get_transcript_content_for_range(self, raw_transcript: list, start_time: float, end_time: float) -> str:
        """Extract and clean transcript text for a given time range."""
        segments = []
        for segment in raw_transcript:
            seg_start = segment.get("start", 0)
            seg_end = seg_start + segment.get("duration", 0)

            # Include segments that overlap with our range
            if seg_end >= start_time and seg_start <= end_time:
                text = segment.get("text", "").strip()
                if text:
                    segments.append(text)

        # Join segments and clean up
        content = " ".join(segments)
        # Clean up multiple spaces
        content = re.sub(r'\s+', ' ', content).strip()
        return content

    def _extract_section_screenshots(self, video: Video, sections: list[TranscriptSection]):
        """Extract one screenshot per transcript section with quality filtering."""
        extractor = ScreenshotExtractor()

        if not extractor.is_available:
            return

        video_dir = video.get_data_path(self.data_dir)
        screenshots_dir = video_dir / "screenshots"
        screenshots_dir.mkdir(parents=True, exist_ok=True)

        # Get quality filter setting from settings
        enable_quality_filter = self.settings.get("processing", {}).get("enable_quality_filter", True)

        total = len(sections)
        for i, section in enumerate(sections):
            if self._cancelled:
                return

            self.screenshot_progress.emit(video.video_id, i + 1, total)

            # Use the midpoint of the section for the screenshot
            screenshot_time = section.midpoint

            # Try multiple offsets to find a quality frame
            offsets = [0, 0.5, -0.5, 1.0, -1.0, 2.0, -2.0, 5, -5, 10]
            screenshot_success = False

            for offset in offsets:
                if self._cancelled:
                    return

                try_timestamp = max(0, min(screenshot_time + offset, video.duration - 1))
                output_path = screenshots_dir / f"section_{i:03d}_{int(section.start_time):05d}.jpg"

                success = extractor.extract_screenshot_from_url(
                    video.url,
                    try_timestamp,
                    output_path,
                )

                if success:
                    # Check quality if filter is enabled
                    if enable_quality_filter:
                        if extractor.is_quality_screenshot(output_path):
                            section.screenshot_path = str(output_path)
                            screenshot_success = True
                            if offset != 0:
                                logger.info(f"[{video.video_id}] Quality screenshot at {section.start_time}s with offset {offset}s")
                            break
                        else:
                            # Failed quality check - clean up and try next offset
                            logger.debug(f"[{video.video_id}] Screenshot at {try_timestamp}s failed quality check")
                            try:
                                output_path.unlink()
                            except Exception:
                                pass
                            continue
                    else:
                        # No quality filter - accept first successful screenshot
                        section.screenshot_path = str(output_path)
                        screenshot_success = True
                        break

            if not screenshot_success:
                logger.warning(f"[{video.video_id}] Could not get quality screenshot for section at {section.start_time}s")

    def _analyze_section_screenshots(self, video: Video, raw_transcript: list):
        """Analyze section screenshots with vision model."""
        if not video.summary or not video.summary.transcript_sections:
            return

        # Note: VisionAnalyzer still uses raw prompts dict
        # Fabric integration for vision is handled via prompt_provider
        vision_prompts = {
            "default": self.prompt_provider.get_vision_prompt("default", ""),
            "code": self.prompt_provider.get_vision_prompt("code", ""),
            "presentation": self.prompt_provider.get_vision_prompt("presentation", ""),
        }

        analyzer = VisionAnalyzer(
            llm_client=self.llm_client,
            context_window=30,
            prompts=vision_prompts,
        )

        for section in video.summary.transcript_sections:
            if self._cancelled:
                return

            if section.screenshot_path and Path(section.screenshot_path).exists():
                description = analyzer.analyze_with_auto_detect(
                    Path(section.screenshot_path),
                    raw_transcript,
                    section.midpoint,
                )
                section.screenshot_description = description

    def _parse_key_moments_json(self, json_content: str) -> list[KeyMoment]:
        """Parse key moments from JSON response, handling various formats LLMs may return."""
        key_moments = []
        try:
            data = json.loads(json_content)
            moments_data = None

            # Handle different JSON formats LLMs may return
            if isinstance(data, list):
                # Direct array of moments
                moments_data = data
            elif isinstance(data, dict):
                # Check for parallel arrays format: {"timestamp": [...], "title": [...]}
                if "timestamp" in data and isinstance(data["timestamp"], list):
                    timestamps = data["timestamp"]
                    titles = data.get("title", []) if isinstance(data.get("title"), list) else []
                    descriptions = data.get("description", []) if isinstance(data.get("description"), list) else []
                    importances = data.get("importance", []) if isinstance(data.get("importance"), list) else []

                    for i, ts in enumerate(timestamps[:25]):
                        try:
                            ts_val = float(ts) if not isinstance(ts, str) else float(ts)
                        except (ValueError, TypeError):
                            ts_val = 0.0
                        key_moments.append(KeyMoment(
                            timestamp=ts_val,
                            title=titles[i] if i < len(titles) else "",
                            description=descriptions[i] if i < len(descriptions) else "",
                            importance=importances[i] if i < len(importances) else "",
                        ))
                    return key_moments
                # Check for wrapper keys: items, timestamps, moments, key_moments
                for key in ["items", "timestamps", "moments", "key_moments"]:
                    if key in data and isinstance(data[key], list):
                        moments_data = data[key]
                        break
                # Single object instead of array
                if not moments_data and "timestamp" in data:
                    moments_data = [data]

            # Process moments_data if we have it
            if moments_data:
                for m in moments_data[:25]:
                    if isinstance(m, (int, float)):
                        timestamp = float(m)
                        title = ""
                        description = ""
                    elif isinstance(m, str):
                        try:
                            timestamp = float(m)
                        except ValueError:
                            timestamp = 0.0
                        title = ""
                        description = ""
                    else:
                        # Get timestamp - might be under different keys
                        ts_val = m.get("timestamp", m.get("transcript_timestamp", m.get("time", 0)))
                        try:
                            timestamp = float(ts_val) if ts_val else 0.0
                        except (ValueError, TypeError):
                            timestamp = 0.0
                        title = m.get("title", "")
                        description = m.get("description", "")

                    key_moments.append(KeyMoment(
                        timestamp=timestamp,
                        title=title,
                        description=description,
                        importance=m.get("importance", "") if isinstance(m, dict) else "",
                    ))
        except (json.JSONDecodeError, ValueError, TypeError, AttributeError):
            pass

        return key_moments

    def _identify_key_moments(self, transcript_text: str, raw_transcript: list) -> list[KeyMoment]:
        """Identify key moments in the video."""
        prompt = self.prompt_provider.get_key_moments_prompt()

        response = self.llm_client.chat(
            prompt=f"Transcript:\n\n{transcript_text[:15000]}",
            system_prompt=prompt,
            format_json=True,
        )

        key_moments = []
        if response.success:
            # First, try to parse JSON structured response using the flexible parser
            key_moments = self._parse_key_moments_json(response.content)
            parsed = len(key_moments) > 0

            if not parsed:
                self._log_debug("Initial KeyMoment JSON parse returned no moments")

            # If JSON parsing failed or returned no moments, try to force JSON via retries
            if not parsed or not key_moments:
                followup_instruction = (
                    "The previous response was not valid JSON.\n"
                    "Please return ONLY a valid JSON array of objects with the following fields:\n"
                    "- timestamp: number (seconds from start)\n"
                    "- title: string\n"
                    "- description: string\n"
                    "- importance: string (optional)\n\n"
                    "Example:\n"
                    "[{\"timestamp\": 12.5, \"title\": \"Intro\", \"description\": \"Host introduces topic\", \"importance\": \"high\"}]"
                )

                retries = 2
                retry_response = None
                for attempt in range(retries):
                    try:
                        self._log_debug(f"Attempting JSON-forcing retry {attempt+1}/{retries} for key moments")
                        retry_response = self.llm_client.chat(
                            prompt=f"Transcript:\n\n{transcript_text[:15000]}\n\nPlease extract key moments as JSON.",
                            system_prompt=followup_instruction,
                            format_json=True,
                        )

                        if retry_response and retry_response.success:
                            retry_moments = self._parse_key_moments_json(retry_response.content)
                            if retry_moments:
                                key_moments.extend(retry_moments[:25])
                                parsed = True
                                break
                            else:
                                self._log_debug("Retry response still not parseable")
                                continue
                    except Exception as e:
                        self._log_debug(f"JSON-forcing retry error: {e}")

                # If still nothing, try free-text parsing as a last resort
                if not parsed or not key_moments:
                    text_moments = self._parse_key_moments_from_text(response.content)
                    if text_moments:
                        key_moments.extend(text_moments[:25])
                        self._log_debug(f"Parsed {len(text_moments)} key moments from free-text response")
                    else:
                        # Log the raw response for debugging
                        self._log_debug("No key moments found in response. Raw response follows:\n" + str(response.content))

        else:
            self._log_debug(f"LLM key moment request failed: {response.error}")

        return key_moments

    def _is_ad_moment(self, moment: KeyMoment, raw_transcript: list) -> bool:
        """Detect whether a key moment is an advertisement based on transcript context.

        Uses a weighted scoring system with strong and weak indicators.
        Only marks as ad if there's strong evidence (multi-phrase patterns).
        """
        try:
            # Get nearby transcript text
            context = TranscriptExtractor.get_transcript_context(raw_transcript, moment.timestamp, window=15)
            ctx = (context or "").lower()

            # Strong indicators (high confidence - these are almost always ads)
            strong_phrases = [
                "sponsored by", "brought to you by", "this video is sponsored",
                "today's sponsor", "use code", "promo code", "use my code",
                "link in the description", "link in the bio", "discount code",
                "percent off with", "% off with",
            ]

            # Weak indicators (need multiple to count)
            weak_keywords = [
                "sponsor", "check out", "giveaway", "partner",
            ]

            # Check for strong indicators first - any match is definitive
            for phrase in strong_phrases:
                if phrase in ctx:
                    return True

            # For weak indicators, need at least 2 matches
            weak_score = sum(1 for kw in weak_keywords if kw in ctx)
            return weak_score >= 2
        except Exception:
            return False

    def _parse_key_moments_from_text(self, text: str) -> List[KeyMoment]:
        """Parse timestamps and titles from free-form text responses.

        Looks for patterns like `HH:MM:SS`, `MM:SS`, or `MM:SS - Title` on lines.
        """
        moments: List[KeyMoment] = []

        if not text:
            return moments

        # Normalize and split into lines
        lines = str(text).splitlines()

        # Regex to find H:MM:SS or MM:SS
        ts_pattern = re.compile(r"\b(?:(\d+):)?([0-5]?\d):([0-5]?\d)\b")

        seen_seconds = set()

        for line in lines:
            # Search for all timestamps in line
            for match in ts_pattern.finditer(line):
                h = match.group(1)
                m = match.group(2)
                s = match.group(3)

                hours = int(h) if h else 0
                minutes = int(m)
                seconds = int(s)
                total = hours * 3600 + minutes * 60 + seconds

                if total in seen_seconds:
                    continue
                seen_seconds.add(total)

                # Attempt to extract title/description following the timestamp
                rest = line[match.end():].strip()
                title = ""
                description = ""
                if rest:
                    # If delimited by '-' or '–' or ':' use that
                    parts = re.split(r"\s[-–:]\s", rest, maxsplit=1)
                    title = parts[0].strip()
                    if len(parts) > 1:
                        description = parts[1].strip()
                else:
                    # Try to use the next line as a description
                    next_idx = lines.index(line) + 1
                    if next_idx < len(lines):
                        description = lines[next_idx].strip()

                moments.append(KeyMoment(timestamp=float(total), title=title, description=description))

        return moments

    def _extract_quotes(
        self, transcript_text: str, raw_transcript: list, transcript_sections: list
    ) -> list:
        """Extract important quotes from the transcript.

        Args:
            transcript_text: Clean transcript text
            raw_transcript: Raw transcript with timestamps
            transcript_sections: Grouped transcript sections (for section mapping)

        Returns:
            List of Quote objects
        """
        try:
            extractor = QuoteExtractor()
            quotes = extractor.extract_quotes(
                transcript_text=transcript_text,
                transcript_sections=transcript_sections,
                raw_transcript=raw_transcript,
                min_quotes=5,
                max_quotes=15,
            )
            logger.info(f"Extracted {len(quotes)} quotes from transcript")
            return quotes
        except Exception as e:
            logger.warning(f"Quote extraction failed: {e}", exc_info=True)
            return []

    def _log_debug(self, message: str) -> None:
        """Log debug message using standard logging."""
        logger.debug(message)

    def _download_thumbnail(self, video: Video):
        """Download video thumbnail (independent of screenshot extraction)."""
        if not video.thumbnail_url:
            return

        try:
            from core.screenshot import ScreenshotExtractor
            extractor = ScreenshotExtractor()

            video_dir = video.get_data_path(self.data_dir)
            video_dir.mkdir(parents=True, exist_ok=True)
            thumb_path = video_dir / "thumbnail.jpg"

            result = extractor.download_thumbnail(video.thumbnail_url, thumb_path)
            if result:
                video.thumbnail_path = str(result)
        except Exception as e:
            self._log_debug(f"Failed to download thumbnail: {e}")

    def _extract_screenshots(self, video: Video, key_moments: list[KeyMoment]):
        """Extract screenshots for key moments, skipping black frames."""
        extractor = ScreenshotExtractor()

        if not extractor.is_available:
            return

        video_dir = video.get_data_path(self.data_dir)
        screenshots_dir = video_dir / "screenshots"
        screenshots_dir.mkdir(parents=True, exist_ok=True)

        total = len(key_moments)
        for i, moment in enumerate(key_moments):
            if self._cancelled:
                return

            self.screenshot_progress.emit(video.video_id, i + 1, total)

            # Skip ad moments (we note them but do not capture images)
            if getattr(moment, "is_ad", False):
                continue

            # Try to get a non-black screenshot
            # Attempt at the exact timestamp first, then try offsets if black
            offsets = [0, 2, -2, 5, -5, 10]  # Seconds to try
            screenshot_success = False

            for offset in offsets:
                if self._cancelled:
                    return

                try_timestamp = max(0, moment.timestamp + offset)
                output_path = screenshots_dir / f"{int(moment.timestamp):05d}.jpg"

                success = extractor.extract_screenshot_from_url(
                    video.url,
                    try_timestamp,
                    output_path,
                )

                if success:
                    # Check if it's a black frame
                    if extractor.is_black_frame(output_path):
                        logger.debug(f"[{video.video_id}] Black frame at {try_timestamp}s, trying offset...")
                        # Delete the black frame and try next offset
                        try:
                            output_path.unlink()
                        except Exception:
                            pass
                        continue
                    else:
                        # Good screenshot found
                        moment.screenshot_path = str(output_path)
                        screenshot_success = True
                        if offset != 0:
                            logger.info(f"[{video.video_id}] Used offset {offset}s for moment at {moment.timestamp}s")
                        break

            if not screenshot_success:
                logger.warning(f"[{video.video_id}] Could not get non-black screenshot for moment at {moment.timestamp}s")

    def _analyze_screenshots(self, video: Video, raw_transcript: list):
        """Analyze screenshots with vision model."""
        if not video.summary:
            return

        # Note: VisionAnalyzer still uses raw prompts dict
        # Fabric integration for vision is handled via prompt_provider
        vision_prompts = {
            "default": self.prompt_provider.get_vision_prompt("default", ""),
            "code": self.prompt_provider.get_vision_prompt("code", ""),
            "presentation": self.prompt_provider.get_vision_prompt("presentation", ""),
        }

        analyzer = VisionAnalyzer(
            llm_client=self.llm_client,
            context_window=30,
            prompts=vision_prompts,
        )

        for moment in video.summary.key_moments:
            if self._cancelled:
                return

            if moment.screenshot_path and Path(moment.screenshot_path).exists():
                description = analyzer.analyze_with_auto_detect(
                    Path(moment.screenshot_path),
                    raw_transcript,
                    moment.timestamp,
                )
                moment.vision_description = description

    def _save_transcript(self, video: Video, raw_transcript: list, clean_text: str):
        """Save transcript files."""
        video_dir = video.get_data_path(self.data_dir)
        video_dir.mkdir(parents=True, exist_ok=True)

        # Save raw transcript with timestamps
        with open(video_dir / "transcript.json", "w", encoding="utf-8") as f:
            json.dump(raw_transcript, f, indent=2, ensure_ascii=False)

        # Save clean text
        with open(video_dir / "transcript.txt", "w", encoding="utf-8") as f:
            f.write(clean_text)

    def cancel(self):
        """Cancel processing."""
        self._cancelled = True
