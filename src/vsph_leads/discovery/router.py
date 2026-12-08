from fastapi import APIRouter, HTTPException, Query, Request
from .contracts import CompanyPage, CompanyRead, ImportResult, Seed

from .source import SourceRequest, SourceResult

router = APIRouter(prefix='/api/companies', tags=['discovery'])


@router.post('/import', response_model=ImportResult)
def import_seed(seed: Seed, request: Request):
    return request.app.state.discovery.import_seed(seed)


@router.post('/discover', response_model=SourceResult)
def discover(source: SourceRequest, request: Request):
    return request.app.state.discovery.discover(source)


@router.get('', response_model=CompanyPage)
def search(request: Request, q: str = Query('', max_length=200), limit: int = Query(50, ge=1, le=100),
           offset: int = Query(0, ge=0, le=10000)):
    return request.app.state.discovery.search(q, limit, offset)


@router.get('/{company_id}', response_model=CompanyRead)
def get(company_id: str, request: Request):
    business = request.app.state.discovery.get(company_id)
    if business is None:
        raise HTTPException(404, 'Company not found')
    return business
