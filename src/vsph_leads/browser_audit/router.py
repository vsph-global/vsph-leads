from fastapi import APIRouter, HTTPException, Query, Request, Response
from .contracts import BrowserAuditRead, BrowserObservation, BrowserPage, BrowserRequest

router=APIRouter(prefix='/api/companies',tags=['browser-audit'])


@router.get('/{company_id}/browser-audits',response_model=BrowserPage)
def history(company_id: str,request: Request,limit: int=Query(10,ge=1,le=20),offset: int=Query(0,ge=0,le=10000)):
    try:
        return request.app.state.browser_audit.history(company_id,limit,offset)
    except LookupError:
        raise HTTPException(404)


@router.post('/{company_id}/browser-audits',response_model=BrowserAuditRead)
def run(company_id: str,spec: BrowserRequest,request: Request):
    try:
        return request.app.state.browser_audit.run(company_id,spec)
    except LookupError:
        raise HTTPException(404)
    except ValueError:
        raise HTTPException(409)
    except OSError:
        raise HTTPException(503)


@router.get('/{company_id}/browser-audits/{audit_id}/evidence/{evidence_id}',response_model=BrowserObservation)
def evidence(company_id: str,audit_id: str,evidence_id: str,request: Request):
    try:
        return request.app.state.browser_audit.get_evidence(company_id,audit_id,evidence_id)
    except (LookupError,ValueError):
        raise HTTPException(404)


@router.get('/{company_id}/browser-audits/{audit_id}/artifacts/{artifact_id}')
def artifact(company_id: str,audit_id: str,artifact_id: str,request: Request):
    try:
        data=request.app.state.browser_audit.get_artifact(company_id,audit_id,artifact_id)
    except (LookupError,ValueError,OSError):
        raise HTTPException(404)
    return Response(data,media_type='image/png',headers={'Content-Disposition':'inline; filename="capture.png"'})
