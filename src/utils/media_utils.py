"""Utilities for media file detection and handling."""

from pathlib import Path
from typing import Optional, Tuple
from core.models import MediaType, SourceType
import hashlib


AUDIO_EXTENSIONS = {
    '.mp3', '.wav', '.m4a', '.flac', '.aac', '.wma', '.ogg', '.opus'
}

AUDIO_MIME_TYPES = {
    'audio/mpeg', 'audio/wav', 'audio/mp4', 'audio/flac',
    'audio/aac', 'audio/x-wav', 'audio/x-m4a', 'audio/ogg',
    'audio/opus', 'audio/webm'
}


def is_audio_file(file_path: Path) -> bool:
    """Check if a file is an audio file based on extension.
    
    Args:
        file_path: Path to the file
        
    Returns:
        True if file is an audio file, False otherwise
    """
    return file_path.suffix.lower() in AUDIO_EXTENSIONS


def get_audio_duration(file_path: Path) -> int:
    """Get duration of audio file in seconds.
    
    Uses ffprobe if available, else attempts basic calculation.
    Falls back to 0 if unable to determine.
    
    Args:
        file_path: Path to audio file
        
    Returns:
        Duration in seconds
    """
    try:
        import subprocess
        import json
        
        result = subprocess.run(
            ['ffprobe', '-v', 'error', '-show_entries',
             'format=duration', '-of',
             'default=noprint_wrappers=1:nokey=1:novalue=1',
             str(file_path)],
            capture_output=True,
            text=True,
            timeout=10
        )
        
        if result.returncode == 0 and result.stdout.strip():
            return int(float(result.stdout.strip()))
    except (FileNotFoundError, subprocess.TimeoutExpired, ValueError):
        pass
    
    return 0


def generate_audio_id(file_path: Path) -> str:
    """Generate a unique ID for audio file.
    
    Uses filename hash to create consistent ID across sessions.
    
    Args:
        file_path: Path to audio file
        
    Returns:
        Unique audio file ID
    """
    # Use filename and size for consistent ID
    name_hash = hashlib.md5(
        f"{file_path.name}_{file_path.stat().st_size}".encode()
    ).hexdigest()[:8]
    
    return f"audio_{name_hash}"


def get_media_type(file_path: Path) -> MediaType:
    """Detect media type from file.
    
    Args:
        file_path: Path to file
        
    Returns:
        MediaType enum value
    """
    if is_audio_file(file_path):
        return MediaType.AUDIO
    return MediaType.UNKNOWN


def detect_audio_source(input_str: str) -> Optional[Tuple[SourceType, str]]:
    """Detect if input is a file path or URL.
    
    Args:
        input_str: Input string (file path or URL)
        
    Returns:
        Tuple of (SourceType, normalized_path) or None if invalid
    """
    # Check if it's a file path
    try:
        file_path = Path(input_str)
        if file_path.exists() and is_audio_file(file_path):
            return (SourceType.LOCAL, str(file_path.resolve()))
    except (OSError, ValueError):
        pass
    
    # Could check for URL patterns here if needed
    return None
