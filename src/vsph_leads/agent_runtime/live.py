"""Local-only entry point for the main Discover workspace."""
import ipaddress
from threading import Event, Lock
from dataclasses import dataclass, field
import re
from time import monotonic
from uuid import UUID, uuid4
from urllib.parse import urlsplit
from datetime import timezone

from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool

from .router import _env, _error
from .contracts import ProviderError, provider_failure_reason, PROVIDER_FAILURE_REASONS
from .flow import DEFAULT_LIVE_LEADS, MAX_LIVE_LEADS
from .verify import public_evidence

router = APIRouter()
_live_job = Lock()
_PROXIED_HEADERS = (
    'forwarded', 'x-forwarded-for', 'x-forwarded-host', 'x-forwarded-proto',
    'x-real-ip', 'cf-connecting-ip',
)
_PUBLIC_FIELDS = ('name', 'location', 'phone', 'email', 'person', 'role', 'size')
_LINK_FIELDS = ('source_url', 'website', 'linkedin', 'instagram')


def local_runtime_allowed(request: Request) -> bool:
    """Loopback client, without redirected proxy identity; middleware handles CSRF."""
    try:
        local_peer = request.client is not None and ipaddress.ip_address(request.client.host).is_loopback
    except ValueError:
        return False
    return bool(local_peer and not any(name in request.headers for name in _PROXIED_HEADERS))


def _configuration(request: Request, env: dict[str, str]):
    from .providers import PROVIDERS
    if not local_runtime_allowed(request):
        return None, None, 'native', None, 'local_only'
    from ..provider_settings.adapters import ProviderFailure
    try:
        provider, model, mode, key, reason = request.app.state.provider_settings.runtime_configuration()
    except (ProviderFailure, OSError):
        return None, None, 'native', None, 'settings_unavailable'
    # Keep the existing Groq .env setup usable when no explicit provider has
    # been configured. Never silently fall back after a selection or failure.
    if provider is None and reason == 'provider_not_configured' and env.get('GROQ_API_KEY', '').strip():
        key = env['GROQ_API_KEY'].strip()
        if not key.lower().startswith(('your-', 'your_')) and 'placeholder' not in key.lower():
            return 'groq', PROVIDERS['groq']['model'], 'native', key, None
    return provider, model, mode, key, reason


def _browser_link(value: str | None) -> str | None:
    if not value or len(value) > 2048 or any(c.isspace() or ord(c)<32 or c == '\\' for c in value):
        return None
    try:
        parts = urlsplit(value)
        host = (parts.hostname or '').casefold().rstrip('.')
        if parts.scheme not in ('https', 'http') or not host or parts.username is not None or parts.password is not None or parts.port not in (None, 80 if parts.scheme == 'http' else 443):
            return None
        if (host == 'localhost' or host.endswith(('.localhost', '.local', '.internal')) or '.' not in host
                or not re.fullmatch(r'[a-z0-9.-]+', host)
                or all(re.fullmatch(r'(?:[0-9]+|0x[0-9a-f]+)', part) for part in host.split('.'))):
            return None
        try:
            if not ipaddress.ip_address(host).is_global:
                return None
        except ValueError:
            pass
        return value
    except ValueError:
        return None


def _run_live(query, env, provider_name, model, mode, limit, cancel):
    from .contracts import RunLimits
    from .flow import run_discovery
    from .providers import build_provider
    from .search import SearxngSearch

    provider = build_provider(provider_name, env, model=model, mode=mode)
    # A larger requested result needs space for up to 50 verified JSON rows.
    # This changes only this explicit live run, not connection probes or the
    # legacy experiment, and does not retry or switch providers.
    if limit > 15 and hasattr(provider, 'max_tokens'):
        provider.max_tokens = max(provider.max_tokens, 8192)
    search = SearxngSearch(env.get('SEARXNG_URL', 'http://127.0.0.1:8888'))
    return run_discovery(query, provider, provider_name, provider.model, search,
        limits=RunLimits(max_steps=32, max_tool_calls=40), limit=limit, cancel=cancel)


_cache_lock = Lock()
_CACHE_SECONDS = 1800
_CACHE_RUNS = 16


def _cache(request):
    # Caller holds _cache_lock. Separate workspaces / app instances never
    # share ephemeral results; no models, credentials or raw traces are held.
    cache = getattr(request.app.state, 'live_results', None)
    if cache is None:
        cache = request.app.state.live_results = {}
    for run_id, record in list(cache.items()):
        if monotonic() - record['created'] >= _CACHE_SECONDS:
            cache.pop(run_id)
    return cache


# Only request UUIDs and transient cancellation flags are retained here.
# Pending tombstones handle a cancel that arrives before its search request.
_request_lock = Lock()
_REQUEST_TTL = 300
_MAX_REQUESTS = 128


@dataclass
class _Control:
    request_id: str
    state: str = 'active'
    signal: Event = field(default_factory=Event)
    updated: float = field(default_factory=monotonic)


def _request_id(value):
    if not isinstance(value, str) or len(value) != 36:
        return None
    try:
        parsed = UUID(value)
        return value if parsed.version == 4 and str(parsed) == value else None
    except ValueError:
        return None


def _controls(request):
    # Caller holds _request_lock; each app/workspace has isolated request IDs.
    records = getattr(request.app.state, 'live_requests', None)
    if records is None:
        records = request.app.state.live_requests = {}
    for key, control in list(records.items()):
        if control.state != 'active' and monotonic() - control.updated >= _REQUEST_TTL:
            records.pop(key)
    return records


def _make_room(records):
    if len(records) >= _MAX_REQUESTS:
        inactive = [r for r in records.values() if r.state != 'active']
        if not inactive:
            return False
        records.pop(min(inactive, key=lambda r:r.updated).request_id)
    return True


def _register(request, request_id):
    with _request_lock:
        records = _controls(request)
        existing = records.get(request_id)
        if existing is not None:
            if existing.state != 'pending':
                return None, 'duplicate_request'
            existing.state = 'active'
            existing.updated = monotonic()
            return existing, None
        if not _make_room(records):
            return None, 'live_search_busy'
        control = _Control(request_id)
        records[request_id] = control
        return control, None


def _cancelled():
    return {'status':'cancelled','reason':'cancelled','leads':[]}


def _finish_request(request, control, response, run_id=None, record=None):
    # Linearization: an acknowledged cancel wins until this lock is acquired.
    # Do not create or evict a result cache entry for a cancelled request.
    with _request_lock:
        if control.signal.is_set():
            response = _cancelled()
        elif run_id and record is not None:
            with _cache_lock:
                cache = _cache(request)
                while len(cache) >= _CACHE_RUNS:
                    cache.pop(next(iter(cache)))
                cache[run_id] = record
        control.state = 'finished'
        control.updated = monotonic()
        return response


def _execute_live(request, query, env, provider, model, mode, limit, control):
    def finish(response, run_id=None, record=None):
        return _finish_request(request, control, response, run_id, record)
    if control.signal.is_set():
        return finish(_cancelled())
    if not _live_job.acquire(blocking=False):
        return finish(_error(429, 'live_search_busy', 'A live search is already running. Try again when it finishes.'))
    try:
        if control.signal.is_set():
            return finish(_cancelled())
        result = _run_live(query, env, provider, model, mode, limit, control.signal.is_set)
        if result.status == 'cancelled' or control.signal.is_set():
            return finish(_cancelled())
        if result.status != 'completed':
            reason = result.reason or ''
            if reason.startswith('provider_error: '):
                reason = provider_failure_reason(reason)
            elif reason not in PROVIDER_FAILURE_REASONS | {
                    'search_unavailable', 'search_no_results', 'hiring_evidence_missing', 'step_budget', 'tool_budget', 'no_progress', 'no_action', 'invalid_final'}:
                reason = 'live_search_failed'
            return finish({'status': 'failed', 'reason': reason, 'leads': []})
        leads = []
        verified = {}
        evidence = {item.id: item for item in result.evidence}
        key_secrets = tuple(value for name, value in env.items() if name.endswith('_API_KEY') and value)
        for lead in result.leads[:limit]:
            if control.signal.is_set():
                return finish(_cancelled())
            links = {name: _browser_link(getattr(lead, name)) for name in _LINK_FIELDS}
            if not links['source_url']:
                continue
            public = {**{name: getattr(lead, name) for name in _PUBLIC_FIELDS}, **links}
            fields = {}
            for name, value in public.items():
                if value:
                    fields[name] = [evidence[eid] for eid in lead.field_evidence.get(name, [])
                                    if eid in evidence and _browser_link(evidence[eid].source_url)]
            # Runtime verifies each field. Retain the verified evidence links,
            # not model notes, raw page text, credentials, or provider traces.
            # Human-readable excerpts are separately bounded and ephemeral.
            core = [e for e in fields.get('name', []) if e.source_url == links['source_url']]
            source = [e for e in fields.get('source_url', []) if e.source_url == links['source_url']]
            if not core or not source:
                continue
            for field in public:
                if field not in ('name', 'source_url') and not fields.get(field):
                    public[field] = None
            lead_id = uuid4().hex
            field_sources = {field: sorted({e.source_url for e in items})[:15]
                             for field, items in fields.items() if public.get(field) and items}
            excerpts = public_evidence(public, fields, field_sources, key_secrets)
            leads.append({**public, 'lead_id': lead_id, 'field_sources': field_sources, 'evidence': excerpts})
            verified[lead_id] = {**public, 'field_sources': field_sources,
                'observed_at': core[0].observed_at.astimezone(timezone.utc).isoformat()}
        run_id = str(uuid4())
        record = {'created': monotonic(), 'query': query, 'provider': result.provider,
                  'model': result.model, 'leads': verified}
        # Count only what the runtime actually observed. Proposed candidates are
        # final model rows, not all businesses on the public web. Verification
        # rejections exclude duplicates and the target cap. A separate boundary
        # rejection is a verified candidate whose public source cannot be exposed.
        summary = {}
        if result.proposed_count is not None:
            boundary_rejections = len(result.leads[:limit]) - len(leads)
            summary = {'proposed_count': result.proposed_count, 'verified_count': len(leads),
                       'rejected_count': result.rejected_leads + boundary_rejections,
                       'search_calls': sum(event.get('type') == 'TOOL_COMPLETED' and
                                           event.get('tool') == 'search_public' for event in result.events),
                       'stop_reason': 'model_finished'}
        return finish({'status': 'completed', 'reason': None, 'leads': leads, 'run_id': run_id,
                'provider': result.provider, 'model': result.model,
                'requested_count': limit, 'returned_count': len(leads), **summary}, run_id, record)
    except ProviderError as exc:
        return finish({'status': 'failed', 'reason': provider_failure_reason(exc), 'leads': []})
    except Exception:
        return finish(_error(502, 'live_search_failed', 'Live discovery could not complete. Try again later.'))
    finally:
        _live_job.release()


@router.get('/api/discovery/live')
def live_capability(request: Request):
    provider, model, _, _, reason = _configuration(request, _env())
    return {'enabled': reason is None, 'provider': provider, 'model': model, 'reason': reason}


@router.post('/api/discovery/live')
async def live_search(request: Request):
    from .providers import PROVIDERS
    if not local_runtime_allowed(request):
        return _error(403, 'local_only', 'Live discovery is only available in the local workspace.')
    try:
        body = await request.json()
    except ValueError:
        body = None
    if not isinstance(body, dict) or 'query' not in body or not set(body) <= {'query', 'limit', 'request_id'}:
        return _error(422, 'invalid_input', 'Enter a public business search between 3 and 240 characters.')
    query = body['query']
    if not isinstance(query, str) or not 3 <= len(query.strip()) <= 240:
        return _error(422, 'invalid_input', 'Enter a public business search between 3 and 240 characters.')
    limit = body.get('limit', DEFAULT_LIVE_LEADS)
    if type(limit) is not int or not 1 <= limit <= MAX_LIVE_LEADS:
        return _error(422, 'invalid_input', 'Choose a requested count between 1 and 50.')
    request_id = _request_id(body['request_id']) if 'request_id' in body else str(uuid4())
    if request_id is None:
        return _error(422, 'invalid_input', 'Invalid research request ID.')
    control, reason = _register(request, request_id)
    if control is None:
        return _error(409 if reason == 'duplicate_request' else 429, reason, 'Research request already exists or is busy.')
    if control.signal.is_set():
        return _finish_request(request, control, _cancelled())
    try:
        env = _env()
        provider, model, mode, key, reason = await run_in_threadpool(_configuration, request, env)
    except BaseException:
        _finish_request(request, control, None)
        raise
    if control.signal.is_set():
        return _finish_request(request, control, _cancelled())
    if reason:
        return _finish_request(request, control, _error(503, 'live_search_disabled', 'Select a provider, model and credential in Settings first.'))
    runtime_env = {'SEARXNG_URL': env.get('SEARXNG_URL', 'http://127.0.0.1:8888')}
    if key:
        runtime_env[PROVIDERS[provider]['key_env']] = key
    return await run_in_threadpool(_execute_live, request, query.strip(), runtime_env, provider, model, mode, limit, control)


@router.post('/api/discovery/live/cancel')
async def live_cancel(request: Request):
    if not local_runtime_allowed(request):
        return _error(403, 'local_only', 'Live research can only be cancelled in the local workspace.')
    try:
        body = await request.json()
    except ValueError:
        body = None
    request_id = _request_id(body.get('request_id')) if isinstance(body, dict) and set(body) == {'request_id'} else None
    if request_id is None:
        return _error(422, 'invalid_input', 'Invalid research request ID.')
    with _request_lock:
        records = _controls(request)
        control = records.get(request_id)
        if control is not None and control.state == 'finished':
            return {'status':'finished','request_id':request_id}
        if control is None:
            if not _make_room(records):
                return _error(429,'live_search_busy','Too many research requests. Try again shortly.')
            control = _Control(request_id, state='pending')
            records[request_id] = control
        control.signal.set()
        control.updated = monotonic()
    return {'status':'cancel_requested','request_id':request_id}


@router.post('/api/discovery/live/save')
async def live_save(request: Request):
    if not local_runtime_allowed(request):
        return _error(403, 'local_only', 'Live results can only be saved in the local workspace.')
    try:
        body = await request.json()
    except ValueError:
        body = None
    if not isinstance(body, dict) or set(body) != {'run_id', 'lead_ids'}:
        return _error(422, 'invalid_input', 'Select results from one live search.')
    run_id, ids = body['run_id'], body['lead_ids']
    if (not isinstance(run_id, str) or not 1 <= len(run_id) <= 64
            or not isinstance(ids, list) or not 1 <= len(ids) <= MAX_LIVE_LEADS
            or any(not isinstance(i, str) or not 1 <= len(i) <= 64 for i in ids)
            or len(set(ids)) != len(ids)):
        return _error(422, 'invalid_input', 'Select results from one live search.')
    with _cache_lock:
        record = _cache(request).get(run_id)
        if record is None:
            return _error(404, 'run_expired', 'The live result expired. Run the search again.')
        if any(i not in record['leads'] for i in ids):
            return _error(422, 'invalid_input', 'Select only results from this live search.')
        selected = [record['leads'][i] for i in ids]
    try:
        company_ids = await run_in_threadpool(request.app.state.discovery.import_live, run_id,
            record['query'], record['provider'], record['model'], selected)
    except Exception:
        return _error(502, 'save_failed', 'Selected leads could not be saved. Try again.')
    return {'company_ids': company_ids, 'saved': len(company_ids)}
