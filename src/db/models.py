"""SQLAlchemy Core table definitions for type hints and schema reference."""

from sqlalchemy import Column, BigInteger, Integer, String, DateTime, ForeignKey, text
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class Video(Base):
    """Video table model."""

    __tablename__ = "videos"

    id = Column(String(36), primary_key=True)
    creator_id = Column(String(36), nullable=False, index=True)
    video_created_at = Column(DateTime(timezone=True), nullable=False, index=True)
    views_count = Column(BigInteger, nullable=False, default=0)
    likes_count = Column(BigInteger, nullable=False, default=0)
    comments_count = Column(BigInteger, nullable=False, default=0)
    reports_count = Column(BigInteger, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), server_default=text("NOW()"))
    updated_at = Column(DateTime(timezone=True), server_default=text("NOW()"))


class VideoSnapshot(Base):
    """Video snapshot table model."""

    __tablename__ = "video_snapshots"

    id = Column(String(36), primary_key=True)
    video_id = Column(
        String(36),
        ForeignKey("videos.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    views_count = Column(BigInteger, nullable=False, default=0)
    likes_count = Column(BigInteger, nullable=False, default=0)
    comments_count = Column(BigInteger, nullable=False, default=0)
    reports_count = Column(BigInteger, nullable=False, default=0)
    delta_views_count = Column(BigInteger, nullable=False, default=0)
    delta_likes_count = Column(BigInteger, nullable=False, default=0)
    delta_comments_count = Column(BigInteger, nullable=False, default=0)
    delta_reports_count = Column(BigInteger, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), server_default=text("NOW()"))
