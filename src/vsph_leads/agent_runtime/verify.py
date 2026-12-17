"""Field-level evidence verification for discovered leads (Phase 8)."""
import re
from urllib.parse import urlsplit

from .contracts import Evidence
from .flow import Lead


def _norm(value: str) -> str:
    return re.sub(r'[^a-z0-9]+', ' ', value.lower()).strip()


def _host(url: str | None) -> str:
    if not url:
        return ''
    host = (urlsplit(url).hostname or '').lower()
    return host.removeprefix('www.')


def _payload_text(value) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return ' '.join(_payload_text(v) for v in value.values())
    if isinstance(value, list):
        return ' '.join(_payload_text(v) for v in value)
    return ''


def evidence_text(evidence: Evidence) -> str:
    return f'{evidence.excerpt} {_payload_text(evidence.payload)}'


def _name_supported(name: str, text: str) -> bool:
    norm_name = _norm(name)
    if not norm_name:
        return False
    norm_text = _norm(text)
    if norm_name in norm_text:
        return True
    tokens = [t for t in norm_name.split() if len(t) >= 3]
    if not tokens:
        return False
    words = set(norm_text.split())
    return sum(1 for t in tokens if t in words) / len(tokens) >= 0.6


def _website_support(website: str, source_evidence: list[Evidence], all_evidence: list[Evidence]) -> list[str]:
    host = _host(website)
    if not host:
        return []
    norm_host = _norm(host)
    ids = []
    for e in source_evidence:
        if _host(e.source_url) == host or norm_host in _norm(evidence_text(e)):
            ids.append(e.id)
    if ids:
        return ids
    for e in all_evidence:
        if _host(e.source_url) == host:
            ids.append(e.id)
    return ids


def verify_leads(final: dict | None, evidence: list[Evidence]) -> tuple[list[Lead], int]:
    """Keep only leads whose source URL, name and website are backed by tool evidence."""
    if not isinstance(final, dict) or not isinstance(final.get('leads'), list):
        return [], 0
    by_url: dict[str, list[Evidence]] = {}
    for item in evidence:
        if item.source_url:
            by_url.setdefault(item.source_url, []).append(item)
    leads: list[Lead] = []
    rejected = 0
    seen: set[tuple[str, str]] = set()
    for raw in final['leads']:
        if not isinstance(raw, dict):
            rejected += 1
            continue
        try:
            lead = Lead.model_validate({
                'name': raw.get('name'),
                'website': raw.get('website') or None,
                'source_url': raw.get('source_url'),
                'notes': raw.get('notes') or '',
            })
        except Exception:
            rejected += 1
            continue
        source_evidence = by_url.get(lead.source_url, [])
        if not source_evidence:
            rejected += 1
            continue
        if lead.website and not lead.website.startswith(('http://', 'https://')):
            rejected += 1
            continue
        name_ids = [e.id for e in source_evidence if _name_supported(lead.name, evidence_text(e))]
        if not name_ids:
            rejected += 1
            continue
        website_ids = [e.id for e in source_evidence] if lead.website and _host(lead.website) == _host(lead.source_url) else []
        if lead.website and not website_ids:
            website_ids = _website_support(lead.website, source_evidence, evidence)
        if lead.website and not website_ids:
            rejected += 1
            continue
        field_evidence = {
            'name': name_ids,
            'source_url': [e.id for e in source_evidence],
        }
        if lead.website:
            field_evidence['website'] = website_ids
        lead.field_evidence = field_evidence
        key = (lead.name.strip().lower(), (lead.website or '').strip().lower())
        if key in seen:
            continue
        seen.add(key)
        leads.append(lead)
    leads.sort(key=lambda lead: (lead.name.lower(), lead.website or ''))
    return leads, rejected
