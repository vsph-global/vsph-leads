"""Stored opportunity reads and explicitly confirmed synthetic qualification."""
from fastapi import APIRouter, HTTPException, Query, Request

from .contracts import EvaluateRequest, Id, OpportunityPage, OpportunityRead
from .scoring import Outcome

router = APIRouter(prefix='/api', tags=['qualification'])


@router.post('/companies/{company_id}/opportunities', response_model=OpportunityRead)
def evaluate(company_id: Id, spec: EvaluateRequest, request: Request):
    try:
        return request.app.state.qualification.evaluate(company_id, spec)
    except LookupError as exc:
        raise HTTPException(404) from exc
    except ValueError as exc:
        raise HTTPException(409) from exc


@router.get('/opportunities', response_model=OpportunityPage)
def page(request: Request, company_id: Id | None = None, outcome: Outcome | None = None,
         limit: int = Query(25, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)):
    return request.app.state.qualification.page(company_id=company_id, outcome=outcome,
                                                limit=limit, offset=offset)


@router.get('/opportunities/{opportunity_id}', response_model=OpportunityRead)
def get(opportunity_id: Id, request: Request):
    try:
        return request.app.state.qualification.get(opportunity_id)
    except LookupError as exc:
        raise HTTPException(404) from exc


@router.get('/opportunities/{opportunity_id}/assessments', response_model=OpportunityPage)
def history(opportunity_id: Id, request: Request, limit: int = Query(25, ge=1, le=100),
            offset: int = Query(0, ge=0, le=10000)):
    try:
        request.app.state.qualification.get(opportunity_id)
        return request.app.state.qualification.page(opportunity_id=opportunity_id, history=True,
                                                     limit=limit, offset=offset)
    except LookupError as exc:
        raise HTTPException(404) from exc
