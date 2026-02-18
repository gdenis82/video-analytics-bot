"""Import JSON data into PostgreSQL database."""

import argparse
import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import asyncpg
import structlog
from tqdm import tqdm

logger = structlog.get_logger()


def parse_args() -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Import video analytics data from JSON to PostgreSQL"
    )
    parser.add_argument(
        "--path",
        type=str,
        required=True,
        help="Path to JSON file with video data",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=1000,
        help="Number of records to insert per batch",
    )
    return parser.parse_args()


def load_json(path: str) -> list[dict[str, Any]]:
    """Load and validate JSON file."""
    logger.info("loading_json", path=path)

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Handle both array and object with 'videos' key
    if isinstance(data, dict):
        videos = data.get("videos", [])
    elif isinstance(data, list):
        videos = data
    else:
        raise ValueError("Invalid JSON format: expected array or object with 'videos' key")

    logger.info("json_loaded", count=len(videos))
    return videos


def process_video(video: dict[str, Any]) -> tuple[dict, list[dict]]:
    """
    Process a single video entry into videos and snapshots records.

    Returns:
        Tuple of (video_record, snapshot_records)
    """
    from datetime import datetime

    # Parse video_created_at
    video_created_at = video.get("video_created_at")
    if isinstance(video_created_at, str):
        # Handle ISO format with Z suffix
        video_created_at = video_created_at.replace("Z", "+00:00")
        video_created_at = datetime.fromisoformat(video_created_at)

    # Extract video data
    video_record = {
        "id": video.get("id"),
        "creator_id": video.get("creator_id"),
        "video_created_at": video_created_at,
        "views_count": video.get("views_count", 0),
        "likes_count": video.get("likes_count", 0),
        "comments_count": video.get("comments_count", 0),
        "reports_count": video.get("reports_count", 0),
    }

    # Process snapshots
    snapshots = []
    video_id = video.get("id")
    snapshots_data = video.get("snapshots", [])

    for snapshot in snapshots_data:
        # Parse created_at
        snapshot_created_at = snapshot.get("created_at")
        if isinstance(snapshot_created_at, str):
            snapshot_created_at = snapshot_created_at.replace("Z", "+00:00")
            snapshot_created_at = datetime.fromisoformat(snapshot_created_at)

        snapshot_record = {
            "id": snapshot.get("id"),
            "video_id": video_id,
            "views_count": snapshot.get("views_count", 0),
            "likes_count": snapshot.get("likes_count", 0),
            "comments_count": snapshot.get("comments_count", 0),
            "reports_count": snapshot.get("reports_count", 0),
            "delta_views_count": snapshot.get("delta_views_count", 0),
            "delta_likes_count": snapshot.get("delta_likes_count", 0),
            "delta_comments_count": snapshot.get("delta_comments_count", 0),
            "delta_reports_count": snapshot.get("delta_reports_count", 0),
            "created_at": snapshot_created_at,
        }
        snapshots.append(snapshot_record)

    return video_record, snapshots


async def import_data(
    pool: asyncpg.Pool,
    videos: list[dict[str, Any]],
    batch_size: int = 1000,
) -> None:
    """Import videos and snapshots to database."""
    logger.info("starting_import", total_videos=len(videos))

    video_records = []
    snapshot_records = []

    for video in tqdm(videos, desc="Processing videos"):
        video_rec, snapshots = process_video(video)
        video_records.append(video_rec)
        snapshot_records.extend(snapshots)

    # Insert videos in batches
    logger.info("inserting_videos", count=len(video_records))
    async with pool.acquire() as conn:
        for i in tqdm(range(0, len(video_records), batch_size), desc="Inserting videos"):
            batch = video_records[i : i + batch_size]
            await conn.executemany(
                """
                INSERT INTO videos (
                    id, creator_id, video_created_at,
                    views_count, likes_count, comments_count, reports_count
                ) VALUES ($1, $2, $3, $4, $5, $6, $7)
                ON CONFLICT (id) DO NOTHING
                """,
                [
                    (
                        v["id"],
                        v["creator_id"],
                        v["video_created_at"],
                        v["views_count"],
                        v["likes_count"],
                        v["comments_count"],
                        v["reports_count"],
                    )
                    for v in batch
                ],
            )

    # Insert snapshots in batches
    logger.info("inserting_snapshots", count=len(snapshot_records))
    async with pool.acquire() as conn:
        for i in tqdm(range(0, len(snapshot_records), batch_size), desc="Inserting snapshots"):
            batch = snapshot_records[i : i + batch_size]
            await conn.executemany(
                """
                INSERT INTO video_snapshots (
                    id, video_id,
                    views_count, likes_count, comments_count, reports_count,
                    delta_views_count, delta_likes_count,
                    delta_comments_count, delta_reports_count,
                    created_at
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                ON CONFLICT (id) DO NOTHING
                """,
                [
                    (
                        s["id"],
                        s["video_id"],
                        s["views_count"],
                        s["likes_count"],
                        s["comments_count"],
                        s["reports_count"],
                        s["delta_views_count"],
                        s["delta_likes_count"],
                        s["delta_comments_count"],
                        s["delta_reports_count"],
                        s["created_at"],
                    )
                    for s in batch
                ],
            )

    logger.info("import_completed")


async def main() -> int:
    """Main entry point."""
    args = parse_args()

    # Configure logging
    import logging
    structlog.configure(
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
    )

    try:
        # Load JSON data
        videos = load_json(args.path)

        if not videos:
            logger.error("no_videos_found")
            return 1

        # Get database URL from environment
        import os

        database_url = os.environ.get("DATABASE_URL")
        if not database_url:
            logger.error("DATABASE_URL not set")
            return 1

        # Create pool and import
        logger.info("connecting_to_database")
        pool = await asyncpg.create_pool(dsn=database_url)

        try:
            await import_data(pool, videos, args.batch_size)
        finally:
            await pool.close()

        return 0

    except Exception as e:
        logger.exception("import_failed", error=str(e))
        return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
