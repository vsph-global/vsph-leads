"""Precision/recall scoring for discovery evaluation fixtures (Phase 7)."""
import re

from .flow import Lead


def _norm_name(value: str) -> str:
    return re.sub(r'[^a-z0-9]+', ' ', value.lower()).strip()


def _domain(url: str | None) -> str:
    if not url:
        return ''
    match = re.match(r'^https?://([^/:?#]+)', url.lower())
    return (match.group(1) if match else '').removeprefix('www.')


def score_leads(leads: list[Lead], expected: list[dict]) -> dict[str, float]:
    """Match by website domain when both sides have one, else by normalized name."""
    unmatched = list(leads)
    matched = 0
    for item in expected:
        exp_domain = _domain(item.get('website'))
        exp_name = _norm_name(item.get('name', ''))
        for i, lead in enumerate(unmatched):
            if exp_domain and _domain(lead.website) == exp_domain:
                matched += 1
                unmatched.pop(i)
                break
            if not exp_domain and _norm_name(lead.name) == exp_name:
                matched += 1
                unmatched.pop(i)
                break
    return {
        'matched': matched,
        'reported': len(leads),
        'expected': len(expected),
        'precision': round(matched / len(leads), 3) if leads else 0.0,
        'recall': round(matched / len(expected), 3) if expected else 0.0,
    }
