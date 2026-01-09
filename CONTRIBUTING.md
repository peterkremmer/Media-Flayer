# Contributing to Media-Flayer

Thank you for your interest in contributing to Media-Flayer! This document provides guidelines for contributing to the project.

## Code of Conduct

Be respectful, inclusive, and constructive in all interactions. We aim to maintain a welcoming environment for all contributors.

## How to Contribute

### Reporting Bugs

1. **Check existing issues** - Search the issue tracker to see if the bug has already been reported
2. **Create a detailed report** - Use the bug report template and include:
   - Clear description of the issue
   - Steps to reproduce
   - Expected vs actual behavior
   - Environment details (OS, Python version, etc.)
   - Relevant logs (use `--verbose` flag for detailed logs)

### Suggesting Features

1. **Check existing feature requests** - See if someone has already suggested it
2. **Create a feature request** - Use the feature request template and include:
   - Clear description of the feature
   - Use case and benefits
   - Possible implementation approach (optional)

### Submitting Code Changes

#### Setup Development Environment

1. Fork the repository
2. Clone your fork:
   ```bash
   git clone https://github.com/YOUR_USERNAME/Media-Flayer.git
   cd Media-Flayer
   ```

3. Set up the development environment:
   ```bash
   # Windows
   setup.bat

   # Mac/Linux
   ./setup.sh
   ```

4. Create a feature branch:
   ```bash
   git checkout -b feature/your-feature-name
   ```

#### Code Style

- **Follow PEP 8** - Use consistent Python code style
- **Use type hints** - Add type annotations to function signatures
- **Write docstrings** - Document public functions, classes, and modules
- **Keep functions focused** - Single responsibility principle
- **Use descriptive names** - Clear variable and function names

Example:
```python
def extract_video_metadata(url: str, cookies_file: Optional[str] = None) -> dict:
    """Extract metadata from a YouTube video.

    Args:
        url: YouTube video URL
        cookies_file: Path to cookies file for authenticated requests

    Returns:
        Dictionary containing video metadata

    Raises:
        ValueError: If URL is invalid or video is unavailable
    """
    # Implementation here
```

#### Testing

1. **Write tests** for new features or bug fixes
2. **Run existing tests** to ensure no regressions:
   ```bash
   pytest tests/
   ```

3. **Test on your platform** - Windows, Mac, or Linux
4. **Test with verbose logging** to catch potential issues:
   ```bash
   python launch.py --verbose
   ```

#### Commit Messages

Use clear, descriptive commit messages:

```
Add screenshot quality filtering

- Implement is_white_frame() method
- Implement is_low_contrast() method
- Update worker to use quality filtering
- Add tests for image quality detection
```

Format:
- First line: Brief summary (50 chars or less)
- Blank line
- Detailed description (if needed)
- Reference issue numbers (#123)

#### Pull Request Process

1. **Update tests** - Add/update tests for your changes
2. **Run tests** - Ensure all tests pass
3. **Update documentation** - Update README or docs if needed
4. **Create pull request** with:
   - Clear title and description
   - Reference to related issues
   - Screenshots (if UI changes)
   - Testing details

5. **Respond to feedback** - Address review comments
6. **Keep PR focused** - One feature/fix per PR

## Development Guidelines

### Project Structure

```
src/
├── core/          # Core processing logic
│   ├── worker.py      # Video processing pipeline
│   ├── queue.py       # Queue management
│   ├── transcript.py  # Transcript extraction
│   ├── screenshot.py  # Screenshot capture
│   └── ...
├── gui/           # GUI components
│   ├── main_window.py
│   ├── settings_dialog.py
│   └── ...
├── llm/           # LLM integrations
│   ├── ollama_client.py
│   ├── fabric_client.py
│   └── ...
└── utils/         # Utility modules
```

### Adding New Features

1. **Plan the implementation** - Consider architecture and dependencies
2. **Create modular code** - Keep components loosely coupled
3. **Add configuration options** - Make features configurable via settings
4. **Document thoroughly** - Update README and add docstrings
5. **Test across platforms** - Ensure cross-platform compatibility

### Cross-Platform Considerations

When adding features:
- **Test on multiple platforms** if possible
- **Use pathlib** for file paths (not os.path)
- **Avoid platform-specific code** unless necessary
- **Use platform markers** in requirements.txt for platform-specific dependencies

Example:
```python
from pathlib import Path

# Good - cross-platform
config_path = Path("config") / "settings.json"

# Avoid - platform-specific
config_path = "config\\settings.json"  # Windows only
```

### Performance Considerations

- **Profile before optimizing** - Don't optimize prematurely
- **Test with real videos** - Use actual YouTube videos for testing
- **Consider memory usage** - Handle large videos efficiently
- **Add progress indicators** - Long operations should show progress

## Getting Help

- **Documentation** - Check `docs/` folder and README
- **Existing Issues** - Search for similar issues
- **Verbose Logging** - Run with `--verbose` for debug info
- **Ask Questions** - Open a discussion or issue

## Recognition

Contributors will be recognized in:
- GitHub contributors list
- Future release notes
- Project documentation

Thank you for contributing to Media-Flayer!
