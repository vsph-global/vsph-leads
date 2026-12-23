"""A small, explicit, public homepage observation for a saved live business.

This is a point-in-time static check, not a rendered accessibility audit,
verified ownership claim, lead score, or sales recommendation.
"""
from datetime import datetime, timezone
from http.client import HTTPException as TransportError
from urllib.parse import urlsplit, urlunsplit

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict

from .net import get_public
from ..http_audit.checks import Page


router = APIRouter(prefix='/api/companies', tags=['live website check'])


class EmptyRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')


def check_homepage(url: str) -> dict:
    observed = datetime.now(timezone.utc).isoformat()
    parts = urlsplit(url)
    # Check just the homepage, not tracking parameters or deeper paths.
    homepage = urlunsplit((parts.scheme, parts.netloc, '/', '', ''))
    result = dict(status='unavailable', observed_at=observed, source_url=homepage, findings=[])

    def finding(label: str, status: str, detail: str):
        result['findings'].append(dict(label=label, status=status, detail=detail))

    try:
        response = get_public(homepage, max_bytes=524288, timeout=15)
    except (ValueError, OSError, TransportError):
        finding('Website response', 'unknown', 'Could not retrieve a safe public response.')
        return result
    result['source_url'] = response.url
    if response.status in (401, 403, 429, 451):
        result['status'] = 'blocked'
        finding('Website response', 'unknown', f'The server returned HTTP {response.status}.')
        return result
    finding('Website response', 'pass' if 200 <= response.status < 300 else 'finding',
            f'Homepage returned HTTP {response.status}.')
    if not 200 <= response.status < 300:
        return result
    finding('HTTPS', 'pass' if response.url.startswith('https://') else 'finding',
            'The final homepage uses HTTPS.' if response.url.startswith('https://')
            else 'The final homepage uses plain HTTP.')
    result['status'] = 'partial'
    if not response.headers.get('content-type', '').lower().startswith(('text/html', 'application/xhtml+xml')):
        finding('Page metadata', 'unknown', 'The response was not an HTML document.')
        return result
    if response.truncated:
        finding('Page metadata', 'unknown', 'The response exceeded the bounded observation size.')
        return result
    page = Page()
    try:
        page.feed(response.body.decode('utf-8', errors='replace'))
        page.close()
    except (ValueError, RecursionError):
        finding('Page metadata', 'unknown', 'The HTML could not be parsed reliably.')
        return result
    if not page.html or not page.body:
        finding('Page metadata', 'unknown', 'The response did not contain a complete HTML page.')
        return result
    fields = [
        ('Page title', any(title.strip() for title in page.title)),
        ('Meta description', any(desc.strip() for desc in page.description)),
        ('Mobile viewport hint', page.viewport),
    ]
    for label, present in fields:
        finding(label, 'pass' if present else 'finding',
                'Present in retrieved HTML.' if present else 'Not found in retrieved HTML.')
    result['status'] = 'completed'
    return result


@router.post('/{company_id}/live-website-check')
def live_website_check(company_id: str, body: EmptyRequest, request: Request):
    company = request.app.state.discovery.get(company_id)
    if company is None:
        raise HTTPException(404, 'Business not found')
    details = company.source_details
    websites = {obs.website_url for obs in (details.observations if details else [])
                if obs.source_id == 'live_public_web_v1' and obs.policy_version == 'live-public-v1'
                and obs.website_url}
    if len(websites) != 1 or (details and details.website_resolution == 'ambiguous'):
        raise HTTPException(409, 'The business needs one unambiguous public website before checking.')
    return check_homepage(websites.pop())
