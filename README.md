# Media-Flayer

AI-powered YouTube video summarization and article generation tool with screenshot analysis.

## Features

- **YouTube transcript extraction** - Automatically extract and process video transcripts
- **AI-generated summaries** - Comprehensive video summaries with key points
- **Automatic article generation** - Transform videos into professional news-style articles
- **Screenshot capture with quality filtering** - Intelligent screenshot extraction that rejects low-quality frames
- **Vision-based image analysis** - AI-powered analysis of screenshots
- **Multiple export formats** - Markdown, PDF, and Obsidian vault integration
- **Fabric AI pattern integration** - Optional integration with Fabric community prompts
- **Cross-platform support** - Windows, macOS (including M-series), and Linux

## Requirements

### System Requirements

- **Python 3.11 or higher**
- **FFmpeg** (for screenshot extraction)
- **Ollama** (for local LLM inference)

### Platform-Specific

#### Windows
- Windows 10/11
- Install Python: `winget install Python.Python.3.11`
- Install FFmpeg: `winget install Gyan.FFmpeg`
- Install Ollama: `winget install Ollama.Ollama`

#### macOS (including M-series)
- macOS 11 or higher
- Homebrew recommended for dependencies
- Install Python: `brew install python@3.11`
- Install FFmpeg: `brew install ffmpeg`
- Install Ollama: `brew install ollama`

#### Linux
- Ubuntu 20.04+ / Debian 11+ recommended
- Install Python 3.11+ via package manager
- Install FFmpeg: `sudo apt-get install ffmpeg`
- Install Ollama: [https://ollama.com/download](https://ollama.com/download)

## Installation

### Windows
```batch
setup.bat
```

### macOS / Linux
```bash
chmod +x setup.sh run.sh
./setup.sh
```

The setup script will:
1. Check system requirements (Python, FFmpeg, Ollama)
2. Create a Python virtual environment
3. Install all dependencies
4. Create configuration file from template

## Configuration

After setup, the configuration file is located at `config/settings.json`. You can customize:

- **LLM Provider** - Choose between Ollama (local) or AnythingLLM
- **Model Selection** - Text and vision models to use
- **Processing Options** - Detail level, screenshot count, quality filtering
- **Export Settings** - Obsidian vault path, default format
- **Fabric Integration** - Enable/disable Fabric AI patterns

Example configuration:
```json
{
  "llm": {
    "provider": "ollama",
    "ollama": {
      "base_url": "http://localhost:11434",
      "text_model": "llama3.1:8b",
      "vision_model": "minicpm-v"
    }
  },
  "processing": {
    "detail_level": "standard",
    "screenshot_count": 5,
    "enable_quality_filter": true
  }
}
```

## Running the Application

### Windows
```batch
run.bat
```

### macOS / Linux
```bash
./run.sh
```

### Cross-platform (Python)
```bash
python launch.py
```

### Verbose Logging
Enable detailed debug logging for troubleshooting:
```bash
# Windows
run.bat --verbose

# Mac/Linux
./run.sh --verbose

# Python launcher
python launch.py --verbose
```

## Usage

1. **Start Ollama server**:
   ```bash
   ollama serve
   ```

2. **Pull required models**:
   ```bash
   ollama pull llama3.1:8b
   ollama pull minicpm-v
   ```

3. **Launch Media-Flayer**

4. **Process a video**:
   - Paste a YouTube URL into the input field
   - Configure processing options (optional)
   - Click "Process Video"
   - Wait for processing to complete
   - View results and export

## Features in Detail

### Screenshot Quality Filtering

Media-Flayer automatically rejects low-quality screenshots to ensure only meaningful images are captured:

- **All-white frames** - Detects overexposed or blank frames
- **All-black frames** - Detects underexposed or transition frames
- **Low-contrast images** - Detects blurry or unclear screenshots
- **Adaptive retry** - Tries multiple timestamps around target moment to find quality frame

When quality filtering is enabled, the system will attempt multiple frame captures at slight offsets (±0.5s, ±1s, etc.) until a quality screenshot is found.

### Article Generation

Transform video content into professional news-style articles:

- **Timestamped inline images** - Screenshots embedded at relevant sections with clickable timestamp links
- **Section-aware generation** - Articles follow the logical flow of the video
- **Source attribution** - Proper citation with creator info and video URL
- **Professional tone** - Journalistic writing style similar to Ars Technica or The Verge
- **Summary and key points** - Displayed before the article for quick reference

### Export Formats

#### Markdown
- Clean markdown format with inline images
- Timestamped links to video moments
- Suitable for documentation and note-taking

#### PDF
- Formatted article with embedded screenshots
- Professional layout
- Ready for printing or sharing

#### Obsidian
- Direct export to Obsidian vault
- YAML frontmatter with metadata
- Auto-linked images in vault screenshots folder
- Preserves all timestamps and formatting

### Fabric AI Integration

Optionally use community-curated prompt patterns from the [Fabric AI project](https://github.com/danielmiessler/fabric):

1. Clone the Fabric repository:
   ```bash
   git clone https://github.com/danielmiessler/fabric.git
   ```

2. Copy patterns you want to use:
   ```bash
   cp -r fabric/patterns/summarize fabric_patterns/
   cp -r fabric/patterns/extract_wisdom fabric_patterns/
   ```

3. Enable in Settings → Fabric Patterns tab

## Documentation

For detailed documentation, see the [`docs/`](docs/) folder:
- **[Features](docs/features/)** - Feature guides (OneNote export, configuration, logging)
- **[Implementation](docs/implementation/)** - Technical implementation details
- **[Podcast Support](docs/podcast/)** - Future podcast support roadmap

## Development

### Project Structure
```
Media-Flayer/
├── src/              # Source code
│   ├── core/         # Core processing logic
│   ├── gui/          # PySide6 GUI components
│   ├── llm/          # LLM client integrations
│   └── utils/        # Utility modules
├── config/           # Configuration files
├── tests/            # Test suite
├── scripts/          # Utility scripts
├── docs/             # Documentation (see README in docs/)
├── fabric_patterns/  # Fabric AI patterns (optional)
└── data/             # Runtime data (excluded from git)
```

### Running Tests
```bash
# Activate virtual environment first
source venv/bin/activate  # Mac/Linux
# or
call venv\Scripts\activate.bat  # Windows

# Run tests
pytest tests/
```

### Code Style
- Follow PEP 8 conventions
- Use type hints where appropriate
- Add docstrings to public functions and classes
- Keep functions focused and modular

## Known Issues & Troubleshooting

### macOS M-series

**FFmpeg Hardware Acceleration**
FFmpeg on Apple Silicon supports VideoToolbox for hardware acceleration:
```bash
# Verify VideoToolbox support
ffmpeg -hwaccels

# Should show: videotoolbox
```

**Qt Permissions**
On first run, macOS may request permissions:
- **Screen Recording** - Required for screenshot features
- **Accessibility** - Required for GUI features

Grant these in: System Preferences → Security & Privacy → Privacy

**Rosetta 2**
Most dependencies have native ARM64 support. If you encounter issues:
```bash
# Check if running under Rosetta
sysctl -in sysctl.proc_translated

# If needed, install Rosetta
softwareupdate --install-rosetta
```

### Windows

**Windows Defender**
Windows Defender may flag `yt-dlp` as potentially unwanted software. This is a false positive. You may need to:
1. Allow the application in Windows Defender
2. Add an exclusion for the Media-Flayer directory

**Antivirus Software**
Some antivirus software may block FFmpeg or yt-dlp. Add exclusions if needed.

### Linux

**Missing Dependencies**
If you encounter errors about missing libraries:
```bash
# Ubuntu/Debian
sudo apt-get install python3-dev ffmpeg

# Fedora
sudo dnf install python3-devel ffmpeg
```

### General Issues

**"Ollama not available"**
Ensure Ollama is running:
```bash
ollama serve
```

**"No models found"**
Pull the required models:
```bash
ollama pull llama3.1:8b
ollama pull minicpm-v
```

**Slow processing**
- Use smaller models for faster processing
- Reduce screenshot count in settings
- Disable vision analysis if not needed

**Verbose logging**
For detailed troubleshooting information, run with `--verbose` flag to enable DEBUG-level logging.

## Contributing

Contributions are welcome! To contribute:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes
4. Run tests (`pytest tests/`)
5. Commit your changes (`git commit -m 'Add amazing feature'`)
6. Push to the branch (`git push origin feature/amazing-feature`)
7. Open a Pull Request

See [CONTRIBUTING.md](CONTRIBUTING.md) for detailed guidelines.

## License

[To be determined - Choose an appropriate open-source license]

Options:
- **MIT License** - Most permissive, allows commercial use
- **Apache 2.0** - Patent protection, permissive
- **GPL v3** - Copyleft, requires derivative works to be open source

## Changelog

### Latest Updates (January 2025)

#### New Features
- **Screenshot quality filtering** - Automatically reject low-quality frames (all-white, all-black, blurry)
- **Dynamic screenshot count** - User-configurable screenshot quantity (1-20 per video)
- **Inline timestamped images** - Screenshots embedded in articles with clickable video timestamp links
- **YouTube description and comments** - Capture video description and top comments (prioritizes OP/pinned)
- **Summary with key points** - Display AI-generated summary and key points before article
- **Fabric AI pattern support** - Optional integration with Fabric community prompts
- **Cross-platform launcher scripts** - Unified setup/run experience on Windows, Mac, and Linux

#### Improvements
- Refactored export functionality into modular components
- Enhanced logging with verbose mode support
- Improved processor architecture for better maintainability
- Better error handling and user feedback

### Version History
See commit history for detailed changes.

## Credits

Built with these excellent open-source projects:

- **PySide6** - Qt for Python GUI framework
- **yt-dlp** - YouTube download and metadata extraction
- **Ollama** - Local LLM inference
- **FFmpeg** - Video processing and screenshot extraction
- **youtube-transcript-api** - YouTube transcript extraction
- **Pillow** - Image processing
- **ReportLab** - PDF generation
- **Fabric AI** - Community prompt patterns (optional)

## Support

For issues, questions, and feature requests:
- **GitHub Issues**: [Create an issue](https://github.com/YOUR_USERNAME/Media-Flayer/issues)
- **Documentation**: See [`docs/`](docs/) folder for detailed guides and technical documentation
- **Verbose Logging**: Run with `--verbose` flag for detailed troubleshooting info

---

**Note**: Media-Flayer is designed for personal use and educational purposes. Respect YouTube's Terms of Service and copyright laws when processing videos.
