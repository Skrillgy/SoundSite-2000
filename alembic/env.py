from alembic import context
from sqlalchemy import create_engine

from app.core.config import get_settings
from app.db.base import Base
from app.models import favorite, playlist, track, user, listening # noqa: F401 (register tables in Base.metadata)
from app.models import refresh_session # noqa: F401

target_metadata = Base.metadata
database_url = get_settings().sqlalchemy_url

if context.is_offline_mode():
    context.configure(url=database_url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    with create_engine(database_url).connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
