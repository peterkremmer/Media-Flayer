import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from core.models import Video

data_dir = Path(__file__).parent / "data"
video = Video.load_metadata(data_dir, "m7JAOi4JnBs")

print("video.summary:", video.summary)
print("video.summary.article:", video.summary.article if video.summary else None)
if video.summary and video.summary.article:
    print("video.summary.article.content exists:", bool(video.summary.article.content))
    print("Length of content:", len(video.summary.article.content))
    
    # This is the exact condition from export.py line 108
    condition = video.summary.article and video.summary.article.content
    print(f"\nCondition (article and article.content): {condition}")
    
    if condition:
        print("✅ Should export as ARTICLE")
    else:
        print("❌ Should export as SUMMARY/TRANSCRIPT")
