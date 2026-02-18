"""Initial database schema for video analytics.

Revision ID: 001_initial
Revises: 
Create Date: 2025-01-01 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '001_initial'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create videos table
    op.create_table(
        'videos',
        sa.Column('id', sa.String(36), nullable=False),
        sa.Column('creator_id', sa.String(36), nullable=False),
        sa.Column('video_created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('views_count', sa.BigInteger(), nullable=False, server_default='0'),
        sa.Column('likes_count', sa.BigInteger(), nullable=False, server_default='0'),
        sa.Column('comments_count', sa.BigInteger(), nullable=False, server_default='0'),
        sa.Column('reports_count', sa.BigInteger(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id')
    )

    # Create indexes for videos table
    op.create_index('idx_videos_creator_date', 'videos', ['creator_id', 'video_created_at'])
    op.create_index('idx_videos_views', 'videos', ['views_count'])
    op.create_index('idx_videos_creator', 'videos', ['creator_id'])

    # Create video_snapshots table
    op.create_table(
        'video_snapshots',
        sa.Column('id', sa.String(36), nullable=False),
        sa.Column('video_id', sa.String(36), nullable=False),
        sa.Column('views_count', sa.BigInteger(), nullable=False, server_default='0'),
        sa.Column('likes_count', sa.BigInteger(), nullable=False, server_default='0'),
        sa.Column('comments_count', sa.BigInteger(), nullable=False, server_default='0'),
        sa.Column('reports_count', sa.BigInteger(), nullable=False, server_default='0'),
        sa.Column('delta_views_count', sa.BigInteger(), nullable=False, server_default='0'),
        sa.Column('delta_likes_count', sa.BigInteger(), nullable=False, server_default='0'),
        sa.Column('delta_comments_count', sa.BigInteger(), nullable=False, server_default='0'),
        sa.Column('delta_reports_count', sa.BigInteger(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['video_id'], ['videos.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )

    # Create indexes for video_snapshots table
    # Note: Can't use DATE() or CAST() in indexes as they are not IMMUTABLE
    # Use created_at >= ts AND created_at < ts+1day in queries instead
    op.create_index('idx_snapshots_video', 'video_snapshots', ['video_id'])
    op.create_index('idx_snapshots_created_at', 'video_snapshots', ['created_at'])
    op.create_index('idx_snapshots_video_date', 'video_snapshots', ['video_id', 'created_at'])


def downgrade() -> None:
    op.drop_index('idx_snapshots_video_date', table_name='video_snapshots')
    op.drop_index('idx_snapshots_created_at', table_name='video_snapshots')
    op.drop_index('idx_snapshots_video', table_name='video_snapshots')
    op.drop_table('video_snapshots')

    op.drop_index('idx_videos_creator', table_name='videos')
    op.drop_index('idx_videos_views', table_name='videos')
    op.drop_index('idx_videos_creator_date', table_name='videos')
    op.drop_table('videos')
    
    # Clean up alembic version table
    op.execute('DELETE FROM alembic_version')
