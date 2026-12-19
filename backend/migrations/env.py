from alembic import context

from backend.vehicles.postgres import create_postgres_engine, postgres_url
from backend.vehicles.postgres_schema import metadata


if context.is_offline_mode():
    context.configure(dialect_name=postgres_url().get_backend_name(), target_metadata=metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_postgres_engine()
    try:
        with engine.connect() as connection:
            context.configure(connection=connection, target_metadata=metadata)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()
