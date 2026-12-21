"""create refresh sessions table"""

import sqlalchemy as sa
from alembic import op


revision = "0005_create_refresh_sessions"
down_revision = "0004_create_listening_events"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "refresh_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False
        ),
        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE"
        )
    )

    op.create_index(
        "ix_refresh_sessions_user_id",
        "refresh_sessions",
        ["user_id"]
    )

    op.create_index(
        "ix_refresh_sessions_token_hash",
        "refresh_sessions",
        ["token_hash"],
        unique=True
    )


def downgrade() -> None:
    op.drop_index(
        "ix_refresh_sessions_token_hash",
        table_name="refresh_sessions"
    )

    op.drop_index(
        "ix_refresh_sessions_user_id",
        table_name="refresh_sessions"
    )

    op.drop_table("refresh_sessions")