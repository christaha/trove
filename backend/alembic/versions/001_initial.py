"""initial

Revision ID: 001
Revises:
Create Date: 2026-03-25

"""
from typing import Sequence, Union

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("hashed_password", sa.String(length=1024), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("is_superuser", sa.Boolean(), nullable=False),
        sa.Column("is_verified", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)

    op.create_table(
        "videos",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("tiktok_url", sqlmodel.AutoString(), nullable=False),
        sa.Column("post_type", sqlmodel.AutoString(), nullable=True),
        sa.Column("title", sqlmodel.AutoString(), nullable=True),
        sa.Column("author_name", sqlmodel.AutoString(), nullable=True),
        sa.Column("thumbnail_url", sqlmodel.AutoString(), nullable=True),
        sa.Column("transcript", sqlmodel.AutoString(), nullable=True),
        sa.Column("job_status", sqlmodel.AutoString(), nullable=False),
        sa.Column("job_error", sqlmodel.AutoString(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_videos_user_id"), "videos", ["user_id"], unique=False)

    op.create_table(
        "book_mentions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("video_id", sa.Uuid(), nullable=False),
        sa.Column("title", sqlmodel.AutoString(), nullable=False),
        sa.Column("author", sqlmodel.AutoString(), nullable=True),
        sa.Column("sentiment", sqlmodel.AutoString(), nullable=False),
        sa.Column("evidence", sqlmodel.AutoString(), nullable=True),
        sa.Column("source_type", sqlmodel.AutoString(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["video_id"], ["videos.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_book_mentions_video_id"), "book_mentions", ["video_id"], unique=False)

    op.create_table(
        "reading_list_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("book_title", sqlmodel.AutoString(), nullable=False),
        sa.Column("book_author", sqlmodel.AutoString(), nullable=True),
        sa.Column("source_video_id", sa.Uuid(), nullable=True),
        sa.Column("added_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["source_video_id"], ["videos.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "book_title", name="uq_reading_list_user_book"),
    )
    op.create_index(op.f("ix_reading_list_items_user_id"), "reading_list_items", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_reading_list_items_user_id"), table_name="reading_list_items")
    op.drop_table("reading_list_items")
    op.drop_index(op.f("ix_book_mentions_video_id"), table_name="book_mentions")
    op.drop_table("book_mentions")
    op.drop_index(op.f("ix_videos_user_id"), table_name="videos")
    op.drop_table("videos")
    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_table("users")
