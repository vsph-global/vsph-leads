"""Field-level evidence verification for discovered leads (Phase 8)."""
import ipaddress
import re
import unicodedata
from urllib.parse import urlsplit

from .contracts import Evidence
from .flow import Lead, MAX_LIVE_LEADS

OPTIONAL_FIELDS = (
    'location', 'phone', 'email', 'person', 'role', 'linkedin', 'instagram', 'size',
)


def _norm(value: str) -> str:
    return re.sub(r'[^\w]+', ' ', unicodedata.normalize('NFKC', value).casefold().replace('_',' ')).strip()


def _digits(value: str) -> str:
    return re.sub(r'\D', '', value)


def _host(url: str | None) -> str:
    if not url or len(url) > 2048 or any(c.isspace() or ord(c) < 32 or c == '\\' for c in url):
        return ''
    try:
        parts = urlsplit(url)
        host = (parts.hostname or '').casefold().rstrip('.')
        if (parts.scheme not in ('http', 'https') or not host or parts.username is not None
                or parts.password is not None or parts.port not in (None, 80 if parts.scheme == 'http' else 443)
                or '.' not in host or host.endswith(('.localhost', '.local', '.internal'))
                or not re.fullmatch(r'[a-z0-9.-]+', host)
                or all(re.fullmatch(r'(?:[0-9]+|0x[0-9a-f]+)', part) for part in host.split('.'))):
            return ''
        try:
            if not ipaddress.ip_address(host).is_global:
                return ''
        except ValueError:
            pass
        return host.removeprefix('www.')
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


_FIELD_LENGTHS = {
    'location': 300, 'phone': 60, 'email': 200, 'person': 200, 'role': 200,
    'linkedin': 2048, 'instagram': 2048, 'size': 200, 'website': 2048, 'notes': 1000,
}


def _optional_text(raw: dict, field: str) -> str | None:
    value = raw.get(field)
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= _FIELD_LENGTHS[field]:
        return None
    return value.strip()


def _quality(lead: Lead) -> tuple[bool, bool, int]:
    """Prefer the independently supported own site and richer verified fields."""
    return (bool(lead.website and _host(lead.website) == _host(lead.source_url)),
            bool(lead.website), len(lead.field_evidence))


def _deduplicate(leads: list[Lead]) -> list[Lead]:
    # A single source and name support a single identity, even when the model
    # emitted both a valid website and a spurious alternative for it.
    identities: dict[tuple[str, str], Lead] = {}
    for lead in leads:
        key = (_norm(lead.name), lead.source_url)
        old = identities.get(key)
        if old is None or _quality(lead) > _quality(old):
            identities[key] = lead

    # A verified website may establish the same identity across two sources.
    # A missing/stripped website never forms this key: two unrelated clinics
    # with the same name and different sources must not be conflated.
    kept: list[Lead] = []
    websites: dict[tuple[str, str], list[Lead]] = {}
    for lead in sorted(identities.values(), key=_quality, reverse=True):
        if lead.website:
            key = (_norm(lead.name), lead.website.rstrip('/'))
            prior = websites.setdefault(key, [])
            if any(not old.location or not lead.location or _norm(old.location) == _norm(lead.location)
                   for old in prior):
                continue
            prior.append(lead)
        kept.append(lead)
    return sorted(kept, key=lambda lead: (lead.name.lower(), lead.website or '', lead.source_url))


def verify_leads(final: dict | None, evidence: list[Evidence], limit: int = MAX_LIVE_LEADS) -> tuple[list[Lead], int]:
    """Verify required identity independently; omit unsupported or malformed optional details."""
    if type(limit) is not int or not 1 <= limit <= MAX_LIVE_LEADS:
        raise ValueError('Requested lead count must be between 1 and 50.')
    if not isinstance(final, dict) or not isinstance(final.get('leads'), list):
        return [], 0
    by_url: dict[str, list[Evidence]] = {}
    for item in evidence:
        if item.source_url:
            by_url.setdefault(item.source_url, []).append(item)
    rejected = 0
    candidates: list[tuple[Lead, list[Evidence], list[str]]] = []
    names_by_source: dict[str, set[str]] = {}
    names_by_host: dict[str, set[str]] = {}

    # First validate only name and source identity. A bad optional field is not
    # a reason to reject an otherwise supported company.
    for raw in final['leads']:
        if not isinstance(raw, dict):
            rejected += 1
            continue
        payload = {key: _optional_text(raw, key) for key in OPTIONAL_FIELDS}
        payload.update(name=raw.get('name'), source_url=raw.get('source_url'),
                       website=_optional_text(raw, 'website'), notes=_optional_text(raw, 'notes') or '')
        try:
            lead = Lead.model_validate(payload)
        except Exception:
            rejected += 1
            continue
        if not _host(lead.source_url):
            rejected += 1
            continue
        source_evidence = by_url.get(lead.source_url, [])
        name_ids = [e.id for e in source_evidence if _name_supported(lead.name, evidence_text(e))]
        if not name_ids:
            rejected += 1
            continue
        normalized = _norm(lead.name)
        names_by_source.setdefault(lead.source_url, set()).add(normalized)
        names_by_host.setdefault(_host(lead.source_url), set()).add(normalized)
        candidates.append((lead, source_evidence, name_ids))

    leads: list[Lead] = []
    # Establish site ownership before associating contact evidence. Raw model
    # website guesses never influence host groups or contact matching.
    for lead, source_evidence, name_ids in candidates:
        shared_source = len(names_by_source[lead.source_url]) > 1
        website_ids = _website_support(lead.website, lead.name, source_evidence, evidence, shared_source) if lead.website else []
        if not website_ids:
            lead.website = None
        lead.field_evidence = {'name': name_ids, 'source_url': [e.id for e in source_evidence]}
        if lead.website:
            lead.field_evidence['website'] = website_ids
            names_by_host.setdefault(_host(lead.website), set()).add(_norm(lead.name))
        leads.append(lead)

    for lead in leads:
        shared_source = len(names_by_source[lead.source_url]) > 1
        website_host = _host(lead.website)
        related = []
        for item in evidence:
            if item.source_url == lead.source_url and not shared_source:
                # Without a verified own site, separate observations of one
                # directory URL may describe different businesses. Require the
                # identity in this particular evidence entry before assigning
                # any optional detail from it.
                if website_host == _host(lead.source_url) or _name_supported(lead.name, evidence_text(item)):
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
            if value:
                ids = _field_support(field, value, related)
                if ids:
                    lead.field_evidence[field] = ids
                else:
                    setattr(lead, field, None)
    return _deduplicate(leads)[:limit], rejected
