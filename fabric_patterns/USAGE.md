# Using Fabric AI Patterns with Media-Flayer

Media-Flayer supports optional integration with [Fabric AI patterns](https://github.com/danielmiessler/fabric) as an alternative to the built-in prompts.

## What is Fabric?

Fabric is an open-source framework providing crowdsourced AI prompt patterns for various tasks. It has a large community contributing patterns for summarization, content analysis, and more.

## Quick Start

### 1. Enable Fabric Patterns

1. Open Media-Flayer
2. Go to **Settings > AI Prompts**
3. Scroll to the **Fabric AI Patterns** section
4. Check "Enable Fabric AI patterns"

### 2. Initialize Default Patterns

Click the **Initialize** button to create a basic patterns directory with example patterns.

### 3. Add Official Fabric Patterns (Optional)

To use the official Fabric pattern library:

```bash
# Clone the official Fabric repository
git clone https://github.com/danielmiessler/fabric.git

# Copy patterns you want to use
cp -r fabric/patterns/summarize fabric_patterns/
cp -r fabric/patterns/extract_wisdom fabric_patterns/
cp -r fabric/patterns/write_essay fabric_patterns/
```

### 4. Select Which Prompts Use Fabric

In the Fabric settings section, check which prompt types should use Fabric patterns:

- **Summarization** - Use Fabric for video summaries
- **Article generation** - Use Fabric for creating articles
- **Transcript grouping** - Use Fabric for organizing transcripts
- **Vision/Screenshot analysis** - Use Fabric for analyzing images
- **Key moments detection** - Use Fabric for finding important moments

Unchecked options will continue using Media-Flayer's built-in prompts.

## Pattern Structure

Each Fabric pattern is a directory containing a `system.md` file:

```
fabric_patterns/
├── summarize/
│   └── system.md
├── extract_wisdom/
│   └── system.md
└── mapping.json
```

### Pattern Format

Patterns use Markdown with specific sections:

```markdown
# IDENTITY AND PURPOSE

You are an expert at summarizing content...

# STEPS

- Read the entire input
- Identify key themes
- Extract main points

# OUTPUT INSTRUCTIONS

- Output in JSON format
- Include specific fields
- Be concise

# INPUT

INPUT:
```

## Pattern Mapping

The `mapping.json` file maps Media-Flayer prompt types to Fabric patterns:

```json
{
  "summary_brief": "summarize",
  "summary_standard": "summarize",
  "summary_detailed": "extract_wisdom",
  "article": "write_essay",
  "article_section_aware": "write_essay",
  "transcript_grouping": "create_summary",
  "vision_default": "analyze_screenshot",
  "vision_code": "explain_code",
  "vision_presentation": "extract_wisdom",
  "key_moments": "extract_wisdom"
}
```

You can edit this mapping to use different patterns for different tasks.

## Creating Custom Patterns

You can create your own patterns:

1. Create a new directory in `fabric_patterns/`
2. Add a `system.md` file with the pattern structure
3. Update `mapping.json` to use your pattern

Example custom pattern for technical videos:

```markdown
# IDENTITY AND PURPOSE

You are an expert at analyzing technical video content, with deep knowledge of software development, architecture, and engineering practices.

# STEPS

- Identify the primary technology or framework discussed
- Extract code examples and technical concepts
- Note any best practices or anti-patterns mentioned
- Summarize practical applications

# OUTPUT INSTRUCTIONS

- Output in JSON with: summary, technical_concepts, code_examples, best_practices
- Be specific about technologies and versions
- Include relevant warnings or caveats

# INPUT

INPUT:
```

## Recommended Patterns

From the official Fabric repository, these patterns work well with Media-Flayer:

- **summarize** - General purpose summarization
- **extract_wisdom** - Deep analysis extracting insights
- **write_essay** - Transform content into articles
- **extract_article_wisdom** - Analyze existing articles
- **create_summary** - Create structured summaries
- **analyze_claims** - Fact-check and verify claims
- **explain_code** - Analyze code screenshots
- **extract_insights** - Pull out key insights

## Troubleshooting

### No patterns found

- Make sure you clicked "Initialize" or added patterns manually
- Check that pattern directories contain `system.md` files
- Verify the patterns directory path in settings

### Fabric not working

- Ensure "Enable Fabric AI patterns" is checked
- Check that specific prompt types are enabled (checkboxes)
- Look at logs for pattern loading errors

### Pattern not being used

- Verify the pattern name in `mapping.json` matches the directory name
- Check that the prompt type checkbox is enabled
- The built-in prompts are used as fallback if Fabric fails

## Advanced: Hybrid Approach

You can use Fabric for some prompts and built-in for others:

- Enable Fabric patterns globally
- Check only the prompt types you want to use Fabric for
- Other prompts will continue using built-in prompts

This lets you experiment with Fabric patterns gradually while keeping working prompts unchanged.

## Resources

- [Fabric GitHub Repository](https://github.com/danielmiessler/fabric)
- [Fabric Pattern Library](https://github.com/danielmiessler/fabric/tree/main/patterns)
- [Fabric Documentation](https://github.com/danielmiessler/fabric#readme)
- [Creating Fabric Patterns Guide](https://github.com/danielmiessler/fabric/blob/main/CONTRIBUTING.md)

## Support

If you encounter issues with Fabric integration:

1. Check the pattern format matches the expected structure
2. Review application logs for pattern loading errors
3. Test with built-in prompts to isolate the issue
4. Report bugs on the Media-Flayer GitHub repository
