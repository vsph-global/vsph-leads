"""Provider settings application service. Persist nonsecret configuration only."""
from contextlib import contextmanager
from datetime import datetime, timezone
import os
from pathlib import Path
import tempfile
from time import monotonic, sleep
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .adapters import Adapter, ENDPOINT, ErrorCode, Evidence, Model, Preflight, Provider, ProviderFailure, Transport, validate_endpoint
from .credentials import CredentialStore, WindowsCredentialStore, environment_key, validate_key
from .native import NativeTransport

Source = Literal['store', 'environment']
MAX_SETTINGS = 1024 * 1024


class Settings(BaseModel):
    model_config = ConfigDict(extra='forbid')
    schema_version: Literal[1] = 1
    revision: int = 0
    provider: Provider | None = None
    credential_source: Source | None = None
    endpoint: Literal['http://127.0.0.1:11434'] | None = None
    selected_model: str | None = None
    models: list[Model] = Field(default_factory=list, max_length=5000)
    discovery_status: Literal['not_run', 'ok', 'empty', 'error'] = 'not_run'
    discovery_evidence: Evidence | None = None
    last_discovery: datetime | None = None
    preflight: Preflight | None = None
    last_preflight: datetime | None = None
    error_code: ErrorCode | None = None


class Status(Settings):
    credential_status: Literal['not_applicable', 'present', 'missing', 'unavailable']
    configuration_state: Literal['unconfigured', 'configured', 'credential_unavailable']
    model_available: bool | None = None
    execution_eligible: Literal[False] = False
    live_inference_authorized: Literal[False] = False
    metadata_requests_authorized: bool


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
    def __init__(self, path: Path, store: CredentialStore, transport: Transport):
        self.path = path
        self.store = store
        self.transport = transport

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

    def _write(self, settings: Settings) -> Settings:
        settings = settings.model_copy(update={'revision': settings.revision + 1})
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

    def _key(self, settings: Settings) -> str | None:
        if settings.provider != 'openai':
            return None
        try:
            key = (environment_key() if settings.credential_source == 'environment'
                   else self.store.get() if settings.credential_source == 'store' else None)
            return validate_key(key) if key is not None else None
        except Exception:
            raise ProviderFailure('credential_store_unavailable') from None

    def _status(self, settings: Settings) -> Status:
        credential: Literal['not_applicable', 'present', 'missing', 'unavailable'] = 'not_applicable'
        if settings.provider == 'openai':
            try:
                credential = 'present' if self._key(settings) else 'missing'
            except ProviderFailure:
                credential = 'unavailable'
        state = ('unconfigured' if settings.provider is None else
                 'credential_unavailable' if settings.provider == 'openai' and credential != 'present' else 'configured')
        available = None
        if settings.selected_model and settings.discovery_status in ('ok', 'empty'):
            available = any(m.model_id == settings.selected_model for m in settings.models)
        return Status(**settings.model_dump(), credential_status=credential, configuration_state=state,
                      model_available=available, metadata_requests_authorized=(self.transport.evidence == 'mocked' or
                          isinstance(self.transport, NativeTransport) and self.transport.allow_metadata))

    def status(self) -> Status:
        with self._locked():
            return self._status(self._read())

    def configure(self, provider: Provider, *, credential_source: Source | None = None,
                  endpoint: str | None = None) -> Status:
        if provider == 'openai':
            if credential_source not in ('environment', 'store') or endpoint is not None:
                raise ProviderFailure('request_rejected')
        elif provider == 'ollama':
            if credential_source is not None or endpoint is None:
                raise ProviderFailure('request_rejected')
            validate_endpoint(endpoint)
        else:
            raise ProviderFailure('request_rejected')
        with self._locked():
            return self._status(self._write(Settings(revision=self._read().revision, provider=provider,
                credential_source=credential_source, endpoint=endpoint)))

    def clear(self) -> Status:
        """Deselect configuration; explicit credential removal is a separate action."""
        with self._locked():
            return self._status(self._write(Settings(revision=self._read().revision)))

    def _credential_change(self, value: str | None) -> Status:
        with self._locked():
            settings = self._read()
            if settings.provider != 'openai' or settings.credential_source != 'store':
                raise ProviderFailure('request_rejected')
            # Invalidate old evidence before changing the secret. A store failure must not
            # leave prior capability evidence attached to a possibly changed credential.
            settings = self._write(Settings(revision=settings.revision, provider='openai', credential_source='store'))
            try:
                if value is None:
                    self.store.remove()
                else:
                    self.store.set(value)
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
            model = next((m for m in settings.models if m.model_id == model_id), None)
            if not model or settings.discovery_status != 'ok':
                raise ProviderFailure('model_not_found')
            if settings.provider == 'ollama' and model.locality != 'reported_local':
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
            settings = settings.model_copy(update={'preflight': None, 'last_preflight': _now(), 'error_code': None,
                'models': [], 'discovery_status': 'error', 'last_discovery': _now(), 'discovery_evidence': self.transport.evidence})
            try:
                adapter = self._adapter(settings)
                models = list(adapter.discover())
                settings = settings.model_copy(update={'models': models, 'discovery_status': 'ok' if models else 'empty'})
                result = adapter.probe(settings.selected_model)
                settings = settings.model_copy(update={'preflight': result})
            except ProviderFailure as exc:
                settings = settings.model_copy(update={'error_code': exc.code})
            return self._status(self._write(settings))


def service_for(workspace_db: Path) -> SettingsService:
    db = workspace_db.resolve()
    path = db.with_name(db.name + '.provider-settings.json')
    return SettingsService(path, WindowsCredentialStore(path), NativeTransport(
        allow_metadata=os.environ.get('VSPH_PROVIDER_METADATA_AUTHORIZED') == '1'))
