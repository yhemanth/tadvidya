"""Adopt an existing Play-managed catalog at the initial Alembic revision."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Connection

from tadvidya_api import database_url


BASELINE = "0001_catalog"


def require_equal(label: str, actual, expected) -> None:
    if actual != expected:
        raise RuntimeError(f"{label} differs from the baseline. Expected {expected!r}, found {actual!r}.")


def verify_baseline(connection: Connection) -> None:
    # Fix the search path so PostgreSQL reports schema-qualified defaults consistently.
    connection.execute(text("SET LOCAL search_path TO pg_catalog, public"))

    columns = connection.execute(text("""
        SELECT column_name, data_type, is_nullable, column_default,
               character_maximum_length IS NULL
                   AND domain_name IS NULL AND collation_name IS NULL
                   AND is_identity = 'NO' AND is_generated = 'NEVER' AS standard_column
        FROM information_schema.columns
        WHERE table_schema = 'tadvidya' AND table_name = 'songs'
        ORDER BY ordinal_position
    """)).all()
    require_equal("Song columns", columns, [
        ("id", "bigint", "NO", "nextval('tadvidya.songs_id_seq'::regclass)", True),
        ("title", "character varying", "NO", None, True),
        ("composer", "character varying", "NO", None, True),
        ("language", "character varying", "NO", None, True),
        ("raagam", "character varying", "YES", None, True),
        ("taalam", "character varying", "YES", None, True),
        ("lyrics", "character varying", "YES", None, True),
    ])

    # Column nullability is already checked above, including catalogued NOT NULL constraints.
    constraints = connection.execute(text("""
        SELECT conname, pg_get_constraintdef(oid), convalidated
        FROM pg_constraint
        WHERE conrelid = 'tadvidya.songs'::regclass AND contype <> 'n'
        ORDER BY conname
    """)).all()
    require_equal("Song constraints", constraints, [
        ("songs_pkey", "PRIMARY KEY (id)", True),
        ("songs_title_key", "UNIQUE (title)", True),
    ])

    indexes = connection.execute(text("""
        SELECT indexname, indexdef FROM pg_indexes
        WHERE schemaname = 'tadvidya' AND tablename = 'songs'
        ORDER BY indexname
    """)).all()
    require_equal("Song indexes", indexes, [
        ("songs_pkey", "CREATE UNIQUE INDEX songs_pkey ON tadvidya.songs USING btree (id)"),
        ("songs_title_key", "CREATE UNIQUE INDEX songs_title_key ON tadvidya.songs USING btree (title)"),
    ])

    serial_sequence = connection.scalar(text("SELECT pg_get_serial_sequence('tadvidya.songs', 'id')"))
    require_equal("Owned ID sequence", serial_sequence, "tadvidya.songs_id_seq")

    sequence = connection.execute(text("""
        SELECT seqtypid::regtype::text, seqstart, seqmin, seqmax, seqincrement, seqcycle, seqcache
        FROM pg_sequence
        WHERE seqrelid = 'tadvidya.songs_id_seq'::regclass
    """)).one()
    require_equal("ID sequence definition", sequence, ("bigint", 1, 1, 2**63 - 1, 1, False, 1))

    last_value, is_called = connection.execute(
        text("SELECT last_value, is_called FROM tadvidya.songs_id_seq")
    ).one()
    maximum_id = connection.scalar(text("SELECT max(id) FROM tadvidya.songs"))
    next_id = last_value + int(is_called)
    if (maximum_id is not None and next_id <= maximum_id) or next_id > 2**63 - 1:
        raise RuntimeError("The ID sequence cannot generate a new ID beyond the existing songs.")


def adopt() -> None:
    config = Config(str(Path(__file__).with_name("alembic.ini")))
    engine = create_engine(database_url())
    try:
        with engine.begin() as connection:
            if not inspect(connection).has_table("songs", schema="tadvidya"):
                raise RuntimeError("The existing catalog is missing. Use alembic upgrade head on a fresh database.")

            # Hold a table lock until verification and stamping finish.
            connection.execute(text("LOCK TABLE tadvidya.songs IN SHARE ROW EXCLUSIVE MODE"))
            heads = MigrationContext.configure(
                connection, opts={"version_table_schema": "public"}
            ).get_current_heads()
            if heads and heads != (BASELINE,):
                raise RuntimeError(f"The database already has Alembic revisions {heads}.")

            verify_baseline(connection)
            if not heads:
                config.attributes["connection"] = connection
                command.stamp(config, BASELINE)

        print(f"Verified the catalog and recorded Alembic revision {BASELINE}.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    try:
        adopt()
    except RuntimeError as error:
        raise SystemExit(str(error)) from None
