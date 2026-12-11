"""Local operations API; local session/CSRF middleware owns auth."""
from fastapi import APIRouter, HTTPException, Query, Request

from .contracts import (BackupResult, HealthView, RestoreResult, Schedule,
                        ScheduleCreate, ScheduleOccurrence)
from .service import OperationsService
router = APIRouter(prefix='/api/operations', tags=['operations'])


@router.get('/health', response_model=HealthView)
def health(request: Request):
    return request.app.state.operations.health()


@router.post('/backup', response_model=BackupResult)
def backup(request: Request, backup_dir: str = Query(..., min_length=1)):
    try:
        return request.app.state.operations.backup(backup_dir)
    except (OSError, ValueError) as exc:
        raise HTTPException(409, 'Backup could not be completed or validated') from exc


@router.post('/restore', response_model=RestoreResult)
def restore(request: Request, path: str = Query(..., min_length=1),
            confirm: bool = Query(False)):
    try:
        return request.app.state.operations.restore(path, confirm=confirm)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    except OSError as exc:
        raise HTTPException(409, 'Backup files unavailable or unsafe') from exc


@router.get('/schedules', response_model=list[Schedule])
def list_schedules(request: Request):
    return request.app.state.operations.list_schedules()


@router.post('/schedules', response_model=Schedule, status_code=201)
def create_schedule(request: Request, spec: ScheduleCreate):
    try:
        return request.app.state.operations.create_schedule(spec)
    except (LookupError, ValueError) as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get('/schedules/{schedule_id}', response_model=Schedule)
def get_schedule(request: Request, schedule_id: str):
    schedule = request.app.state.operations.get_schedule(schedule_id)
    if schedule is None:
        raise HTTPException(404, 'Schedule not found')
    return schedule


@router.post('/schedules/{schedule_id}/enable', response_model=Schedule)
def enable_schedule(request: Request, schedule_id: str):
    try:
        return request.app.state.operations.enable_schedule(schedule_id)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post('/schedules/{schedule_id}/disable', response_model=Schedule)
def disable_schedule(request: Request, schedule_id: str):
    try:
        return request.app.state.operations.disable_schedule(schedule_id)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post('/schedules/run-due', response_model=dict[str, int])
def run_due_schedules(request: Request):
    processed = request.app.state.operations.run_due_schedules()
    return {'processed': processed}


@router.get('/schedules/{schedule_id}/history', response_model=list[ScheduleOccurrence])
def schedule_history(request: Request, schedule_id: str, limit: int = Query(50, ge=1, le=100)):
    if request.app.state.operations.get_schedule(schedule_id) is None:
        raise HTTPException(404, 'Schedule not found')
    return request.app.state.operations.schedule_history(schedule_id, limit)
