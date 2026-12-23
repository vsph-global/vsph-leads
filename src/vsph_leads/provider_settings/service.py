"""Provider settings application service. Persist nonsecret configuration only."""
from contextlib import contextmanager
from collections.abc import Callable
from datetime import datetime, timezone
import os
from pathlib import Path
import tempfile
from time import monotonic, sleep
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .adapters import Adapter, Capability, CLOUD_PROVIDERS, ENDPOINT, ErrorCode, Evidence, Model, valid_model_id, Preflight, Provider, ProviderFailure, Transport, validate_endpoint
from .credentials import CredentialStore, WindowsCredentialStore, environment_key, validate_key
from .native import NativeTransport

Source = Literal['store', 'environment', 'session']
Mode = Literal['native', 'json']
MAX_SETTINGS = 1024 * 1024


class ProviderProfile(BaseModel):
    """Nonsecret preferences for a previously configured provider."""
    model_config = ConfigDict(extra='forbid')
    credential_source: Source | None = None
    endpoint: Literal['http://127.0.0.1:11434'] | None = None
    selected_model: str | None = None
    tool_mode: Mode = 'native'
    # Preserve only local Ollama's model list across provider switches.
    local_models: list[Model] = Field(default_factory=list, max_length=5000)


CredentialStatus = Literal['not_applicable', 'present', 'missing', 'unavailable']


class SavedProvider(BaseModel):
    provider: Provider
    credential_source: Source | None
    credential_status: CredentialStatus
    selected_model: str | None
    tool_mode: Mode


class Settings(BaseModel):
    model_config = ConfigDict(extra='forbid')
    schema_version: Literal[1] = 1
    revision: int = 0
    provider: Provider | None = None
    credential_source: Source | None = None
    endpoint: Literal['http://127.0.0.1:11434'] | None = None
    selected_model: str | None = None
    tool_mode: Mode = 'native'
    models: list[Model] = Field(default_factory=list, max_length=5000)
    discovery_status: Literal['not_run', 'ok', 'empty', 'error'] = 'not_run'
    discovery_evidence: Evidence | None = None
    last_discovery: datetime | None = None
    preflight: Preflight | None = None
    last_preflight: datetime | None = None
    error_code: ErrorCode | None = None
    profiles: dict[Provider, ProviderProfile] = Field(default_factory=dict)


class Status(Settings):
    profiles: dict[Provider, ProviderProfile] = Field(default_factory=dict, exclude=True)
    saved_providers: list[SavedProvider] = Field(default_factory=list)
    credential_status: CredentialStatus
    configuration_state: Literal['unconfigured', 'configured', 'credential_unavailable']
    model_available: bool | None = None
    execution_eligible: bool = False
    live_inference_authorized: Literal[False] = False
    metadata_requests_authorized: bool
    credential_store_supported: bool = os.name == 'nt'


def _now() -> datetime:
    return datetime.now(timezone.utc)


@contextmanager
def _lock(path: Path):
    """Serialize CLI and API updates to the same workspace across processes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a+b') as handle:
        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            handle.write(b'0')
            handle.flush()
        deadline = monotonic() + 2
        while True:
            try:
                if os.name == 'nt':
                    import msvcrt
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except (OSError, BlockingIOError):
                if monotonic() >= deadline:
                    raise ProviderFailure('service_unavailable') from None
                sleep(0.025)
        try:
            yield
        finally:
            if os.name == 'nt':
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


class SettingsService:
    def __init__(self, path: Path, store: CredentialStore, transport: Transport, *,
                 store_factory: Callable[[str], CredentialStore] | None = None):
        self.path = path
        self.store = store
        self._store_factory = store_factory
        self.transport = transport
        # Session keys stay in server memory, never in JSON, browser storage
        # or DB backups. An OS-vault implementation namespaces persisted keys.
        self._session_keys: dict[str, str] = {}

    def _store_for(self, provider: str) -> CredentialStore:
        if self._store_factory is not None:
            return self._store_factory(provider)
        if isinstance(self.store, WindowsCredentialStore):
            return WindowsCredentialStore(self.path, provider)
        return self.store

    def _locked(self):
        return _lock(self.path.with_suffix(self.path.suffix + '.lock'))

    def _read(self) -> Settings:
        try:
            with self.path.open('rb') as handle:
                data = handle.read(MAX_SETTINGS + 1)
            if len(data) > MAX_SETTINGS:
                raise ProviderFailure('malformed_response')
            return Settings.model_validate_json(data)
        except FileNotFoundError:
            return Settings()
        except (OSError, ValidationError):
            raise ProviderFailure('service_unavailable') from None

    @staticmethod
    def _profiles(settings: Settings) -> dict[Provider, ProviderProfile]:
        # Active legacy settings are migrated on the next write.
        profiles = dict(settings.profiles)
        if settings.provider is not None:
            profiles[settings.provider] = ProviderProfile(
                credential_source=settings.credential_source, endpoint=settings.endpoint,
                selected_model=settings.selected_model, tool_mode=settings.tool_mode,
                local_models=[m for m in settings.models if m.locality == 'reported_local']
                    if settings.provider == 'ollama' else [])
        return profiles

    @staticmethod
    def _restore(previous: Settings, provider: Provider, profile: ProviderProfile) -> Settings:
        return Settings(revision=previous.revision, provider=provider,
            credential_source=profile.credential_source, endpoint=profile.endpoint,
            selected_model=profile.selected_model, tool_mode=profile.tool_mode,
            models=profile.local_models, profiles=SettingsService._profiles(previous))

    def _write(self, settings: Settings) -> Settings:
        settings = settings.model_copy(update={'revision': settings.revision + 1, 'profiles': self._profiles(settings)})
        raw = settings.model_dump_json().encode('utf-8')
        if len(raw) > MAX_SETTINGS:
            raise ProviderFailure('malformed_response')
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as handle:
                temporary = Path(handle.name)
                handle.write(raw)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
        except OSError:
            raise ProviderFailure('service_unavailable') from None
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
        return settings

    def _key_for(self, provider: Provider | None, source: Source | None) -> str | None:
        if provider not in CLOUD_PROVIDERS:
            return None
        try:
            key = (environment_key(provider) if source == 'environment'
                   else self._store_for(provider).get() if source == 'store'
                   else self._session_keys.get(provider) if source == 'session' else None)
            if key and (key.lower().startswith(('your-', 'your_')) or 'placeholder' in key.lower()):
                return None
            return validate_key(key) if key is not None else None
        except Exception:
            raise ProviderFailure('credential_store_unavailable') from None

    def _key(self, settings: Settings) -> str | None:
        return self._key_for(settings.provider, settings.credential_source)

    def _credential_status(self, provider: Provider | None, source: Source | None) -> CredentialStatus:
        if provider not in CLOUD_PROVIDERS:
            return 'not_applicable'
        try:
            return 'present' if self._key_for(provider, source) else 'missing'
        except ProviderFailure:
            return 'unavailable'

    def _status(self, settings: Settings) -> Status:
        credential = self._credential_status(settings.provider, settings.credential_source)
        profiles = self._profiles(settings)
        saved = [
            SavedProvider(provider=provider, credential_source=profile.credential_source,
                credential_status=credential if provider==settings.provider else
                    self._credential_status(provider, profile.credential_source),
                selected_model=profile.selected_model, tool_mode=profile.tool_mode)
            for provider, profile in sorted(profiles.items())
        ]
        state = ('unconfigured' if settings.provider is None else
                 'credential_unavailable' if settings.provider in CLOUD_PROVIDERS and credential != 'present' else 'configured')
        available = None
        if settings.selected_model and settings.discovery_status in ('ok', 'empty'):
            available = any(m.model_id == settings.selected_model for m in settings.models)
        local_model = settings.provider != 'ollama' or any(m.model_id == settings.selected_model and
            m.locality == 'reported_local' for m in settings.models)
        return Status(**settings.model_dump(exclude={'profiles'}), saved_providers=saved,
                      credential_status=credential, configuration_state=state,
                      model_available=available, metadata_requests_authorized=(self.transport.evidence == 'mocked' or
                          isinstance(self.transport, NativeTransport) and self.transport.allow_metadata),
                      execution_eligible=(self.transport.evidence == 'actual' and state == 'configured'
                          and bool(settings.selected_model) and local_model))

    def status(self) -> Status:
        with self._locked():
            return self._status(self._read())

    def configure(self, provider: Provider, *, credential_source: Source | None = None,
                  endpoint: str | None = None, tool_mode: Mode | None = None) -> Status:
        if tool_mode not in (None, 'native', 'json'):
            raise ProviderFailure('request_rejected')
        if provider in CLOUD_PROVIDERS:
            if credential_source not in ('environment', 'store', 'session') or endpoint is not None:
                raise ProviderFailure('request_rejected')
        elif provider == 'ollama':
            if credential_source is not None or endpoint is None:
                raise ProviderFailure('request_rejected')
            validate_endpoint(endpoint)
        else:
            raise ProviderFailure('request_rejected')
        with self._locked():
            previous = self._read()
            profile = self._profiles(previous).get(provider, ProviderProfile())
            tool_mode = tool_mode or profile.tool_mode
            if (previous.provider, previous.credential_source, previous.endpoint) == (provider, credential_source, endpoint):
                return self._status(self._write(previous.model_copy(update={'tool_mode': tool_mode,
                    'preflight': None, 'last_preflight': None, 'error_code': None})))
            profile = profile.model_copy(update={'credential_source':credential_source,
                'endpoint':endpoint, 'tool_mode':tool_mode})
            return self._status(self._write(self._restore(previous, provider, profile)))

    def activate(self, provider: Provider) -> Status:
        """Explicitly switch to a saved provider without a network request."""
        with self._locked():
            previous = self._read()
            if previous.provider == provider:
                return self._status(previous)
            profile = self._profiles(previous).get(provider)
            if profile is None:
                raise ProviderFailure('request_rejected')
            return self._status(self._write(self._restore(previous, provider, profile)))

    def clear(self) -> Status:
        """Deselect configuration; explicit credential removal is a separate action."""
        with self._locked():
            previous = self._read()
            return self._status(self._write(Settings(revision=previous.revision, profiles=self._profiles(previous))))

    def _credential_change(self, value: str | None) -> Status:
        with self._locked():
            settings = self._read()
            if settings.provider not in CLOUD_PROVIDERS or settings.credential_source not in ('store', 'session'):
                raise ProviderFailure('request_rejected')
            # Invalidate old evidence before changing the secret; preserve a chosen model ID
            # so replacing credentials does not force the user through model selection again.
            settings = self._write(Settings(revision=settings.revision, provider=settings.provider,
                credential_source=settings.credential_source, selected_model=settings.selected_model,
                tool_mode=settings.tool_mode, profiles=self._profiles(settings)))
            try:
                if settings.credential_source == 'session':
                    if value is None:
                        self._session_keys.pop(settings.provider, None)
                    else:
                        self._session_keys[settings.provider] = value
                else:
                    vault = self._store_for(settings.provider)
                    if value is None:
                        vault.remove()
                    else:
                        vault.set(value)
            except Exception:
                raise ProviderFailure('credential_store_unavailable') from None
            return self._status(settings)

    def set_credential(self, value: str) -> Status:
        return self._credential_change(validate_key(value))

    def remove_credential(self) -> Status:
        return self._credential_change(None)

    def _adapter(self, settings: Settings) -> Adapter:
        if settings.provider is None:
            raise ProviderFailure('request_rejected')
        return Adapter(settings.provider, self.transport, key=self._key(settings), endpoint=settings.endpoint or ENDPOINT)

    def discover(self, confirmed: bool) -> Status:
        if confirmed is not True:
            raise ProviderFailure('execution_denied')
        with self._locked():
            settings = self._read()
            settings = settings.model_copy(update={'models': [], 'discovery_status': 'error',
                'last_discovery': _now(), 'discovery_evidence': self.transport.evidence,
                'preflight': None, 'last_preflight': None, 'error_code': None})
            try:
                models = list(self._adapter(settings).discover())
                settings = settings.model_copy(update={'models': models, 'discovery_status': 'ok' if models else 'empty'})
            except ProviderFailure as exc:
                settings = settings.model_copy(update={'error_code': exc.code})
            return self._status(self._write(settings))

    def select_model(self, model_id: str) -> Status:
        with self._locked():
            settings = self._read()
            if not settings.provider:
                raise ProviderFailure('request_rejected')
            if not valid_model_id(settings.provider, model_id):
                raise ProviderFailure('invalid_model_id')
            model = next((m for m in settings.models if m.model_id == model_id), None)
            # Manual cloud model IDs support providers with no public model catalog.
            # Local Ollama still requires a known local install; do not suggest a cloud daemon tag.
            if settings.provider == 'ollama' and (not model or model.locality != 'reported_local'):
                raise ProviderFailure('local_policy')
            return self._status(self._write(settings.model_copy(update={'selected_model': model_id,
                'preflight': None, 'last_preflight': None, 'error_code': None})))

    def preflight(self, confirmed: bool) -> Status:
        if confirmed is not True:
            raise ProviderFailure('execution_denied')
        with self._locked():
            settings = self._read()
            if not settings.selected_model:
                raise ProviderFailure('model_not_found')
            previous = settings
            settings = settings.model_copy(update={'preflight': None, 'last_preflight': _now(), 'error_code': None,
                'models': [], 'discovery_status': 'error', 'last_discovery': _now(), 'discovery_evidence': self.transport.evidence})
            try:
                if self.transport.evidence == 'mocked':
                    adapter = self._adapter(settings)
                    models = list(adapter.discover())
                    settings = settings.model_copy(update={'models': models, 'discovery_status': 'ok' if models else 'empty'})
                    result = adapter.probe(settings.selected_model)
                else:
                    # The same provider transport used by Live Discovery is tested,
                    # not a different API path. This action is explicit and bounded.
                    if not getattr(self.transport, 'allow_inference', False):
                        raise ProviderFailure('execution_denied')
                    result = self._runtime_probe(settings)
                    # No discovery was performed by this connection test.
                    settings = settings.model_copy(update={'models': previous.models,
                        'discovery_status': previous.discovery_status,
                        'last_discovery': previous.last_discovery,
                        'discovery_evidence': previous.discovery_evidence})
                settings = settings.model_copy(update={'preflight': result})
            except ProviderFailure as exc:
                settings = previous.model_copy(update={'error_code': exc.code, 'preflight': None, 'last_preflight': _now()})
            return self._status(self._write(settings))

    def runtime_configuration(self) -> tuple[Provider | None, str | None, Mode, str | None, str | None]:
        """Take an immutable server-side snapshot without exposing the key to API responses."""
        with self._locked():
            settings = self._read()
            return self._runtime_configuration(settings)

    def _runtime_configuration(self, settings: Settings):
        if settings.provider is None:
            return None, None, settings.tool_mode, None, ('provider_cleared' if settings.revision else 'provider_not_configured')
        if not settings.selected_model:
            return settings.provider, None, settings.tool_mode, None, 'model_not_selected'
        if settings.provider == 'ollama':
            if not any(m.model_id == settings.selected_model and m.locality == 'reported_local'
                       for m in settings.models):
                return settings.provider, settings.selected_model, settings.tool_mode, None, 'local_model_unavailable'
            return settings.provider, settings.selected_model, settings.tool_mode, None, None
        try:
            key = self._key(settings)
        except ProviderFailure:
            return settings.provider, settings.selected_model, settings.tool_mode, None, 'credential_unavailable'
        return settings.provider, settings.selected_model, settings.tool_mode, key, None if key else 'credential_unavailable'

    def _runtime_probe(self, settings: Settings) -> Preflight:
        from ..agent_runtime.contracts import ModelRequest, ProviderError, RunLimits, ToolSpec, provider_failure_reason
        from ..agent_runtime.providers import build_provider, PROVIDERS
        provider, model, mode, key, reason = self._runtime_configuration(settings)
        if reason:
            raise ProviderFailure('credential_unavailable' if reason == 'credential_unavailable' else 'model_not_found')
        env = {PROVIDERS[provider]['key_env']: key} if key else {}
        try:
            adapter = build_provider(provider, env, model=model, mode=mode)
            # Limit synthetic probes independently of the live research limits.
            if hasattr(adapter, 'timeout'):
                adapter.timeout = min(adapter.timeout, 15)
            if hasattr(adapter, 'max_tokens'):
                adapter.max_tokens = 256
            schema = {'type': 'object', 'properties': {'ok': {'type': 'boolean'}},
                      'required': ['ok'], 'additionalProperties': False}
            tool = ToolSpec(name='check', description='Synthetic connectivity check', input_schema=schema)
            request = ModelRequest(model=model, messages=[{'role': 'user',
                'content': 'Call the check tool with argument ok=true. Do not answer with text.'}],
                tools=[tool], step=1, limits=RunLimits(max_steps=1, max_tool_calls=1))
            response = adapter.complete(request)
            matched = (len(response.actions) == 1 and response.actions[0].tool == 'check'
                and response.actions[0].args == {'ok': True})
            capability = Capability('supported' if matched else 'unknown', 'tested', 'actual')
            # This check validates one actual synthetic tool-call response only.
            return Preflight(model, Capability(), capability, Capability(), None, None)
        except ProviderError as exc:
            # Use the runtime's shared bounded transport classifier. No raw
            # provider response or credential is included in status or disk.
            code = provider_failure_reason(exc)
            errors: dict[str, ErrorCode] = {
                'provider_auth_failed': 'authentication_failed',
                'provider_permission_denied': 'permission_denied',
                'provider_model_not_found': 'model_not_found',
                'provider_request_invalid': 'request_rejected',
                'provider_rate_limited': 'rate_limited',
                'provider_timeout': 'timeout',
                'provider_connection_failed': 'service_unavailable',
                'provider_unavailable': 'service_unavailable',
                'provider_response_invalid': 'malformed_response',
            }
            raise ProviderFailure(errors.get(code, 'provider_error')) from None
        except TimeoutError:
            raise ProviderFailure('timeout') from None
        except OSError:
            raise ProviderFailure('service_unavailable') from None
        except ValueError:
            raise ProviderFailure('request_rejected') from None


def service_for(workspace_db: Path) -> SettingsService:
    db = workspace_db.resolve()
    path = db.with_name(db.name + '.provider-settings.json')
    return SettingsService(path, WindowsCredentialStore(path), NativeTransport(allow_metadata=True, allow_inference=True))
