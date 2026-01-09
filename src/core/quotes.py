"""Quote extraction and analysis from video transcripts."""

import re
import logging
from typing import Optional, List
from core.models import Quote, TranscriptSection

logger = logging.getLogger(__name__)


class QuoteExtractor:
    """Extracts important quotes from transcripts with scoring and timestamp linking."""

    # Patterns that indicate quote-worthy content
    QUOTE_TRIGGERS = {
        "important_phrases": [
            r"\b(believe|think|found|discovered|showed|proved|said|stated|explained|argued|noted|suggest|indicates|demonstrates)\b",
            r"\b(crucial|critical|important|significant|major|fundamental|essential|key|vital)\b",
            r"\b(new|first|breakthrough|revolutionary|unprecedented|innovative|unique)\b",
        ],
        "statistics_patterns": [
            r"\b\d+\s*(%|percent|million|billion|thousand|times|percent|x)\b",
            r"\b(one\s+in|1\s+in)\s*\d+\b",
            r"\b(increased|decreased|grew|doubled|tripled)\s+by\s+\d+",
        ],
        "conclusion_phrases": [
            r"\b(in conclusion|ultimately|therefore|as a result|in summary|overall|finally)\b",
            r"\b(this means|this suggests|this indicates|this shows)\b",
        ],
    }

    # Min/max quote length (words)
    MIN_QUOTE_LENGTH = 8
    MAX_QUOTE_LENGTH = 100

    def extract_quotes(
        self,
        transcript_text: str,
        transcript_sections: List[TranscriptSection],
        raw_transcript: Optional[List[dict]] = None,
        min_quotes: int = 5,
        max_quotes: int = 15,
    ) -> List[Quote]:
        """Extract important quotes from transcript.

        Args:
            transcript_text: Full cleaned transcript text
            transcript_sections: Grouped transcript sections with timestamps
            raw_transcript: Raw transcript from YouTube (list of dicts with 'text' and 'start' keys)
            min_quotes: Minimum number of quotes to extract
            max_quotes: Maximum number of quotes to extract

        Returns:
            List of Quote objects sorted by importance score (descending)
        """
        logger.info(f"Extracting quotes from transcript (target: {min_quotes}-{max_quotes})")

        if not transcript_text.strip():
            logger.warning("Empty transcript, returning no quotes")
            return []

        # Extract candidate quotes using multiple methods
        candidates = []

        # Method 1: Extract from sentences containing trigger words
        candidates.extend(self._extract_trigger_quotes(transcript_text))

        # Method 2: Use timestamps from raw transcript to get more precise quotes
        if raw_transcript:
            candidates.extend(self._extract_from_raw_transcript(raw_transcript, transcript_sections))

        # Score all candidates
        scored_quotes = []
        for text, timestamp, section_idx in candidates:
            if not self._is_valid_quote(text):
                continue

            # Calculate importance score
            score = self._score_quote(text, timestamp)

            # Find surrounding context
            context_before, context_after = self._get_quote_context(transcript_text, text)

            quote = Quote(
                text=text.strip(),
                timestamp=max(0, timestamp),
                section_index=section_idx,
                importance_score=score,
                context_before=context_before,
                context_after=context_after,
            )
            scored_quotes.append(quote)

        # Remove duplicates (same or very similar text)
        unique_quotes = self._remove_duplicate_quotes(scored_quotes)

        # Sort by importance score
        unique_quotes.sort(key=lambda q: q.importance_score, reverse=True)

        # Return top quotes
        result = unique_quotes[: max(min_quotes, max_quotes)]
        logger.info(f"Extracted {len(result)} quotes (from {len(scored_quotes)} candidates)")

        return result

    def _extract_trigger_quotes(self, text: str) -> List[tuple]:
        """Extract quotes based on trigger words and phrases.

        Returns:
            List of (quote_text, timestamp, section_index) tuples
        """
        candidates = []

        # Split text into sentences
        sentences = re.split(r"[.!?]+", text)

        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence or len(sentence.split()) < self.MIN_QUOTE_LENGTH:
                continue

            # Check if sentence contains trigger words
            score = 0
            for pattern_list in self.QUOTE_TRIGGERS.values():
                for pattern in pattern_list:
                    if re.search(pattern, sentence, re.IGNORECASE):
                        score += 1

            if score > 0:
                # Use sentence start as rough timestamp (approximate)
                candidates.append((sentence, 0.0, None))

        return candidates

    def _extract_from_raw_transcript(
        self, raw_transcript: List[dict], sections: List[TranscriptSection]
    ) -> List[tuple]:
        """Extract quotes directly from raw transcript with precise timestamps.

        Args:
            raw_transcript: List of dicts with 'text' and 'start' keys
            sections: Transcript sections for section index mapping

        Returns:
            List of (quote_text, timestamp, section_index) tuples
        """
        candidates = []

        for entry in raw_transcript:
            text = entry.get("text", "").strip()
            timestamp = float(entry.get("start", 0))

            if not text or len(text.split()) < self.MIN_QUOTE_LENGTH:
                continue

            # Check trigger words
            score = 0
            for pattern_list in self.QUOTE_TRIGGERS.values():
                for pattern in pattern_list:
                    if re.search(pattern, text, re.IGNORECASE):
                        score += 1

            if score > 0:
                # Find which section this timestamp belongs to
                section_idx = self._find_section_for_timestamp(timestamp, sections)
                candidates.append((text, timestamp, section_idx))

        return candidates

    def _find_section_for_timestamp(self, timestamp: float, sections: List[TranscriptSection]) -> Optional[int]:
        """Find which section a timestamp belongs to.

        Args:
            timestamp: Time in seconds
            sections: List of transcript sections

        Returns:
            Index of the section, or None if not found
        """
        for i, section in enumerate(sections):
            if section.start_time <= timestamp < section.end_time:
                return i
        return None

    def _score_quote(self, text: str, timestamp: float) -> float:
        """Calculate importance score for a quote (0-1).

        Factors:
        - Contains numerical data (high value)
        - Contains conclusion/important phrases
        - Reasonable length
        - Earlier in video vs later (earlier slightly weighted)
        """
        score = 0.0

        # Statistical content (high value)
        if re.search(r"\d+\s*(%|percent|million|billion|thousand|x)", text, re.IGNORECASE):
            score += 0.3

        # Conclusion phrases (important)
        if re.search(r"\b(in conclusion|ultimately|therefore|as a result|in summary)\b", text, re.IGNORECASE):
            score += 0.25

        # Important adjectives
        if re.search(
            r"\b(crucial|critical|important|significant|major|fundamental|essential|key|vital|breakthrough|revolutionary)\b",
            text,
            re.IGNORECASE,
        ):
            score += 0.2

        # Quote verbs (indicates direct statement)
        if re.search(r"\b(said|stated|explained|argued|noted|suggests|indicates|demonstrates|proves)\b", text, re.IGNORECASE):
            score += 0.15

        # Length penalty (avoid very short or very long quotes)
        word_count = len(text.split())
        if self.MIN_QUOTE_LENGTH <= word_count <= 25:
            score += 0.1  # Ideal length
        elif word_count > self.MAX_QUOTE_LENGTH:
            score -= 0.1  # Too long

        # Timestamp scoring (early content in video is slightly more valuable)
        if timestamp < 300:  # First 5 minutes
            score += 0.05
        elif timestamp > 1800:  # Last 30 minutes
            score -= 0.05

        return min(1.0, max(0.0, score))  # Clamp to 0-1

    def _is_valid_quote(self, text: str) -> bool:
        """Check if text is valid quote material.

        Returns:
            True if text should be considered as a quote candidate
        """
        if not text or not text.strip():
            return False

        word_count = len(text.split())
        if word_count < self.MIN_QUOTE_LENGTH or word_count > self.MAX_QUOTE_LENGTH:
            return False

        # Exclude purely administrative text
        if re.match(r"^(thanks?|hello|thanks for|subscribe|click|like|follow)", text, re.IGNORECASE):
            return False

        # Exclude if mostly numbers/technical jargon with no meaning
        if re.match(r"^[\d\s.,;:—-]+$", text):
            return False

        return True

    def _get_quote_context(self, text: str, quote: str) -> tuple:
        """Get surrounding context for a quote.

        Returns:
            (context_before, context_after) - sentences surrounding the quote
        """
        # Find the quote in the text
        idx = text.find(quote)
        if idx == -1:
            return "", ""

        # Get context before
        before_text = text[:idx]
        sentences_before = re.split(r"[.!?]+", before_text)
        context_before = sentences_before[-2].strip() if len(sentences_before) >= 2 else ""

        # Get context after
        after_text = text[idx + len(quote) :]
        sentences_after = re.split(r"[.!?]+", after_text)
        context_after = sentences_after[1].strip() if len(sentences_after) >= 2 else ""

        # Limit to reasonable lengths
        if len(context_before) > 200:
            context_before = "..." + context_before[-180:]
        if len(context_after) > 200:
            context_after = context_after[:180] + "..."

        return context_before, context_after

    def _remove_duplicate_quotes(self, quotes: List[Quote]) -> List[Quote]:
        """Remove duplicate or near-duplicate quotes.

        Two quotes are considered duplicates if they share significant overlap.

        Args:
            quotes: List of Quote objects

        Returns:
            Filtered list with duplicates removed
        """
        if not quotes:
            return []

        unique = [quotes[0]]

        for quote in quotes[1:]:
            is_duplicate = False

            for existing in unique:
                # Check similarity (rough method: substring matching)
                if self._is_similar(existing.text, quote.text):
                    is_duplicate = True
                    break

            if not is_duplicate:
                unique.append(quote)

        return unique

    def _is_similar(self, text1: str, text2: str, threshold: float = 0.7) -> bool:
        """Check if two texts are similar enough to be considered duplicates.

        Uses simple word overlap heuristic.

        Args:
            text1: First text
            text2: Second text
            threshold: Minimum similarity ratio (0-1) to consider as duplicate

        Returns:
            True if texts are similar enough to be duplicates
        """
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())

        if not words1 or not words2:
            return False

        intersection = len(words1 & words2)
        union = len(words1 | words2)

        if union == 0:
            return False

        similarity = intersection / union
        return similarity >= threshold
