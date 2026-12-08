"""Overview GET endpoint; register in the existing protected local application."""
from fastapi import APIRouter, HTTPException, Request

from .contracts import OverviewRead

router = APIRouter(prefix='/api/overview', tags=['overview'])


@router.get('', response_model=OverviewRead)
def overview(request: Request) -> OverviewRead:
    try:
        return request.app.state.overview.read()
    except (ValueError, LookupError) as exc:
        raise HTTPException(503, 'Stored overview data is unavailable') from exc
