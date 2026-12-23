from contextlib import asynccontextmanager
from pathlib import Path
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
from .agent_runtime.live import router as live_discovery_router
from .agent_runtime.site_review import router as site_review_router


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
        # The sample document must not connect to any API or outside service.
        # Normal local workspace resources retain the existing same-origin CSP.
        connect = "'none'" if request.url.path.rstrip('/') == '/preview' else "'self'"
        response.headers['Content-Security-Policy'] = f"default-src 'self'; script-src 'self'; style-src 'self'; connect-src {connect}; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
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

    app.include_router(live_discovery_router)
    app.include_router(site_review_router)

    @app.get('/experiment', include_in_schema=False)
    def experiment_page():
        # Existing bookmarks lead to Hardik's standalone workbench.
        from fastapi.responses import RedirectResponse
        return RedirectResponse('/experiment/agent', status_code=307)

    @app.post('/experiment/api/search', include_in_schema=False)
    def experiment_search():
        return error(410, 'legacy_discovery_retired',
            'The old discovery backend was retired. Use Live business discovery in Discover.')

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
