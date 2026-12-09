import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import URL, create_engine, event
from sqlalchemy.engine import Engine

ROOT = Path(__file__).resolve().parents[2]
REVISION = '0013_campaign_activation'


def default_db() -> Path:
    return Path(os.environ.get('VSPH_LEADS_DB', str(Path.home() / '.vsph-leads' / 'workspace.sqlite3')))


def engine_for(path: Path) -> Engine:
    engine = create_engine(URL.create('sqlite', database=str(path.resolve())), connect_args={'timeout': 5})

    @event.listens_for(engine, 'connect')
    def configure(connection, _record):
        connection.execute('PRAGMA foreign_keys=ON')
        connection.execute('PRAGMA busy_timeout=5000')

    return engine


def initialize(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    engine = engine_for(path)
    try:
        # Set once, outside any transaction. The durable worker is a separate
        # process sharing this file; WAL keeps reads from blocking short writes.
        raw = engine.raw_connection()
        try:
            raw.execute('PRAGMA journal_mode=WAL')
            raw.commit()
        finally:
            raw.close()
        with engine.connect() as connection:
            connection.exec_driver_sql('BEGIN IMMEDIATE')
            config = Config(str(ROOT / 'alembic.ini'))
            config.set_main_option('script_location', str(ROOT / 'migrations').replace('%', '%%'))
            config.attributes['connection'] = connection
            command.upgrade(config, 'head')
            connection.commit()
    finally:
        engine.dispose()


def require_initialized(engine: Engine) -> None:
    with engine.connect() as connection:
        if MigrationContext.configure(connection).get_current_revision() != REVISION:
            raise RuntimeError('Database schema is not initialized; run vsph-leads init')
