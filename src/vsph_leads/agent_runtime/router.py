"""Experiment routes: /experiment/agent page + API using the new runtime (Phase 7)."""
import os
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, JSONResponse
from starlette.concurrency import run_in_threadpool

WEB = Path(__file__).resolve().parents[3] / 'prototypes' / 'agent-runtime' / 'web'

router = APIRouter()


def _error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        {'error': {'code': code, 'message': message, 'correlation_id': str(uuid4())}}, status_code=status
    )


def _env() -> dict[str, str]:
    root = Path(__file__).resolve().parents[3]
    env: dict[str, str] = {}
    path = root / '.env'
    if path.exists():
        for line in path.read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            key, _, value = line.partition('=')
            env[key.strip()] = value.strip()
    return {**env, **os.environ}


@router.get('/experiment/agent', include_in_schema=False)
def agent_page():
    return FileResponse(WEB / 'index.html', media_type='text/html')


@router.get('/experiment/agent/app.js', include_in_schema=False)
def agent_script():
    return FileResponse(WEB / 'app.js', media_type='text/javascript')


@router.get('/experiment/agent/app.css', include_in_schema=False)
def agent_style():
    return FileResponse(WEB / 'app.css', media_type='text/css')


@router.post('/experiment/agent/api/search')
async def agent_search(request: Request):
    try:
        body = await request.json()
    except Exception:
        return _error(422, 'invalid_input', 'JSON body required')
    if not isinstance(body, dict):
        return _error(422, 'invalid_input', 'JSON object required')
    query = body.get('query')
    provider_name = body.get('provider', 'groq')
    mode = body.get('mode', 'native')
    if not isinstance(query, str) or not 3 <= len(query.strip()) <= 240:
        return _error(422, 'invalid_input', 'Enter a public business search between 3 and 240 characters.')
    if not isinstance(provider_name, str) or not isinstance(mode, str) or mode not in ('native', 'json'):
        return _error(422, 'invalid_input', 'Provider and mode must be valid')

    # Lazy imports keep Playwright/provider code out of app startup.
    from .contracts import ProviderError, RunLimits
    from .flow import run_discovery
    from .providers import PROVIDERS, build_provider
    from .search import SearxngSearch

    if provider_name not in PROVIDERS:
        return _error(422, 'invalid_input', 'Unknown provider')
    from .live import local_runtime_allowed, _configuration

    env = _env()
    if not local_runtime_allowed(request):
        return _error(503, 'live_search_disabled', 'Live discovery is local only.')
    configured, selected_model, _, key, reason = await run_in_threadpool(_configuration, request, env)
    key_name = PROVIDERS[provider_name]['key_env']
    if configured == provider_name:
        if reason:
            return _error(503, 'live_search_disabled', 'Selected provider is not configured.')
        runtime_env = {key_name: key} if key else {}
        model = selected_model
    else:
        runtime_env = {key_name: env.get(key_name, '')} if key_name else {}
        model = None
        if not key_name or not runtime_env[key_name]:
            return _error(503, 'live_search_disabled', 'Configure this provider before running live research.')
    try:
        provider = build_provider(provider_name, runtime_env, model=model, mode=mode)
        search = SearxngSearch(env.get('SEARXNG_URL', 'http://127.0.0.1:8888'))
        # Sync Playwright and blocking HTTP must run off the event loop.
        result = await run_in_threadpool(
            run_discovery,
            query, provider, provider_name, provider.model, search,
            limits=RunLimits(max_steps=32, max_tool_calls=40),
        )
    except ValueError as exc:
        return _error(422, 'invalid_input', 'Provider or model configuration is invalid.')
    except ProviderError as exc:
        return _error(502, 'provider_error', 'The provider could not complete this request.')
    except OSError as exc:
        return _error(502, 'search_unavailable', f'Search backend unavailable: {type(exc).__name__}')
    return result.model_dump(mode='json')
