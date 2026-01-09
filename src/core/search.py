"""Full-text search using SQLite FTS5."""

import sqlite3
import json
from pathlib import Path
from datetime import datetime
from typing import Optional
from dataclasses import asdict

from core.models import Video, Summary, KeyMoment


class VideoDatabase:
    """SQLite database for video storage and full-text search."""

    def __init__(self, db_path: Path, data_dir: Path = None):
        """Initialize database connection."""
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        # data_dir is the parent of the db_path (e.g., /data) for loading transcripts
        self.data_dir = data_dir or db_path.parent
        self._conn = None
        self._init_db()

    def _get_conn(self) -> sqlite3.Connection:
        """Get database connection."""
        if self._conn is None:
            self._conn = sqlite3.connect(str(self.db_path))
            self._conn.row_factory = sqlite3.Row
        return self._conn

    def _init_db(self):
        """Initialize database schema."""
        conn = self._get_conn()
        cursor = conn.cursor()

        # Main videos table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS videos (
                video_id TEXT PRIMARY KEY,
                url TEXT NOT NULL,
                title TEXT NOT NULL,
                channel TEXT,
                duration INTEGER DEFAULT 0,
                thumbnail_url TEXT,
                description TEXT,
                transcript_text TEXT,
                summary_brief TEXT,
                summary_key_points TEXT,
                summary_topics TEXT,
                key_moments TEXT,
                article TEXT,
                transcript_sections TEXT,
                processed_at TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Add article column if it doesn't exist (migration for existing databases)
        try:
            cursor.execute("ALTER TABLE videos ADD COLUMN article TEXT")
        except sqlite3.OperationalError:
            pass  # Column already exists

        # Add transcript_sections column if it doesn't exist (migration)
        try:
            cursor.execute("ALTER TABLE videos ADD COLUMN transcript_sections TEXT")
        except sqlite3.OperationalError:
            pass  # Column already exists

        # Full-text search virtual table
        cursor.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS videos_fts USING fts5(
                video_id,
                title,
                channel,
                description,
                transcript_text,
                summary_brief,
                content='videos',
                content_rowid='rowid'
            )
        """)

        # Triggers to keep FTS in sync
        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS videos_ai AFTER INSERT ON videos BEGIN
                INSERT INTO videos_fts(rowid, video_id, title, channel, description, transcript_text, summary_brief)
                VALUES (new.rowid, new.video_id, new.title, new.channel, new.description, new.transcript_text, new.summary_brief);
            END
        """)

        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS videos_ad AFTER DELETE ON videos BEGIN
                INSERT INTO videos_fts(videos_fts, rowid, video_id, title, channel, description, transcript_text, summary_brief)
                VALUES ('delete', old.rowid, old.video_id, old.title, old.channel, old.description, old.transcript_text, old.summary_brief);
            END
        """)

        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS videos_au AFTER UPDATE ON videos BEGIN
                INSERT INTO videos_fts(videos_fts, rowid, video_id, title, channel, description, transcript_text, summary_brief)
                VALUES ('delete', old.rowid, old.video_id, old.title, old.channel, old.description, old.transcript_text, old.summary_brief);
                INSERT INTO videos_fts(rowid, video_id, title, channel, description, transcript_text, summary_brief)
                VALUES (new.rowid, new.video_id, new.title, new.channel, new.description, new.transcript_text, new.summary_brief);
            END
        """)

        conn.commit()

    def save_video(self, video: Video) -> bool:
        """Save or update a video in the database."""
        conn = self._get_conn()
        cursor = conn.cursor()

        try:
            # Prepare summary data
            summary_brief = ""
            summary_key_points = "[]"
            summary_topics = "[]"
            key_moments = "[]"
            article = None
            transcript_sections = "[]"

            if video.summary:
                summary_brief = video.summary.brief
                summary_key_points = json.dumps(video.summary.key_points)
                summary_topics = json.dumps(video.summary.topics)

                if video.summary.key_moments:
                    key_moments = json.dumps([
                        {
                            "timestamp": km.timestamp,
                            "title": km.title,
                            "description": km.description,
                            "importance": km.importance,
                            "screenshot_path": km.screenshot_path,
                            "vision_description": km.vision_description,
                        }
                        for km in video.summary.key_moments
                    ])

                # Serialize article if present
                if video.summary.article:
                    article = json.dumps(asdict(video.summary.article))

                # Serialize transcript sections if present
                if video.summary.transcript_sections:
                    transcript_sections = json.dumps([asdict(ts) for ts in video.summary.transcript_sections])

            cursor.execute("""
                INSERT OR REPLACE INTO videos (
                    video_id, url, title, channel, duration, thumbnail_url,
                    description, transcript_text, summary_brief, summary_key_points,
                    summary_topics, key_moments, article, transcript_sections, processed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                video.video_id,
                video.url,
                video.title,
                video.channel,
                video.duration,
                video.thumbnail_url,
                video.description,
                video.transcript_text,
                summary_brief,
                summary_key_points,
                summary_topics,
                key_moments,
                article,
                transcript_sections,
                video.processed_at.isoformat() if video.processed_at else None,
            ))

            conn.commit()
            return True

        except Exception as e:
            print(f"Error saving video: {e}")
            return False

    def get_video(self, video_id: str) -> Optional[Video]:
        """Get a video by ID."""
        conn = self._get_conn()
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM videos WHERE video_id = ?", (video_id,))
        row = cursor.fetchone()

        if row:
            return self._row_to_video(row)
        return None

    def get_all_videos(self, limit: int = 100, offset: int = 0) -> list[Video]:
        """Get all videos, newest first."""
        conn = self._get_conn()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT * FROM videos
            ORDER BY processed_at DESC
            LIMIT ? OFFSET ?
        """, (limit, offset))

        return [self._row_to_video(row) for row in cursor.fetchall()]

    def search(
        self,
        query: str,
        channel: Optional[str] = None,
        min_duration: Optional[int] = None,
        max_duration: Optional[int] = None,
        limit: int = 50,
    ) -> list[Video]:
        """
        Search videos using full-text search.

        Args:
            query: Search query (supports FTS5 syntax)
            channel: Filter by channel name
            min_duration: Minimum duration in seconds
            max_duration: Maximum duration in seconds
            limit: Maximum results to return

        Returns:
            List of matching videos, ranked by relevance
        """
        conn = self._get_conn()
        cursor = conn.cursor()

        # Build the query
        if query.strip():
            # Use FTS5 search
            sql = """
                SELECT v.*, bm25(videos_fts) as rank
                FROM videos v
                JOIN videos_fts ON v.video_id = videos_fts.video_id
                WHERE videos_fts MATCH ?
            """
            params = [query]
        else:
            # No search query, just filter
            sql = "SELECT *, 0 as rank FROM videos v WHERE 1=1"
            params = []

        # Add filters
        if channel:
            sql += " AND v.channel LIKE ?"
            params.append(f"%{channel}%")

        if min_duration is not None:
            sql += " AND v.duration >= ?"
            params.append(min_duration)

        if max_duration is not None:
            sql += " AND v.duration <= ?"
            params.append(max_duration)

        # Order by relevance (rank) then by date
        if query.strip():
            sql += " ORDER BY rank, v.processed_at DESC"
        else:
            sql += " ORDER BY v.processed_at DESC"

        sql += " LIMIT ?"
        params.append(limit)

        cursor.execute(sql, params)
        return [self._row_to_video(row) for row in cursor.fetchall()]

    def get_channels(self) -> list[str]:
        """Get list of unique channels."""
        conn = self._get_conn()
        cursor = conn.cursor()

        cursor.execute("SELECT DISTINCT channel FROM videos WHERE channel IS NOT NULL ORDER BY channel")
        return [row[0] for row in cursor.fetchall()]

    def get_video_count(self) -> int:
        """Get total number of videos."""
        conn = self._get_conn()
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) FROM videos")
        return cursor.fetchone()[0]

    def delete_video(self, video_id: str) -> bool:
        """Delete a video from the database."""
        conn = self._get_conn()
        cursor = conn.cursor()

        try:
            cursor.execute("DELETE FROM videos WHERE video_id = ?", (video_id,))
            conn.commit()
            return cursor.rowcount > 0
        except Exception:
            return False

    def delete_all_videos(self) -> int:
        """Delete all videos from the database."""
        conn = self._get_conn()
        cursor = conn.cursor()

        try:
            cursor.execute("SELECT COUNT(*) FROM videos")
            count = cursor.fetchone()[0]
            cursor.execute("DELETE FROM videos")
            conn.commit()
            return count
        except Exception:
            return 0

    def _row_to_video(self, row: sqlite3.Row) -> Video:
        """Convert a database row to a Video object."""
        # Parse key moments
        key_moments = []
        try:
            km_data = json.loads(row["key_moments"] or "[]")
            for km in km_data:
                key_moments.append(KeyMoment(
                    timestamp=km.get("timestamp", 0),
                    title=km.get("title", ""),
                    description=km.get("description", ""),
                    importance=km.get("importance", ""),
                    screenshot_path=km.get("screenshot_path"),
                    vision_description=km.get("vision_description"),
                ))
        except (json.JSONDecodeError, TypeError):
            pass

        # Parse article if present
        article = None
        try:
            # Check if column exists and has data
            article_json = row["article"] if "article" in row.keys() else None
            if article_json:
                from core.models import Article
                article_data = json.loads(article_json)
                article = Article(**article_data)
        except (json.JSONDecodeError, TypeError, KeyError, IndexError):
            pass

        # Parse transcript sections if present
        transcript_sections = []
        try:
            # Check if column exists and has data
            sections_json = row["transcript_sections"] if "transcript_sections" in row.keys() else None
            if sections_json:
                from core.models import TranscriptSection
                sections_data = json.loads(sections_json)
                for section_dict in sections_data:
                    transcript_sections.append(TranscriptSection(**section_dict))
        except (json.JSONDecodeError, TypeError, KeyError, IndexError):
            pass

        # Create summary
        summary = None
        if row["summary_brief"]:
            try:
                key_points = json.loads(row["summary_key_points"] or "[]")
                topics = json.loads(row["summary_topics"] or "[]")
                summary = Summary(
                    brief=row["summary_brief"],
                    key_points=key_points,
                    topics=topics,
                    key_moments=key_moments,
                    article=article,
                    transcript_sections=transcript_sections,
                )
            except (json.JSONDecodeError, TypeError):
                summary = Summary(
                    brief=row["summary_brief"],
                    article=article,
                    transcript_sections=transcript_sections,
                )

        # Parse processed_at
        processed_at = None
        if row["processed_at"]:
            try:
                processed_at = datetime.fromisoformat(row["processed_at"])
            except ValueError:
                pass

        video = Video(
            video_id=row["video_id"],
            url=row["url"],
            title=row["title"],
            channel=row["channel"],
            duration=row["duration"] or 0,
            thumbnail_url=row["thumbnail_url"],
            description=row["description"],
            transcript_text=row["transcript_text"],
            summary=summary,
            processed_at=processed_at,
        )

        # Load raw transcript from file if available
        transcript_file = self.data_dir / "videos" / row["video_id"] / "transcript.json"
        if transcript_file.exists():
            try:
                with open(transcript_file, "r", encoding="utf-8") as f:
                    video.transcript_raw = json.load(f)
            except (json.JSONDecodeError, IOError):
                pass

        # Load thumbnail path if available
        thumb_file = self.data_dir / "videos" / row["video_id"] / "thumbnail.jpg"
        if thumb_file.exists():
            video.thumbnail_path = str(thumb_file)

        return video

    def close(self):
        """Close database connection."""
        if self._conn:
            self._conn.close()
            self._conn = None

    def __del__(self):
        self.close()
