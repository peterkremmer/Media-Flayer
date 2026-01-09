#!/usr/bin/env python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from core.models import Video
from core.export import MarkdownExporter

data_dir = Path(__file__).parent / "data"
video = Video.load_metadata(data_dir, "m7JAOi4JnBs")

if video:
    print("=== VIDEO INFO ===")
    print(f"Title: {video.title}")
    print(f"Summary exists: {video.summary is not None}")
    print(f"Article exists: {video.summary.article is not None if video.summary else False}")
    if video.summary and video.summary.article:
        print(f"Article headline: {video.summary.article.headline}")
        print(f"Article content length: {len(video.summary.article.content)}")
        print(f"Article content preview: {video.summary.article.content[:150]}")
    
    print("\n=== MARKDOWN OUTPUT ===")
    md = MarkdownExporter.video_to_markdown(video, include_transcript=True)
    
    print(f"Total MD length: {len(md)}")
    print(f"Has '## Full Transcript': {'## Full Transcript' in md}")
    print(f"Has '## Summary': {'## Summary' in md}")
    print(f"Has '---' (article attribution): {md.count('---')}")
    
    # Check first 500 chars
    print("\n=== FIRST 500 CHARS ===")
    print(md[:500])
    
    # Check for article content
    if "From I built a thing" in md[:1000]:
        print("\n✅ ARTICLE IS PRESENT IN OUTPUT")
    else:
        print("\n❌ ARTICLE IS NOT IN OUTPUT - Shows transcript instead")
