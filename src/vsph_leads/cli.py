import argparse
import sys
from pathlib import Path

import uvicorn
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from .app import create_app
from .db import default_db, engine_for, initialize, require_initialized
from .discovery.contracts import Seed
from .discovery.service import DiscoveryService


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog='vsph-leads')
    parser.add_argument('--db', type=Path, default=default_db())
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('init')
    importer = commands.add_parser('import-seed')
    importer.add_argument('seed', type=Path)
    search = commands.add_parser('search')
    search.add_argument('q', nargs='?', default='')
    commands.add_parser('serve')
    args = parser.parse_args(argv)
    try:
        if args.command == 'init':
            initialize(args.db)
            print('Initialized local workspace')
        elif args.command == 'serve':
            uvicorn.run(create_app(args.db), host='127.0.0.1', port=8765, proxy_headers=False)
        else:
            engine = engine_for(args.db)
            try:
                require_initialized(engine)
                service = DiscoveryService(engine)
                if args.command == 'import-seed':
                    with args.seed.open('rb') as file:
                        raw = file.read(16385)
                    if len(raw) > 16384:
                        raise ValueError('Seed exceeds 16 KiB')
                    result = service.import_seed(Seed.model_validate_json(raw))
                else:
                    result = service.search(args.q)
                print(result.model_dump_json())
            finally:
                engine.dispose()
    except (ValidationError, ValueError, OSError, RuntimeError, SQLAlchemyError):
        print('Local operation failed; check input, database initialization and permissions', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
