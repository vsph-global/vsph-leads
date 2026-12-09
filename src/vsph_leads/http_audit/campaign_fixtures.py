"""Exact identities for the independent synthetic campaign corpus.

These are static test associations, not verified production identities.
No arbitrary website or client-supplied name grants research eligibility.
"""
from dataclasses import dataclass

from ..discovery.contracts import CompanyRead
from ..discovery.source import SOURCE_ID, POLICY_VERSION, stable_id


@dataclass(frozen=True)
class CampaignFixture:
    external_id: str
    name: str
    city: str
    target: str
    http_fixture: str
    contact_scenario: str

    @property
    def company_id(self) -> str:
        return stable_id('source-company', SOURCE_ID, self.external_id)


FIXTURES = (
    CampaignFixture('campaign-lumen', 'Lumen Tools (fictional)', 'Sample North',
                    'https://lumen-tools.example.test/', 'broken', 'positive'),
    CampaignFixture('campaign-cedar', 'Cedar Instruments (fictional)', 'Sample South',
                    'https://cedar-instruments.example.test/', 'healthy', 'missing'),
    CampaignFixture('campaign-sable', 'Sable Components (fictional)', 'Sample North',
                    'https://sable-components.example.test/', 'blocked', 'blocked'),
)
BY_TARGET = {fixture.target: fixture for fixture in FIXTURES}


def match_fixture(company: CompanyRead) -> CampaignFixture | None:
    details = company.source_details
    if details is None or details.identity_resolution == 'ambiguous' or details.website_resolution == 'ambiguous':
        return None
    for fixture in FIXTURES:
        if (company.id != fixture.company_id or company.business_name != fixture.name
                or company.city != fixture.city or company.website_url != fixture.target):
            continue
        exact = any(
            o.company_id == company.id and o.source_id == SOURCE_ID
            and o.policy_version == POLICY_VERSION and o.external_id == fixture.external_id
            and o.query == 'campaign demo' and o.website_url == fixture.target
            and o.business_name == fixture.name and o.city == fixture.city
            and o.source_url == f'https://directory.example.test/records/{fixture.external_id}'
            and o.attribution == 'Synthetic directory recording (fictional)'
            and o.alias_of is None
            for o in details.observations
        )
        if exact:
            return fixture
    return None
