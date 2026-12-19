from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.engine import Connection
from sqlalchemy.pool import NullPool

from tadvidya_api import Base, database_url


config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)


def include_name(name, type_, parent_names):
    if type_ == "schema":
        return name == "tadvidya"
    if type_ == "table":
        # Keep the legacy Play migration history for rollback.
        return name != "play_evolutions"
    return True


def run_migrations(**connection_options) -> None:
    context.configure(
        target_metadata=Base.metadata,
        version_table_schema="public",
        include_schemas=True,
        include_name=include_name,
        compare_server_default=True,
        **connection_options,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connection: Connection | None = config.attributes.get("connection")
    if connection is not None:
        run_migrations(connection=connection)
        return

    engine = create_engine(database_url(), poolclass=NullPool)
    try:
        with engine.connect() as connection:
            run_migrations(connection=connection)
    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations(url=database_url(), literal_binds=True)
else:
    run_migrations_online()
