"""Alembic environment. Batch mode is required for most table alterations on SQLite."""

from alembic import context
from sqlalchemy import create_engine

from flashcards.config import load_settings
from flashcards.db.models import Base


def run_migrations() -> None:
    url = context.config.get_main_option("sqlalchemy.url") or (
        f"sqlite:///{load_settings().db_path}"
    )
    engine = create_engine(url)
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=Base.metadata,
            render_as_batch=True,
        )
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


run_migrations()
