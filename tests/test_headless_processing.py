"""Headless processing test: run ProcessingWorker.run() with mocks to validate pipeline."""
import tempfile
import sys
from pathlib import Path
import json
from types import SimpleNamespace

# Ensure src is importable
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from core.processor import ProcessingWorker, QueueItem
from llm.base import LLMResponse

# Create a mock LLM client
class MockLLMClient:
    def __init__(self):
        self.model = "mock"
    def chat(self, prompt: str, system_prompt: str = None, format_json: bool = False):
        # Simple routing based on system_prompt keywords
        if system_prompt and "transcript_grouping" in system_prompt.lower():
            # return 3 simple sections
            data = [
                {"start_time": 0, "end_time": 60, "title": "Intro", "key_point": "Intro point"},
                {"start_time": 60, "end_time": 120, "title": "Middle", "key_point": "Middle point"},
                {"start_time": 120, "end_time": 180, "title": "Conclusion", "key_point": "Conclusion point"},
            ]
            return SimpleNamespace(content=json.dumps(data), error=None, raw_response=None, success=True)
        if system_prompt and "key moments" in system_prompt.lower():
            # return empty list
            return SimpleNamespace(content=json.dumps([]), error=None, raw_response=None, success=True)
        # Default: summary
        result = {"summary": "This is a brief summary.", "key_points": ["one","two"], "topics": ["topic1"]}
        return SimpleNamespace(content=json.dumps(result), error=None, raw_response=None, success=True)
    def chat_with_image(self, prompt: str, image_path: str, system_prompt: str = None):
        return SimpleNamespace(content="OK", error=None, raw_response=None, success=True)
    def is_available(self):
        return True
    def list_models(self):
        return ["mock"]

# Mock TranscriptExtractor to avoid network
from core import transcript
import core.processor as proc
class DummyTranscript:
    @staticmethod
    def get_video_metadata(url, cookies_from_browser=None, cookies_file=None):
        return {"title": "Test Video", "channel": "Test Channel", "duration": 180, "url": url}
    @staticmethod
    def get_transcript(video_id):
        # Return raw transcript (segments) and cleaned text
        raw = [
            {"start": 0, "duration": 30, "text": "Hello world this is a test."},
            {"start": 30, "duration": 30, "text": "More content here."},
            {"start": 60, "duration": 120, "text": "Conclusion and sign-off."},
        ]
        clean = " ".join([s["text"] for s in raw])
        return raw, clean
    @staticmethod
    def get_transcript_context(raw_transcript, timestamp, window=15):
        return "Context around timestamp"

transcript.TranscriptExtractor = DummyTranscript
# Ensure processor uses our dummy classes rather than the real ones
proc.TranscriptExtractor = DummyTranscript

# Mock ScreenshotExtractor to do nothing
from core import screenshot
class DummyScreenshot:
    def __init__(self):
        self.ffmpeg_available = False
        self.ytdlp_available = False
    @property
    def is_available(self):
        return False
    def download_thumbnail(self, url, dest):
        return None

screenshot.ScreenshotExtractor = DummyScreenshot
proc.ScreenshotExtractor = DummyScreenshot

# Run ProcessingWorker.run() in summary mode
def test_headless_run():
    tmp = Path(tempfile.mkdtemp())
    queue_item = QueueItem(url="https://www.youtube.com/watch?v=TEST", video_id="TEST")
    llm = MockLLMClient()
    prompts = {"summary": {"standard": "Summarize this."}, "transcript_grouping": "TRANSCRIPT_GROUPING_PROMPT"}

    worker = ProcessingWorker(queue_item=queue_item, llm_client=llm, prompts=prompts, data_dir=tmp, enable_screenshots=False, enable_vision=False)

    try:
        # Call run directly (synchronous)
        worker.run()
        print("Processing run completed")
    except Exception as e:
        print("Processing run raised an exception:", e)
        raise

if __name__ == '__main__':
    test_headless_run()
