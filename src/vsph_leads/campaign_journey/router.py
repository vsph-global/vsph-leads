"""Loopback campaign API, protected by existing application middleware."""
import asyncio
import time

from fastapi import APIRouter, Header, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from .configuration import CampaignDraftRequest, CampaignPreview
from .service import CampaignDetail, DraftEdit, DraftPage, EventBatch, RunPage, SkillLaunch
from .store import CampaignConflict, CampaignInvalid, CampaignRunRead, DraftRead, QueueRequest

router = APIRouter(prefix='/api/campaigns', tags=['campaigns'])
STREAM_SECONDS = 30


def invoke(action, *args):
    try:
        return action(*args)
    except LookupError as exc:
        raise HTTPException(404, 'Campaign resource not found') from exc
    except CampaignConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except (CampaignInvalid, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post('/preview', response_model=CampaignPreview)
def preview(body: CampaignDraftRequest, request: Request):
    return invoke(request.app.state.campaigns.preview, body)


@router.post('/drafts', response_model=DraftRead, status_code=201)
def create_draft(body: CampaignDraftRequest, request: Request):
    return invoke(request.app.state.campaigns.store.create_draft, body)


@router.get('/drafts', response_model=DraftPage)
def list_drafts(request: Request, limit: int = Query(20, ge=1, le=100),
                offset: int = Query(0, ge=0, le=10000)):
    return invoke(request.app.state.campaigns.list_drafts, limit, offset)


@router.get('/drafts/{draft_id}', response_model=DraftRead)
def get_draft(draft_id: str, request: Request):
    return invoke(request.app.state.campaigns.store.get_draft, draft_id)


@router.put('/drafts/{draft_id}', response_model=DraftRead)
def edit_draft(draft_id: str, body: DraftEdit, request: Request):
    return invoke(request.app.state.campaigns.store.edit_draft, draft_id, body.expected_revision, body.request)


@router.post('/drafts/{draft_id}/launch', response_model=CampaignRunRead, status_code=202)
def launch(draft_id: str, body: QueueRequest, request: Request):
    return invoke(request.app.state.campaigns.launch, draft_id, body)


@router.post('/launch', response_model=CampaignRunRead, status_code=202)
def launch_skill(body: SkillLaunch, request: Request):
    return invoke(request.app.state.campaigns.launch_skill, body)


@router.get('/runs', response_model=RunPage)
def list_runs(request: Request, limit: int = Query(20, ge=1, le=100),
              offset: int = Query(0, ge=0, le=10000)):
    return invoke(request.app.state.campaigns.list_runs, limit, offset)


@router.get('/runs/{run_id}', response_model=CampaignDetail)
def detail(run_id: str, request: Request):
    return invoke(request.app.state.campaigns.detail, run_id)


@router.post('/runs/{run_id}/cancel', response_model=CampaignRunRead)
def cancel(run_id: str, request: Request):
    return invoke(request.app.state.campaigns.cancel, run_id)


@router.get('/runs/{run_id}/event-page', response_model=EventBatch)
def event_page(run_id: str, request: Request, after: int = Query(0, ge=0, le=1000000),
               limit: int = Query(200, ge=1, le=500)):
    return invoke(request.app.state.campaigns.events, run_id, after, limit)


@router.get('/runs/{run_id}/events')
def events(run_id: str, request: Request, after: int = Query(0, ge=0, le=1000000),
           last_event_id: str | None = Header(None, alias='Last-Event-ID')):
    service = request.app.state.campaigns
    cursor = after
    if last_event_id is not None:
        if not last_event_id.isascii() or not last_event_id.isdigit() or len(last_event_id) > 7:
            raise HTTPException(422, 'Invalid event cursor')
        cursor = max(cursor, int(last_event_id))
    invoke(service.events, run_id, cursor)

    async def stream():
        position = cursor
        deadline = time.monotonic() + STREAM_SECONDS
        while not await request.is_disconnected():
            batch = await run_in_threadpool(service.events, run_id, position)
            for event in batch.items:
                yield f'id: {event.sequence}\nevent: campaign\ndata: {event.model_dump_json()}\n\n'
                position = event.sequence
            if batch.terminal and position >= batch.last_sequence:
                yield 'event: end\ndata: {}\n\n'
                return
            if position < batch.last_sequence:
                continue
            if time.monotonic() >= deadline:
                return
            await asyncio.sleep(0.2)

    return StreamingResponse(stream(), media_type='text/event-stream',
                             headers={'Cache-Control': 'no-store', 'X-Accel-Buffering': 'no'})
