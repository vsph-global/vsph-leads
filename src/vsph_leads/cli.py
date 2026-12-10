import argparse
import json
import sys
from pathlib import Path
from uuid import uuid4
from typing import get_args

import uvicorn
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from .app import create_app
from .db import default_db, engine_for, initialize, require_initialized
from .discovery.contracts import Seed
from .discovery.service import DiscoveryService
from .discovery.source import SOURCE_ID, SourceRequest
from .http_audit.checks import Fixture
from .http_audit.contracts import AuditRequest
from .http_audit.service import AuditService
from .browser_audit.capture import Fixture as BrowserFixture
from .browser_audit.contracts import BrowserRequest
from .browser_audit.service import BrowserAuditService
from .durable_run.worker import run_worker
from .durable_run.service import DurableRunService
from .contact_research.service import ContactService
from .qualification.contracts import EvaluateRequest
from .qualification.service import QualificationService
from .provider_settings.cli import register as register_providers, run as run_providers
from .provider_settings.service import service_for as provider_service_for
from .campaign_journey.cli import register as register_campaigns, run as run_campaigns
from .review_export.cli import register as register_export, run as run_export
from .campaign_journey.service import CampaignService


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog='vsph-leads')
    parser.add_argument('--db', type=Path, default=default_db())
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('init')
    importer = commands.add_parser('import-seed')
    importer.add_argument('seed', type=Path)
    search = commands.add_parser('search')
    search.add_argument('q', nargs='?', default='')
    discover = commands.add_parser('discover-recorded')
    discover.add_argument('query')
    discover.add_argument('--source', default=SOURCE_ID)
    discover.add_argument('--confirm', action='store_true')
    discover.add_argument('--city')
    discover.add_argument('--industry')
    discover.add_argument('--cursor', type=int, default=0)
    discover.add_argument('--candidate-limit', type=int, default=20)
    discover.add_argument('--request-limit', type=int, default=1)
    audit = commands.add_parser('audit-recorded')
    audit.add_argument('company_id')
    audit.add_argument('--fixture',choices=get_args(Fixture),default='healthy')
    audit.add_argument('--confirm',action='store_true')
    audit.add_argument('--request-id')
    audit.add_argument('--request-limit',type=int,default=8)
    history = commands.add_parser('audit-history')
    history.add_argument('company_id')
    history.add_argument('--limit',type=int,default=10)
    history.add_argument('--offset',type=int,default=0)
    evidence = commands.add_parser('audit-evidence')
    evidence.add_argument('company_id')
    evidence.add_argument('audit_id')
    evidence.add_argument('evidence_id')
    browser = commands.add_parser('browser-audit')
    browser.add_argument('company_id')
    browser.add_argument('http_audit_id')
    browser.add_argument('http_evidence_id')
    browser.add_argument('--fixture',choices=get_args(BrowserFixture),default='healthy')
    browser.add_argument('--confirm',action='store_true')
    browser.add_argument('--request-id')
    browser_history=commands.add_parser('browser-audit-history')
    browser_history.add_argument('company_id')
    browser_history.add_argument('--limit',type=int,default=10)
    browser_history.add_argument('--offset',type=int,default=0)
    browser_evidence=commands.add_parser('browser-audit-evidence')
    browser_evidence.add_argument('company_id')
    browser_evidence.add_argument('audit_id')
    browser_evidence.add_argument('evidence_id')
    qualify = commands.add_parser('qualify-recorded')
    qualify.add_argument('company_id')
    qualify.add_argument('--http-audit-id')
    qualify.add_argument('--browser-audit-id')
    qualify.add_argument('--adaptive-run-id')
    qualify.add_argument('--confirm', action='store_true')
    opportunities = commands.add_parser('opportunities')
    opportunities.add_argument('--company-id')
    opportunities.add_argument('--limit', type=int, default=25)
    opportunities.add_argument('--offset', type=int, default=0)
    worker = commands.add_parser('run-worker')
    worker.add_argument('--once', action='store_true')
    worker.add_argument('--poll-seconds', type=float, default=0.2)
    worker.add_argument('--lease-seconds', type=int, default=30)
    worker.add_argument('--max-jobs', type=int, default=0)
    register_providers(commands)
    register_campaigns(commands)
    register_export(commands)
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
                if args.command == 'export':
                    return run_export(args, engine, args.db)
                if args.command == 'providers':
                    return run_providers(args, provider_service_for(args.db))
                service = DiscoveryService(engine)
                if args.command == 'campaign':
                    http = AuditService(engine, service)
                    durable = DurableRunService(engine, service, http)
                    qualification = QualificationService(engine, service, http,
                        BrowserAuditService(engine, service, http, args.db), durable,
                        ContactService(engine, service))
                    return run_campaigns(args, CampaignService(engine, service, durable, qualification))
                if args.command == 'run-worker':
                    if (not 0.05 <= args.poll_seconds <= 5 or not 5 <= args.lease_seconds <= 300
                            or not 0 <= args.max_jobs <= 1000):
                        raise ValueError('Invalid worker bounds')
                    processed = run_worker(engine, service, AuditService(engine, service),
                                           once=args.once, poll_seconds=args.poll_seconds,
                                           lease_seconds=args.lease_seconds,
                                           max_jobs=args.max_jobs)
                    print(json.dumps({'processed': processed}))
                    return 0
                if args.command in ('qualify-recorded', 'opportunities'):
                    http = AuditService(engine, service)
                    qualification = QualificationService(engine, service, http,
                        BrowserAuditService(engine, service, http, args.db),
                        DurableRunService(engine, service, http), ContactService(engine, service))
                    if args.command == 'qualify-recorded':
                        result = qualification.evaluate(args.company_id, EvaluateRequest(confirmed=args.confirm,
                            http_audit_id=args.http_audit_id, browser_audit_id=args.browser_audit_id,
                            adaptive_run_id=args.adaptive_run_id))
                    else:
                        result = qualification.page(company_id=args.company_id, limit=args.limit, offset=args.offset)
                elif args.command == 'import-seed':
                    with args.seed.open('rb') as file:
                        raw = file.read(16385)
                    if len(raw) > 16384:
                        raise ValueError('Seed exceeds 16 KiB')
                    result = service.import_seed(Seed.model_validate_json(raw))
                elif args.command == 'discover-recorded':
                    result = service.discover(SourceRequest(source_id=args.source, query=args.query, confirmed=args.confirm,
                        city=args.city, industry=args.industry, cursor=args.cursor, candidate_limit=args.candidate_limit,
                        request_limit=args.request_limit))
                    print(result.model_dump_json())
                    return 0 if result.status in ('ok', 'empty', 'partial') else 3
                elif args.command == 'audit-recorded':
                    result = AuditService(engine,service).run(args.company_id,AuditRequest(
                        request_id=args.request_id or str(uuid4()),confirmed=args.confirm,
                        fixture=args.fixture,request_limit=args.request_limit))
                    print(result.model_dump_json())
                    return 0 if result.status in ('completed','partial') else 3
                elif args.command.startswith('browser-audit'):
                    browser_service=BrowserAuditService(engine,service,AuditService(engine,service),args.db)
                    if args.command=='browser-audit':
                        result=browser_service.run(args.company_id,BrowserRequest(
                            request_id=args.request_id or str(uuid4()),confirmed=args.confirm,fixture=args.fixture,
                            http_audit_id=args.http_audit_id,http_evidence_id=args.http_evidence_id))
                        print(result.model_dump_json())
                        return 0 if result.status in ('completed','partial') else 3
                    elif args.command=='browser-audit-history':
                        result=browser_service.history(args.company_id,args.limit,args.offset)
                    else:
                        result=browser_service.get_evidence(args.company_id,args.audit_id,args.evidence_id)
                elif args.command == 'audit-history':
                    result = AuditService(engine,service).history(args.company_id,args.limit,args.offset)
                elif args.command == 'audit-evidence':
                    result = AuditService(engine,service).get_evidence(args.company_id,args.audit_id,args.evidence_id)
                else:
                    result = service.search(args.q)
                print(result.model_dump_json())
            finally:
                engine.dispose()
    except (ValidationError, ValueError, LookupError, OSError, RuntimeError, SQLAlchemyError):
        print('Local operation failed; check input, database initialization and permissions', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
