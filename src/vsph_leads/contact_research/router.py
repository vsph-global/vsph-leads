"""Read-only contact page; execution goes through the durable run endpoints."""
from fastapi import APIRouter, HTTPException, Query, Request

from .contracts import ContactPage

router = APIRouter(prefix='/api/companies', tags=['contact-research'])


@router.get('/{company_id}/contacts', response_model=ContactPage)
def contacts(company_id: str, request: Request,
             limit: int = Query(50, ge=1, le=100),
             offset: int = Query(0, ge=0, le=10000)):
    try:
        return request.app.state.contacts.page(company_id, limit, offset)
    except LookupError as exc:
        raise HTTPException(404) from exc
    except ValueError as exc:
        raise HTTPException(422) from exc
