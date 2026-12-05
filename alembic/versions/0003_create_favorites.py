"""create favorites table"""
import sqlalchemy as sa
from alembic import op

revision = "0003_create_favorites"
down_revision = "ca3341e3a945"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "favorites",
        sa.Column("user_id", sa.Uuid(), primary_key=True),
        sa.Column("track_id", sa.String(128), primary_key=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["track_id"], ["tracks.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_favorites_track_id", "favorites", ["track_id"])


def downgrade() -> None:
    op.drop_index("ix_favorites_track_id", table_name="favorites")
    op.drop_table("favorites")
