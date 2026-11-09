"""create tracks table"""
import sqlalchemy as sa
from alembic import op

revision = "0001_create_tracks"
down_revision = "0002_create_users"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tracks",
        sa.Column("id", sa.String(128), primary_key=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("artist", sa.String(255), nullable=False),
        sa.Column("album", sa.String(255), nullable=True),
        sa.Column("genre", sa.String(64), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("cover_url", sa.String(512), nullable=True),
        sa.Column("audio_file", sa.String(512), nullable=False),
        sa.Column("license", sa.String(64), nullable=False),
        sa.Column("license_url", sa.String(512), nullable=False),
        sa.Column("source_url", sa.String(512), nullable=False),
    )
    op.create_index("ix_tracks_genre", "tracks", ["genre"])


def downgrade() -> None:
    op.drop_index("ix_tracks_genre", table_name="tracks")
    op.drop_table("tracks")
