from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from core.models import Video
from core.export import ObsidianExporter

if __name__ == '__main__':
    data_dir = Path(__file__).parent.parent / 'data'
    video_id = 'm7JAOi4JnBs'
    video = Video.load_metadata(data_dir, video_id)
    if not video:
        print('Video not found')
        raise SystemExit(1)

    vault = Path('C:/Users/peter/OneDrive/Documents/Obsidian Vault')
    exp = ObsidianExporter(vault)
    path = exp.export_video(video, include_transcript=True)
    print('Exported to:', path)
    if path and path.exists():
        print('\n--- File head (first 60 lines) ---')
        text = path.read_text(encoding='utf-8')
        print('\n'.join(text.split('\n')[:60]))
