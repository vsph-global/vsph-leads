"""Review queue and per-opportunity human review; local session/CSRF middleware owns auth."""
from uuid import NAMESPACE_URL, uuid5

from fastapi import APIRouter, HTTPException, Query, Request

from .contracts import OpportunityIdRead, ReviewPage, ReviewRead, ReviewRequest

router = APIRouter(prefix='/api/companies', tags=['review-collections'])


@router.get('/{company_id}/opportunity', response_model=OpportunityIdRead)
def company_opportunity(company_id: str, req: Request):
    """The deterministic website-modernization opportunity id for a company."""
    opportunity_id = str(uuid5(NAMESPACE_URL, f'vsph:qualification:{company_id}:website-modernization'))
    if not req.app.state.reviews.opportunity_in_scope(company_id, opportunity_id):
        raise HTTPException(404)
    return {'opportunity_id': opportunity_id}


@router.post('/{company_id}/opportunities/{opportunity_id}/review',
             response_model=ReviewRead, status_code=201)
def save_review(company_id: str, opportunity_id: str, request: ReviewRequest,
                req: Request):
    try:
        return req.app.state.reviews.save_review(company_id, opportunity_id, request)
    except LookupError as exc:
        raise HTTPException(404) from exc
    except ValueError as exc:
        raise HTTPException(409) from exc


@router.get('/{company_id}/opportunities/{opportunity_id}/review', response_model=ReviewRead)
def current_review(company_id: str, opportunity_id: str, req: Request):
    try:
        review = req.app.state.reviews.get_review(company_id, opportunity_id)
    except LookupError as exc:
        raise HTTPException(404) from exc
    if review is None:
        raise HTTPException(404)
    return review


@router.get('/{company_id}/reviews', response_model=ReviewPage)
def list_reviews(company_id: str, req: Request,
                 limit: int = Query(50, ge=1, le=100),
                 offset: int = Query(0, ge=0, le=10000)):
    try:
        items, total = req.app.state.reviews.list_reviews(company_id, limit, offset)
    except LookupError as exc:
        raise HTTPException(404) from exc
    except ValueError as exc:
        raise HTTPException(422) from exc
    return ReviewPage(items=items, total=total, limit=limit, offset=offset)
