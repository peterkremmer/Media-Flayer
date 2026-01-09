"""Fabric pattern adapter for Media-Flayer.

This module provides integration with Fabric AI framework patterns,
allowing users to use crowdsourced Fabric patterns as an alternative
to the built-in prompt system.
"""

import json
from pathlib import Path
from typing import Optional, Dict, List
import re


class FabricPattern:
    """Represents a Fabric pattern with its sections."""

    def __init__(self, name: str, content: str, file_path: Path):
        self.name = name
        self.file_path = file_path
        self.raw_content = content

        # Parse pattern sections
        self.identity = self._extract_section("IDENTITY AND PURPOSE", content)
        self.steps = self._extract_section("STEPS", content)
        self.output_instructions = self._extract_section("OUTPUT INSTRUCTIONS", content)
        self.input_section = self._extract_section("INPUT", content)

        # Store full prompt (everything except INPUT section)
        self.prompt_template = self._build_prompt_template()

    def _extract_section(self, section_name: str, content: str) -> str:
        """Extract a section from the Fabric pattern markdown."""
        # Match section header (# SECTION or ## SECTION)
        pattern = rf"#+\s*{re.escape(section_name)}\s*\n+(.*?)(?=\n#+\s+[A-Z]|\Z)"
        match = re.search(pattern, content, re.DOTALL | re.IGNORECASE)

        if match:
            return match.group(1).strip()
        return ""

    def _build_prompt_template(self) -> str:
        """Build the full prompt template from all sections except INPUT."""
        parts = []

        if self.identity:
            parts.append(f"# IDENTITY AND PURPOSE\n\n{self.identity}")

        if self.steps:
            parts.append(f"# STEPS\n\n{self.steps}")

        if self.output_instructions:
            parts.append(f"# OUTPUT INSTRUCTIONS\n\n{self.output_instructions}")

        return "\n\n".join(parts)

    def format_prompt(self, input_text: str, **kwargs) -> str:
        """
        Format the pattern with input text and optional variables.

        Args:
            input_text: The main input content
            **kwargs: Additional variables to substitute in the prompt

        Returns:
            Formatted prompt ready for LLM
        """
        prompt = self.prompt_template

        # Add input section
        if self.input_section:
            prompt += f"\n\n# INPUT\n\n{input_text}"
        else:
            # If no INPUT section defined, just append the input
            prompt += f"\n\n{input_text}"

        # Substitute any variables in the prompt
        for key, value in kwargs.items():
            placeholder = "{" + key + "}"
            prompt = prompt.replace(placeholder, str(value))

        return prompt

    def __repr__(self) -> str:
        return f"FabricPattern(name='{self.name}')"


class FabricPatternAdapter:
    """Adapter for loading and using Fabric patterns in Media-Flayer."""

    def __init__(self, patterns_dir: Optional[Path] = None):
        """
        Initialize the Fabric pattern adapter.

        Args:
            patterns_dir: Path to Fabric patterns directory.
                         Defaults to ./fabric_patterns
        """
        if patterns_dir is None:
            patterns_dir = Path("fabric_patterns")

        self.patterns_dir = Path(patterns_dir)
        self.patterns: Dict[str, FabricPattern] = {}
        self.pattern_mapping: Dict[str, str] = {}

        # Load patterns if directory exists
        if self.patterns_dir.exists():
            self._load_patterns()
            self._load_mapping()

    def _load_patterns(self):
        """Scan patterns directory and load all patterns."""
        if not self.patterns_dir.exists():
            return

        # Fabric patterns are typically in subdirectories
        # Structure: patterns_dir/pattern_name/system.md
        for pattern_dir in self.patterns_dir.iterdir():
            if not pattern_dir.is_dir():
                continue

            # Look for system.md or pattern.md
            pattern_file = pattern_dir / "system.md"
            if not pattern_file.exists():
                pattern_file = pattern_dir / "pattern.md"

            if not pattern_file.exists():
                # Try direct .md files in patterns_dir
                continue

            try:
                content = pattern_file.read_text(encoding="utf-8")
                pattern = FabricPattern(
                    name=pattern_dir.name,
                    content=content,
                    file_path=pattern_file
                )
                self.patterns[pattern_dir.name] = pattern
            except Exception as e:
                print(f"Warning: Failed to load pattern {pattern_dir.name}: {e}")

    def _load_mapping(self):
        """Load pattern mapping configuration."""
        mapping_file = self.patterns_dir / "mapping.json"

        if mapping_file.exists():
            try:
                with open(mapping_file, "r", encoding="utf-8") as f:
                    self.pattern_mapping = json.load(f)
            except Exception as e:
                print(f"Warning: Failed to load pattern mapping: {e}")
        else:
            # Create default mapping
            self._create_default_mapping()

    def _create_default_mapping(self):
        """Create default mapping from Media-Flayer prompts to Fabric patterns."""
        self.pattern_mapping = {
            # Summarization patterns
            "summary_brief": "summarize",
            "summary_standard": "summarize",
            "summary_detailed": "extract_wisdom",

            # Article generation
            "article": "write_essay",
            "article_section_aware": "write_essay",

            # Transcript grouping
            "transcript_grouping": "create_summary",

            # Vision/screenshot analysis
            "vision_default": "analyze_screenshot",
            "vision_code": "explain_code",
            "vision_presentation": "extract_wisdom",

            # Key moments
            "key_moments": "extract_wisdom",
        }

    def _save_mapping(self):
        """Save pattern mapping to file."""
        mapping_file = self.patterns_dir / "mapping.json"

        try:
            self.patterns_dir.mkdir(parents=True, exist_ok=True)
            with open(mapping_file, "w", encoding="utf-8") as f:
                json.dump(self.pattern_mapping, f, indent=2)
        except Exception as e:
            print(f"Warning: Failed to save pattern mapping: {e}")

    def get_pattern(self, pattern_name: str) -> Optional[FabricPattern]:
        """Get a pattern by name."""
        return self.patterns.get(pattern_name)

    def get_mapped_pattern(self, media_flayer_prompt_type: str) -> Optional[FabricPattern]:
        """
        Get a Fabric pattern mapped to a Media-Flayer prompt type.

        Args:
            media_flayer_prompt_type: Type like 'summary_brief', 'article', etc.

        Returns:
            FabricPattern if mapping exists and pattern is available, None otherwise
        """
        fabric_pattern_name = self.pattern_mapping.get(media_flayer_prompt_type)

        if fabric_pattern_name:
            return self.get_pattern(fabric_pattern_name)

        return None

    def get_prompt(
        self,
        prompt_type: str,
        input_text: str,
        **kwargs
    ) -> Optional[str]:
        """
        Get a formatted prompt using Fabric patterns.

        Args:
            prompt_type: Media-Flayer prompt type (e.g., 'summary_brief')
            input_text: The input content (transcript, etc.)
            **kwargs: Additional variables for the pattern

        Returns:
            Formatted prompt string, or None if pattern not found
        """
        pattern = self.get_mapped_pattern(prompt_type)

        if pattern:
            return pattern.format_prompt(input_text, **kwargs)

        return None

    def list_patterns(self) -> List[str]:
        """List all available pattern names."""
        return list(self.patterns.keys())

    def set_mapping(self, media_flayer_type: str, fabric_pattern: str):
        """
        Set or update a mapping between Media-Flayer prompt type and Fabric pattern.

        Args:
            media_flayer_type: Media-Flayer prompt type
            fabric_pattern: Fabric pattern name
        """
        self.pattern_mapping[media_flayer_type] = fabric_pattern
        self._save_mapping()

    def get_mapping(self, media_flayer_type: str) -> Optional[str]:
        """Get the Fabric pattern mapped to a Media-Flayer type."""
        return self.pattern_mapping.get(media_flayer_type)

    def is_available(self) -> bool:
        """Check if Fabric patterns are available."""
        return len(self.patterns) > 0

    def get_pattern_info(self, pattern_name: str) -> Optional[Dict[str, str]]:
        """
        Get information about a pattern.

        Returns:
            Dict with 'name', 'identity', 'file_path' keys
        """
        pattern = self.get_pattern(pattern_name)

        if pattern:
            return {
                "name": pattern.name,
                "identity": pattern.identity[:200] + "..." if len(pattern.identity) > 200 else pattern.identity,
                "file_path": str(pattern.file_path),
            }

        return None

    @staticmethod
    def create_default_patterns_dir(patterns_dir: Optional[Path] = None):
        """
        Create default Fabric patterns directory structure with example patterns.

        Args:
            patterns_dir: Path to create patterns directory. Defaults to ./fabric_patterns
        """
        if patterns_dir is None:
            patterns_dir = Path("fabric_patterns")

        patterns_dir = Path(patterns_dir)
        patterns_dir.mkdir(parents=True, exist_ok=True)

        # Create README
        readme_content = """# Fabric Patterns for Media-Flayer

This directory contains Fabric AI framework patterns for use with Media-Flayer.

## Structure

Each pattern should be in its own subdirectory with a `system.md` file:

```
fabric_patterns/
├── summarize/
│   └── system.md
├── extract_wisdom/
│   └── system.md
└── mapping.json
```

## Pattern Format

Fabric patterns use Markdown with specific sections:

```markdown
# IDENTITY AND PURPOSE

You are an expert at summarizing video content...

# STEPS

- Read the entire transcript
- Identify key themes
- Extract main points
...

# OUTPUT INSTRUCTIONS

- Output in JSON format
- Include summary, key_points, and topics
...

# INPUT

INPUT:
```

## Using Your Own Patterns

1. Clone patterns from the official Fabric repository:
   ```
   git clone https://github.com/danielmiessler/fabric.git
   ```

2. Copy the patterns you want to use into this directory:
   ```
   cp -r fabric/patterns/summarize fabric_patterns/
   ```

3. Update `mapping.json` to map Media-Flayer prompt types to your patterns

4. Enable "Use Fabric Patterns" in Settings > AI Prompts

## Pattern Mapping

The `mapping.json` file maps Media-Flayer prompt types to Fabric patterns:

```json
{
  "summary_brief": "summarize",
  "summary_standard": "summarize",
  "summary_detailed": "extract_wisdom",
  "article": "write_essay"
}
```

You can customize these mappings in the Settings dialog.
"""

        (patterns_dir / "README.md").write_text(readme_content, encoding="utf-8")

        # Create example summarize pattern
        summarize_dir = patterns_dir / "summarize"
        summarize_dir.mkdir(exist_ok=True)

        summarize_pattern = """# IDENTITY AND PURPOSE

You are an expert at summarizing video transcripts. You extract the main ideas, key points, and essential information from lengthy content.

# STEPS

- Read the entire transcript carefully
- Identify the main topic and purpose of the video
- Extract 8-15 key points that capture the essential information
- Identify 3-7 main topics or themes discussed
- Create a comprehensive summary that gives a clear overview

# OUTPUT INSTRUCTIONS

- Output in JSON format with the following structure:
- summary: A comprehensive summary in 4-6 sentences
- key_points: An array of 8-15 key points, each as a complete thought
- topics: An array of 3-7 main topics discussed

Example:
{
  "summary": "This video explains...",
  "key_points": [
    "The first key point is...",
    "The second key point discusses..."
  ],
  "topics": ["AI", "Machine Learning", "Neural Networks"]
}

# INPUT

INPUT:
"""

        (summarize_dir / "system.md").write_text(summarize_pattern, encoding="utf-8")

        print(f"Created default Fabric patterns directory at: {patterns_dir}")
        print("You can add more patterns from https://github.com/danielmiessler/fabric")
