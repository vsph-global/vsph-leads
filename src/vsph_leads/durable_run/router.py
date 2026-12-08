"""Local API seam; the existing application middleware owns Host/Origin/CSRF."""
import time

from fastapi import APIRouter, Header, HTTPException, Query, Request
from fastapi.responses import StreamingResponse

from .contracts import DraftPage, RunPage, RunRead, SaveDraftRequest, StartRunRequest
from .service import DraftInvalid, RunConflict

router = APIRouter(prefix='/api/durable', tags=['durable-run'])
STREAM_SECONDS = 30


def _not_found() -> HTTPException:
    return HTTPException(404, 'Resource not found')


@router.post('/drafts', status_code=201)
def save_draft(body: SaveDraftRequest, request: Request):
    try:
        return request.app.state.durable_run.save_draft(body)
    except DraftInvalid as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get('/drafts/{draft_id}')
def get_draft(draft_id: str, request: Request):
    try:
        return request.app.state.durable_run.get_draft(draft_id)
    except LookupError as exc:
        raise _not_found() from exc


@router.get('/companies/{company_id}/drafts', response_model=DraftPage)
def list_drafts(company_id: str, request: Request,
                limit: int = Query(20, ge=1, le=100),
                offset: int = Query(0, ge=0, le=10000)):
    try:
        items, total = request.app.state.durable_run.list_drafts(company_id, limit, offset)
    except LookupError as exc:
        raise _not_found() from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return DraftPage(items=items, total=total, limit=limit, offset=offset)


@router.post('/drafts/{draft_id}/runs', response_model=RunRead, status_code=202)
def start_run(draft_id: str, body: StartRunRequest, request: Request):
    try:
        return request.app.state.durable_run.start(draft_id, body)
    except LookupError as exc:
        raise _not_found() from exc
    except RunConflict as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get('/runs/{run_id}', response_model=RunRead)
def get_run(run_id: str, request: Request):
    try:
        return request.app.state.durable_run.get_run(run_id)
    except LookupError as exc:
        raise _not_found() from exc


@router.get('/companies/{company_id}/runs', response_model=RunPage)
def list_runs(company_id: str, request: Request,
              limit: int = Query(20, ge=1, le=100),
              offset: int = Query(0, ge=0, le=10000)):
    try:
        items, total = request.app.state.durable_run.list_runs(company_id, limit, offset)
    except LookupError as exc:
        raise _not_found() from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return RunPage(items=items, total=total, limit=limit, offset=offset)


@router.post('/runs/{run_id}/cancel', response_model=RunRead)
def cancel_run(run_id: str, request: Request):
    try:
        return request.app.state.durable_run.cancel(run_id)
    except LookupError as exc:
        raise _not_found() from exc


@router.get('/runs/{run_id}/events')
def events(run_id: str, request: Request, after: int = Query(0, ge=0, le=1000000),
           last_event_id: str | None = Header(None, alias='Last-Event-ID')):
    service = request.app.state.durable_run
    cursor = after
    if last_event_id and last_event_id.isdigit():
        cursor = max(cursor, int(last_event_id))
    try:
        service.events(run_id, cursor)
    except LookupError as exc:
        raise _not_found() from exc

    def stream():
        position = cursor
        deadline = time.monotonic() + STREAM_SECONDS
        while True:
            batch = service.events(run_id, position)
            for event in batch.items:
                yield (f'id: {event.sequence}\nevent: {event.event_type}\n'
                       f'data: {event.model_dump_json()}\n\n')
                position = event.sequence
            if batch.terminal:
                yield 'event: end\ndata: {}\n\n'
                return
            if time.monotonic() >= deadline:
                return
            time.sleep(0.1)

    return StreamingResponse(stream(), media_type='text/event-stream',
                             headers={'Cache-Control': 'no-store',
                                      'X-Accel-Buffering': 'no'})
