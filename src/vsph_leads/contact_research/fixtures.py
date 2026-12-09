"""Recorded contact fixtures for explicitly approved synthetic targets."""
from ..durable_run.contracts import ContactScenario
from ..http_audit.campaign_fixtures import BY_TARGET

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


def document(scenario: ContactScenario, page_limit: int, target: str = WEBSITE) -> dict:
    if target != WEBSITE:
        fixture = BY_TARGET.get(target)
        if fixture is None or fixture.contact_scenario != scenario:
            raise ValueError('No such contact recording for the selected campaign fixture.')
        if fixture.external_id == 'campaign-lumen':
            name = 'Lumen Tools'
            records = [
                {'source_url': target+'about', 'format': 'text',
                 'content': 'Lumen Tools public role: Operations Manager'},
                {'source_url': target+'contact', 'format': 'text',
                 'content': 'Lumen Tools business enquiries: enquiries@lumen-tools.example.test'},
            ]
        elif fixture.external_id == 'campaign-cedar':
            name = 'Cedar Instruments'
            records = [{'source_url': target+'about', 'format': 'text',
                        'content': 'Cedar Instruments provides fictional calibration services.'}]
        elif fixture.external_id == 'campaign-sable':
            name, records = 'Sable Components', []
        else:
            raise ValueError('Unknown campaign contact recording.')
        candidate = 'synthetic-' + fixture.external_id
        pages = [{'candidate_id': candidate, 'captured_at': STAMP, **page}
                 for page in records[:page_limit]]
        return {'candidate_id': candidate, 'company_name': name, 'website_url': target,
                'captured_at': STAMP, 'pages': pages}
    pages = [{'candidate_id': CANDIDATE, 'captured_at': STAMP, **page}
             for page in PAGES[scenario][:page_limit]]
    return {'candidate_id': CANDIDATE, 'company_name': NAME, 'website_url': WEBSITE,
            'captured_at': STAMP, 'pages': pages}


__all__ = ['document']
