from alembic import context
from sqlalchemy import create_engine, pool

from src.opticsflow.infrastructure.database.config import postgres_url
from src.opticsflow.infrastructure.database.models import Base

config = context.config
metadata = Base.metadata


def migrate(connection):
    context.configure(connection=connection, target_metadata=metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    context.configure(dialect_name="postgresql", target_metadata=metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
elif "connection" in config.attributes:
    migrate(config.attributes["connection"])
else:
    engine = create_engine(postgres_url(), poolclass=pool.NullPool, hide_parameters=True)
    try:
        with engine.connect() as conn:
            migrate(conn)
    finally:
        engine.dispose()
