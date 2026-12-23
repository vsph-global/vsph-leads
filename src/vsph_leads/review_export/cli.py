"""Feature-local CLI registration, sharing the API's export application service."""
import argparse
import os
from pathlib import Path
import sys
import tempfile

from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from .contracts import ExportConfirmation, ExportRequest, Filters
from .service import ExportService, StalePreview
from .serialization import canonical


def register(commands) -> None:
    parser = commands.add_parser('export', help='Preview or export selected stored opportunities')
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument('--opportunity-id', action='append', dest='opportunity_ids')
    selection.add_argument('--filtered', action='store_true', help='Explicitly use filtered scope')
    parser.add_argument('--company-id')
    parser.add_argument('--outcome', choices=['qualified', 'inconclusive', 'rejected'])
    parser.add_argument('--human-review', choices=['pending', 'approved', 'rejected', 'deferred'])
    parser.add_argument('--saved', choices=['yes', 'no'])
    parser.add_argument('--format', choices=['csv', 'xlsx', 'json'], default='csv')
    parser.add_argument('--include-contacts', action='store_true')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--preview', action='store_true')
    mode.add_argument('--confirm', action='store_true')
    parser.add_argument('--preview-digest')
    parser.add_argument('--confirm-contacts', action='store_true')
    parser.add_argument('--output', type=Path, help='Explicit local destination; never overwrites')


def write_output(path: Path, payload: bytes) -> None:
    """Publish a fully written file with an atomic exclusive link, no overwrite.

    Filesystems without hard-link support reject the operation. No fallback to
    a racy existence check or an overwrite operation.
    """
    temp: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(mode='wb', dir=path.parent, prefix='.vsph-export-', delete=False) as handle:
            temp = Path(handle.name)
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def run(args: argparse.Namespace, engine: Engine, db: Path) -> int:
    try:
        if not args.filtered and any(v is not None for v in (args.company_id, args.outcome, args.human_review, args.saved)):
            raise ValueError('Filter flags require --filtered')
        request = ExportRequest(selection_mode='filtered' if args.filtered else 'selected',
                                opportunity_ids=args.opportunity_ids or [],
                                filters=Filters(company_id=args.company_id, outcome=args.outcome,
                                                human_review=args.human_review,
                                                saved=None if args.saved is None else args.saved == 'yes')
                                if args.filtered else None,
                                format=args.format, include_contacts=args.include_contacts)
        from ..browser_audit.artifacts import Artifacts
        service = ExportService(engine, Artifacts(db))
        if args.preview:
            if args.output is not None or args.preview_digest is not None or args.confirm_contacts:
                raise ValueError('Preview does not accept generation options')
            print(canonical(service.preview(request)))
        else:
            if args.preview_digest is None:
                raise ValueError('Generation requires the preview digest')
            result = service.generate(ExportConfirmation(request=request, preview_digest=args.preview_digest,
                                                         confirmed=args.confirm, contacts_confirmed=args.confirm_contacts))
            if args.output is None:
                sys.stdout.buffer.write(result.data)
            else:
                write_output(args.output, result.data)
        return 0
    except StalePreview:
        print('Export preview changed; refresh it before generation.', file=sys.stderr)
    except FileExistsError:
        print('Export destination already exists; nothing overwritten.', file=sys.stderr)
    except (ValueError, LookupError, OSError, SQLAlchemyError):
        print('Export rejected or unavailable. Check selection, confirmation, limits and output path.', file=sys.stderr)
    return 1
