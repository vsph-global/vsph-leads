"""Local API seam; existing application middleware owns Host/Origin/CSRF."""
from fastapi import APIRouter, Request

from .registry import DraftRequest, PlanPreview, Skill, preview, registry

router = APIRouter(prefix='/api/research-skills', tags=['skill-draft'])


@router.get('', response_model=list[Skill])
def list_skills():
    return registry()


@router.post('/preview', response_model=PlanPreview)
def preview_draft(draft: DraftRequest, request: Request):
    return preview(draft, request.app.state.discovery.get)
