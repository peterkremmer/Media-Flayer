# Fabric Patterns for Media-Flayer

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
