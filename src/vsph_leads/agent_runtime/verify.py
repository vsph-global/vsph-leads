"""Field-level evidence verification for discovered leads (Phase 8)."""
import re
import unicodedata
from urllib.parse import urlsplit

from .contracts import Evidence
from .flow import Lead

OPTIONAL_FIELDS = (
    'location', 'phone', 'email', 'person', 'role', 'linkedin', 'instagram', 'size',
)


def _norm(value: str) -> str:
    return re.sub(r'[^\w]+', ' ', unicodedata.normalize('NFKC', value).casefold().replace('_',' ')).strip()


def _digits(value: str) -> str:
    return re.sub(r'\D', '', value)


def _host(url: str | None) -> str:
    if not url:
        return ''
    try:
        parts = urlsplit(url)
        if parts.scheme not in ('http', 'https'):
            return ''
        return (parts.hostname or '').casefold().removeprefix('www.')
    except ValueError:
        return ''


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


def _text_supported(value: str, text: str) -> bool:
    norm_value = _norm(value)
    return bool(norm_value and f' {norm_value} ' in f' {_norm(text)} ')


def _name_supported(name: str, text: str) -> bool:
    return _text_supported(name, text)


def _website_support(website: str, name: str, source_evidence: list[Evidence], all_evidence: list[Evidence],
                     shared_source: bool) -> list[str]:
    host = _host(website)
    if not host:
        return []
    # A visited host alone is not proof that a different searched business
    # owns it. Require an explicit link from an unambiguous source, or the
    # full business name observed on that candidate website itself.
    linked = re.compile(r'(?<![\w.-])(?:www\.)?' + re.escape(host) + r'(?![\w.-])', re.I)
    if not shared_source:
        ids = [e.id for e in source_evidence
               if _host(e.source_url) == host or linked.search(evidence_text(e))]
        if ids:
            return ids
    source_urls = {e.source_url for e in source_evidence}
    return [e.id for e in all_evidence
            if _host(e.source_url) == host and _name_supported(name, evidence_text(e))
            and not (shared_source and e.source_url in source_urls)]


def _field_support(field: str, value: str, evidence: list[Evidence]) -> list[str]:
    if field == 'phone':
        digits = _digits(value)
        if len(digits) < 7:
            return []
        return [e.id for e in evidence if any(
            _digits(candidate) == digits for candidate in re.findall(
                r'(?<!\d)\+?\d[\d ().-]{5,}\d(?!\d)', evidence_text(e)))]
    if field == 'email':
        needle = value.strip().lower()
        if '@' not in needle:
            return []
        email = re.compile(r'(?<![\w.+-])' + re.escape(needle) + r'(?![\w+-]|\.[\w])', re.I)
        return [e.id for e in evidence if email.search(evidence_text(e))]
    if field in ('linkedin', 'instagram'):
        allowed = 'linkedin.com' if field == 'linkedin' else 'instagram.com'
        host = _host(value)
        if not value.startswith(('http://', 'https://')) or not (host == allowed or host.endswith('.' + allowed)):
            return []
        needle = value.strip().lower().rstrip('/')
        social = re.compile(re.escape(needle) + r'/?(?![\w/?&=.%+-])', re.I)
        return [e.id for e in evidence if social.search(evidence_text(e))]
    if field == 'location':
        return [e.id for e in evidence if _text_supported(value, evidence_text(e))]
    if field in ('person', 'role', 'size'):
        return [e.id for e in evidence if _text_supported(value, evidence_text(e))]
    return []


def verify_leads(final: dict | None, evidence: list[Evidence], limit: int = 50) -> tuple[list[Lead], int]:
    """Keep leads whose core fields are evidence-backed; drop unsupported optional fields."""
    if type(limit) is not int or not 1 <= limit <= 50:
        raise ValueError('Requested lead count must be between 1 and 50.')
    if not isinstance(final, dict) or not isinstance(final.get('leads'), list):
        return [], 0
    by_url: dict[str, list[Evidence]] = {}
    for item in evidence:
        if item.source_url:
            by_url.setdefault(item.source_url, []).append(item)
    leads: list[Lead] = []
    rejected = 0
    seen: set[tuple[str, str]] = set()
    names_by_source: dict[str, set[str]] = {}
    names_by_host: dict[str, set[str]] = {}
    for raw in final['leads']:
        if isinstance(raw, dict) and isinstance(raw.get('name'), str) and isinstance(raw.get('source_url'), str):
            if not any(_name_supported(raw['name'], evidence_text(e)) for e in by_url.get(raw['source_url'], [])):
                continue
            normalized = _norm(raw['name'])
            names_by_source.setdefault(raw['source_url'], set()).add(normalized)
            names_by_host.setdefault(_host(raw['source_url']), set()).add(normalized)
            if isinstance(raw.get('website'), str) and _host(raw['website']):
                names_by_host.setdefault(_host(raw['website']), set()).add(normalized)
    for raw in final['leads']:
        if not isinstance(raw, dict):
            rejected += 1
            continue
        payload = {key: raw.get(key) or None for key in OPTIONAL_FIELDS}
        payload.update({
            'name': raw.get('name'),
            'website': raw.get('website') or None,
            'source_url': raw.get('source_url'),
            'notes': raw.get('notes') or '',
        })
        try:
            lead = Lead.model_validate(payload)
        except Exception:
            rejected += 1
            continue
        source_evidence = by_url.get(lead.source_url, [])
        if not source_evidence:
            rejected += 1
            continue
        if lead.website and not _host(lead.website):
            rejected += 1
            continue
        name_ids = [e.id for e in source_evidence if _name_supported(lead.name, evidence_text(e))]
        if not name_ids:
            rejected += 1
            continue
        shared_source = len(names_by_source.get(lead.source_url, set())) > 1
        website_ids = _website_support(lead.website, lead.name, source_evidence, evidence, shared_source) if lead.website else []
        if lead.website and not website_ids:
            rejected += 1
            continue
        field_evidence = {
            'name': name_ids,
            'source_url': [e.id for e in source_evidence],
        }
        if lead.website:
            field_evidence['website'] = website_ids
        source_host, website_host = _host(lead.source_url), _host(lead.website)
        related = []
        for item in evidence:
            if item.source_url == lead.source_url and not shared_source:
                related.append(item)
            elif website_host and _host(item.source_url) == website_host:
                # A shared directory host is not its listed businesses' site.
                # For separate pages on that host, require the identity itself.
                unique_site = len(names_by_host.get(website_host, ())) <= 1
                if unique_site and not (shared_source and item.source_url == lead.source_url):
                    related.append(item)
                elif _name_supported(lead.name, evidence_text(item)) and item.source_url != lead.source_url:
                    related.append(item)
        for field in OPTIONAL_FIELDS:
            value = getattr(lead, field)
            if not value:
                continue
            ids = _field_support(field, value, related)
            if ids:
                field_evidence[field] = ids
            else:
                setattr(lead, field, None)
        lead.field_evidence = field_evidence
        key = (lead.name.strip().lower(), (lead.website or '').strip().lower())
        if key in seen:
            continue
        seen.add(key)
        leads.append(lead)
    leads.sort(key=lambda lead: (lead.name.lower(), lead.website or ''))
    return leads[:limit], rejected
