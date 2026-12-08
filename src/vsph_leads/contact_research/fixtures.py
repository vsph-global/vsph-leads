"""Recorded synthetic contact fixtures for the one supported target."""
from ..durable_run.contracts import ContactScenario

STAMP = '2026-12-08T00:00:00Z'
NAME = 'Aster Forge'
CANDIDATE = 'synthetic-aster'
WEBSITE = 'https://aster.example.test/'
PAGES = {
    'positive': [
        {'source_url': 'https://aster.example.test/about', 'format': 'html',
         'content': '<main><p>Aster Forge public role: Owner</p>'
                    '<p>Aster Forge public role: Operations Manager</p></main>'},
        {'source_url': 'https://aster.example.test/contact', 'format': 'text',
         'content': 'Aster Forge business enquiries: sales@aster.example.test\n'
                    'Aster Forge business inquiries: info@aster.example.test'},
    ],
    'ambiguous': [
        {'source_url': 'https://aster.example.test/contact', 'format': 'text',
         'content': 'Aster Forge business enquiries: sales@aster.example.test or info@aster.example.test\n'
                    'Aster Forge business enquiries: person@aster.example.test\n'
                    'Aster Forge public role: Founder Jane Example'},
    ],
    'missing': [
        {'source_url': 'https://aster.example.test/about', 'format': 'text',
         'content': 'Welcome to Aster Forge. We sell fictional goods.'},
    ],
    'blocked': [],
}


def document(scenario: ContactScenario, page_limit: int) -> dict:
    pages = [{'candidate_id': CANDIDATE, 'captured_at': STAMP, **page}
             for page in PAGES[scenario][:page_limit]]
    return {'candidate_id': CANDIDATE, 'company_name': NAME, 'website_url': WEBSITE,
            'captured_at': STAMP, 'pages': pages}


__all__ = ['document']
