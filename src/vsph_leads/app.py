from contextlib import asynccontextmanager
from pathlib import Path
import importlib
import sys
import os
import json
import secrets
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException
from starlette.staticfiles import StaticFiles

from .db import ROOT, default_db, engine_for, require_initialized

from .discovery.router import router
from .discovery.service import DiscoveryService
from .http_audit.router import router as audit_router
from .http_audit.service import AuditService
from .search_compare.router import router as search_compare_router
from .search_compare.service import SearchCompareService
from .durable_run.router import router as durable_run_router
from .durable_run.service import DurableRunService
from .contact_research.router import router as contact_router
from .contact_research.service import ContactService
from .qualification.router import router as qualification_router
from .qualification.service import QualificationService
from .overview.router import router as overview_router
from .overview.service import OverviewService
from .skill_draft.router import router as skill_draft_router
from .browser_audit.router import router as browser_audit_router
from .browser_audit.service import BrowserAuditService
from .provider_settings.router import router as provider_settings_router
from .provider_settings.service import service_for as provider_service_for
from .knowledge_versioning.router import router as knowledge_router
from .knowledge_versioning.service import KnowledgeService
from .review_collections.router import router as review_router
from .review_collections.service import ReviewService
from .review_export.router import router as export_router
from .review_export.service import ExportService
from .assistant.router import router as assistant_router
from .assistant.service import AssistantService
from .campaign_journey.router import router as campaign_router
from .campaign_journey.service import CampaignService
from .operations.router import router as operations_router
from .operations.service import OperationsService
from .agent_runtime.router import router as agent_runtime_router


def error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({'error': {'code': code, 'message': message, 'correlation_id': str(uuid4())}}, status_code=status)


def create_app(db: Path | None = None, port: int = 8765) -> FastAPI:
    token = secrets.token_urlsafe(32)
    host = f'127.0.0.1:{port}'
    origin = 'http://' + host

    @asynccontextmanager
    async def lifespan(app):
        engine = engine_for(db or default_db())
        try:
            require_initialized(engine)
            app.state.discovery = DiscoveryService(engine)
            app.state.audit = AuditService(engine, app.state.discovery)
            app.state.browser_audit = BrowserAuditService(engine, app.state.discovery, app.state.audit, db or default_db())
            app.state.search_compare = SearchCompareService(engine, app.state.discovery, app.state.audit)
            app.state.durable_run = DurableRunService(engine, app.state.discovery, app.state.audit)
            app.state.contacts = ContactService(engine, app.state.discovery)
            app.state.qualification = QualificationService(engine, app.state.discovery, app.state.audit,
                app.state.browser_audit, app.state.durable_run, app.state.contacts)
            app.state.campaigns = CampaignService(engine, app.state.discovery, app.state.durable_run,
                app.state.qualification)
            app.state.overview = OverviewService(engine, app.state.discovery, app.state.audit,
                app.state.browser_audit, app.state.qualification)
            app.state.provider_settings = provider_service_for(db or default_db())
            app.state.reviews = ReviewService(engine)
            app.state.knowledge = KnowledgeService(engine)
            app.state.review_export = ExportService(engine, app.state.browser_audit.storage)
            app.state.assistant = AssistantService(
                app.state.discovery, app.state.audit, app.state.qualification,
                app.state.durable_run, app.state.contacts, app.state.provider_settings,
                app.state.reviews,
            )
            app.state.operations = OperationsService(
                engine, app.state.discovery, app.state.campaigns,
                data_dir=str(Path.home() / '.vsph-leads'),
                settings=app.state.provider_settings,
            )
            yield
        finally:
            engine.dispose()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware('http')
    async def local_only(request: Request, call_next):
        headers = request.headers
        if (headers.getlist('host') != [host] or headers.getlist('origin') not in ([], [origin])
                or headers.get('sec-fetch-site') in ('cross-site', 'same-site')):
            return error(403, 'local_origin_required', 'Local Host and Origin required')
        if request.method not in ('GET', 'HEAD'):
            provided = headers.getlist('x-csrf-token')
            if (headers.getlist('origin') != [origin] or len(provided) != 1
                    or not secrets.compare_digest(provided[0].encode('utf-8'), token.encode('ascii'))):
                return error(403, 'csrf_required', 'Valid local session token required')
            length = headers.get('content-length', '')
            if not length.isascii() or not length.isdigit() or len(length) > 6 or int(length) > 16384:
                return error(413, 'body_limit', 'Body must have a bounded content length')
            if headers.get('transfer-encoding') or headers.get('content-type', '').split(';')[0].strip() != 'application/json':
                return error(415, 'json_required', 'JSON body required')
        response = await call_next(request)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
        return response

    @app.exception_handler(SQLAlchemyError)
    async def database_error(_request, _exc):
        return error(503, 'database_unavailable', 'Local storage is unavailable; retry after checking the database')

    @app.exception_handler(RequestValidationError)
    async def validation(_request, _exc):
        return error(422, 'invalid_input', 'Invalid seed or query; check the documented contract')

    @app.exception_handler(HTTPException)
    async def http_error(_request, exc):
        return error(exc.status_code, 'not_found' if exc.status_code == 404 else 'http_error', 'Resource not found' if exc.status_code == 404 else 'Request failed')

    @app.get('/api/session')
    def session():
        return {'csrf_token': token}

    app.include_router(router)
    app.include_router(audit_router)
    app.include_router(search_compare_router)
    app.include_router(durable_run_router)
    app.include_router(contact_router)
    app.include_router(qualification_router)
    app.include_router(overview_router)
    app.include_router(review_router)
    app.include_router(export_router)
    app.include_router(campaign_router)
    app.include_router(knowledge_router)
    app.include_router(assistant_router)
    app.include_router(operations_router)
    app.include_router(skill_draft_router)
    app.include_router(browser_audit_router)
    app.include_router(provider_settings_router)
    app.include_router(agent_runtime_router)

    # Experiment: standalone discovery page (no integration with existing features)
    EXPERIMENT_DIR = ROOT / 'prototypes' / 'live-leads-demo'

    def experiment_module(name):
        path = str(EXPERIMENT_DIR)
        if path not in sys.path:
            sys.path.insert(0, path)
        return importlib.import_module(name)

    @app.get('/experiment', include_in_schema=False)
    def experiment_page():
        return FileResponse(EXPERIMENT_DIR / 'index.html', media_type='text/html')

    @app.get('/experiment/app.js', include_in_schema=False)
    def experiment_script():
        return FileResponse(EXPERIMENT_DIR / 'app.js', media_type='text/javascript')

    @app.get('/experiment/app.css', include_in_schema=False)
    def experiment_style():
        return FileResponse(EXPERIMENT_DIR / 'app.css', media_type='text/css')

    @app.post('/experiment/api/search', include_in_schema=False)
    async def experiment_search(request: Request):
        try:
            length = int(request.headers.get('content-length', '0'))
            if not 0 < length <= 4096:
                return error(400, 'invalid_input', 'Body must be between 1 and 4096 bytes.')
            body = await request.json()
            query = body.get('query', '')
            provider = body.get('provider', 'groq')
            if not isinstance(query, str) or not 3 <= len(query.strip()) <= 240:
                return error(400, 'invalid_input', 'Enter a search between 3 and 240 characters.')
            query = ' '.join(query.split())
        except Exception:
            return error(400, 'invalid_input', 'Invalid request body.')

        try:
            research_agent = experiment_module('research_agent')
        except Exception:
            return error(503, 'experiment_unavailable', 'Experiment modules are unavailable.')

        if provider == 'groq':
            if os.environ.get('VSPH_GROQ_FREE_PLAN_CONFIRMED') != '1':
                return error(503, 'groq_not_confirmed', 'Confirm Free plan in Groq Console and set VSPH_GROQ_FREE_PLAN_CONFIRMED=1 in .env.')
            key = os.environ.get('GROQ_API_KEY')
            if not key:
                return error(503, 'groq_key_missing', 'Set GROQ_API_KEY in .env.')
            try:
                groq_search = experiment_module('groq_search')
            except ModuleNotFoundError:
                return error(503, 'groq_sdk_missing', 'Install experiment dependency: uv pip install groq.')
            try:
                content, _, usage = groq_search.search(query, key, research=True)
                businesses = research_agent.parse_report(content)
                inspected, skipped = 0, 0
                note = ' · Search-reported candidates; review source evidence.'
                if os.environ.get('VSPH_DEMO_WEBSITE_RESEARCH') == '1':
                    try:
                        inspected, skipped = research_agent.enrich_candidates(businesses)
                    except Exception:
                        note += ' Website inspection unavailable.'
                return JSONResponse({
                    'businesses': businesses,
                    'inspected': inspected,
                    'skipped': skipped,
                    'note': note,
                    'usage': usage,
                })
            except groq_search.SearchError as exc:
                return error(429 if 'HTTP 429' in str(exc) else 502, 'groq_error', str(exc))
            except research_agent.ReportError as exc:
                return error(502, 'groq_parse_error', str(exc))
        else:
            provider_search = experiment_module('provider_search')
            search_fn = provider_search.PROVIDERS.get(provider)
            if search_fn is None:
                return error(400, 'invalid_provider', f'Unknown provider: {provider}')
            key_name = provider_search.PROVIDER_KEYS.get(provider)
            key = os.environ.get(key_name) if key_name else None
            if not key:
                return error(503, 'key_missing', f'Set {key_name} in .env.')
            try:
                report, usage = search_fn(query, key)
                businesses = research_agent.parse_report(json.dumps(report))
                note = f' · {provider_search.PROVIDER_LABELS[provider]}; candidates not independently verified.'
                return JSONResponse({
                    'businesses': businesses,
                    'inspected': 0,
                    'skipped': 0,
                    'note': note,
                    'usage': usage,
                })
            except provider_search.ProviderSearchError as exc:
                return error(502, 'provider_error', str(exc))
            except research_agent.ReportError as exc:
                return error(502, 'parse_error', str(exc))

    dist = ROOT / 'frontend' / 'dist'
    if dist.is_dir():
        @app.get('/preview', include_in_schema=False)
        def preview():
            return FileResponse(dist / 'index.html', media_type='text/html')

        app.mount('/', StaticFiles(directory=dist, html=True), name='frontend')
    else:
        @app.get('/')
        def missing_frontend():
            return error(503, 'frontend_not_built', 'Build frontend with npm run build')
    return app
