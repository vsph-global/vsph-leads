"""Feature-local API seam; production app retains its Host/Origin/CSRF middleware."""
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints

from .adapters import Provider, ProviderFailure
from .service import Mode, SettingsService, Source, Status


class SafeRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def wrapped(request: Request):
            try:
                return await handler(request)
            except OSError:
                return failure(503, "service_unavailable")
            except RequestValidationError:
                return failure(422, 'invalid_input')
            except ProviderFailure as exc:
                status = {'request_rejected': 422, 'invalid_model_id': 422, 'local_policy': 403, 'execution_denied': 403,
                          'model_not_found': 404, 'credential_store_unavailable': 503,
                          'service_unavailable': 503}.get(exc.code, 409)
                return failure(status, exc.code)
        return wrapped


def failure(status: int, code: str) -> JSONResponse:
    return JSONResponse({'error': {'code': code, 'message': 'Provider settings operation failed; check configuration and authorization.',
                                   'correlation_id': str(uuid4())}}, status_code=status,
                        headers={'Cache-Control': 'no-store'})


class Input(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)


class Configure(Input):
    provider: Provider
    credential_source: Source | None = None
    endpoint: Annotated[str, StringConstraints(max_length=256)] | None = None
    tool_mode: Mode | None = None


class Activate(Input):
    provider: Provider


class Credential(Input):
    key: SecretStr = Field(min_length=1, max_length=2048)


class Select(Input):
    model_id: Annotated[str, StringConstraints(min_length=1, max_length=200)]


class Confirm(Input):
    confirmed: bool


router = APIRouter(prefix='/api/provider-settings', tags=['provider-settings'], route_class=SafeRoute)


def service(request: Request) -> SettingsService:
    return request.app.state.provider_settings


@router.get('', response_model=Status)
def status(request: Request):
    return service(request).status()


@router.put('', response_model=Status)
def configure(data: Configure, request: Request):
    return service(request).configure(data.provider, credential_source=data.credential_source, endpoint=data.endpoint, tool_mode=data.tool_mode)


@router.post('/activate', response_model=Status)
def activate(data: Activate, request: Request):
    return service(request).activate(data.provider)


@router.post('/clear', response_model=Status)
def clear(data: Confirm, request: Request):
    if not data.confirmed:
        raise ProviderFailure('execution_denied')
    return service(request).clear()


@router.put('/credential', response_model=Status)
def credential(data: Credential, request: Request):
    return service(request).set_credential(data.key.get_secret_value())


@router.post('/credential/remove', response_model=Status)
def remove(data: Confirm, request: Request):
    if not data.confirmed:
        raise ProviderFailure('execution_denied')
    return service(request).remove_credential()


@router.post('/discover', response_model=Status)
def discover(data: Confirm, request: Request):
    return service(request).discover(data.confirmed)


@router.put('/model', response_model=Status)
def select(data: Select, request: Request):
    return service(request).select_model(data.model_id)


@router.post('/preflight', response_model=Status)
def preflight(data: Confirm, request: Request):
    return service(request).preflight(data.confirmed)
