import re
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request

from .contracts import Comparison, SummaryPage

router = APIRouter(prefix='/api/search', tags=['search-compare'])
ID = re.compile(r'^[A-Za-z0-9_-]{1,80}$')


@router.get('', response_model=SummaryPage)
def search(request: Request, q: str = Query('', max_length=200),
           industry: str | None = Query(None, max_length=200),
           city: str | None = Query(None, max_length=200),
           region: str | None = Query(None, max_length=200),
           country: str | None = Query(None, max_length=200),
           website: Literal['candidate_unverified', 'not_discovered'] | None = None,
           sort: Literal['name', 'city', 'industry', 'country'] = 'name',
           limit: int = Query(25, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)):
    return request.app.state.search_compare.search(
        q=q, industry=industry, city=city, region=region, country=country,
        website=website, sort=sort, limit=limit, offset=offset)


@router.get('/compare', response_model=Comparison)
def compare(request: Request, ids: str = Query(..., min_length=1, max_length=200)):
    selected = ids.split(',')
    if not all(ID.fullmatch(company_id) for company_id in selected):
        raise HTTPException(422, 'Invalid company identifiers')
    try:
        return request.app.state.search_compare.compare(selected)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
