from fastapi import APIRouter, HTTPException, Query, Request
from .contracts import AuditPage, AuditRead, AuditRequest, ObservationRead

router = APIRouter(prefix='/api/companies',tags=['http-audit'])

@router.get('/{company_id}/audits',response_model=AuditPage)
def history(company_id: str, request: Request, limit: int=Query(10,ge=1,le=20), offset: int=Query(0,ge=0,le=10000)):
    try:
        return request.app.state.audit.history(company_id,limit,offset)
    except LookupError:
        raise HTTPException(404)

@router.post('/{company_id}/audits',response_model=AuditRead)
def run(company_id: str, spec: AuditRequest, request: Request):
    try:
        return request.app.state.audit.run(company_id,spec)
    except LookupError:
        raise HTTPException(404)
    except ValueError:
        raise HTTPException(409)

@router.get('/{company_id}/audits/{audit_id}/evidence/{evidence_id}',response_model=ObservationRead)
def evidence(company_id: str,audit_id: str,evidence_id: str,request: Request):
    try:
        return request.app.state.audit.get_evidence(company_id,audit_id,evidence_id)
    except (LookupError,ValueError):
        raise HTTPException(404)
