"""End-to-end discovery flow with scripted provider and fake tools (Phase 6)."""
from datetime import datetime, timezone

from vsph_leads.agent_runtime.contracts import ActionProposal, Evidence, ModelResponse, RunLimits
from vsph_leads.agent_runtime.fetch import PageFetcher
from vsph_leads.agent_runtime.flow import run_discovery, validate_leads


class ScriptedProvider:
    def __init__(self, responses):
        self.responses = list(responses)

    def complete(self, request):
        return self.responses.pop(0)


class FakeSearch:
    def search(self, query, limit=15):
        return [{
            'rank': 1, 'title': 'Example Dental', 'url': 'https://example.test/a',
            'snippet': 'Family dental clinic in Mumbai',
        }]


def test_discovery_flow_search_fetch_extract_report(monkeypatch):
    monkeypatch.setattr('vsph_leads.agent_runtime.fetch.validate_public_url', lambda url: None)
    html = b'<html><head><title>Example Dental</title></head><body>Family dental clinic in Mumbai.</body></html>'
    fetcher = PageFetcher(fetch=lambda url: (200, 'text/html', url, html, False))
    provider = ScriptedProvider([
        ModelResponse(actions=[ActionProposal(tool='search_public', args={'query': 'dental clinics mumbai'})]),
        ModelResponse(actions=[ActionProposal(tool='fetch_page', args={'url': 'https://example.test/a'})]),
        ModelResponse(actions=[ActionProposal(tool='extract_page', args={'artifact_id': 'PLACEHOLDER'})]),
    ])
    # Replace the placeholder once the fetch tool has produced the artifact id.
    original_complete = provider.complete

    def complete(request):
        if provider.responses and provider.responses[0].actions and provider.responses[0].actions[0].tool == 'extract_page':
            artifact_id = next(iter(fetcher.artifacts))
            provider.responses[0] = ModelResponse(actions=[
                ActionProposal(tool='extract_page', args={'artifact_id': artifact_id})
            ])
        return original_complete(request)

    provider.complete = complete
    provider.responses.append(ModelResponse(final={'leads': [
        {'name': 'Example Dental', 'website': 'https://example.test/a', 'source_url': 'https://example.test/a', 'notes': 'Mumbai'},
        {'name': 'Invented Clinic', 'website': None, 'source_url': 'https://made-up.test/x'},
        {'name': 'No Source', 'website': None},
    ]}))

    result = run_discovery(
        'dental clinics in mumbai', provider, 'fake', 'fake-model', FakeSearch(), fetcher=fetcher,
        limits=RunLimits(max_steps=6, max_tool_calls=8),
    )

    assert result.status == 'completed'
    assert result.tool_calls == 3
    assert [lead.name for lead in result.leads] == ['Example Dental']
    assert result.rejected_leads == 2
    assert result.proposed_count == 3
    assert {e.tool for e in result.evidence} == {'search_public', 'fetch_page', 'extract_page'}


def test_validate_leads_is_deterministic_and_dedupes():
    now = datetime(2026, 12, 17, tzinfo=timezone.utc)
    evidence = [Evidence(id='e1', tool='search_public', source_url='https://example.test/a', observed_at=now, excerpt='A Dental B Dental')]
    final = {'leads': [
        {'name': 'B Dental', 'source_url': 'https://example.test/a'},
        {'name': 'A Dental', 'source_url': 'https://example.test/a'},
        {'name': 'a dental', 'source_url': 'https://example.test/a'},
    ]}

    first, rejected = validate_leads(final, evidence)
    second, _ = validate_leads(final, evidence)

    assert [lead.name for lead in first] == ['A Dental', 'B Dental']
    assert first == second
    assert rejected == 0


def test_validate_leads_caps_at_fifty_and_respects_explicit_smaller_count():
    now = datetime(2026, 12, 17, tzinfo=timezone.utc)
    names = [f'Biz {i:02d} Dental' for i in range(55)]
    evidence = [Evidence(id='e1', tool='search_public', source_url='https://example.test/a', observed_at=now, excerpt=' '.join(names))]
    final = {'leads': [{'name': name, 'source_url': 'https://example.test/a'} for name in names]}

    leads, rejected = validate_leads(final, evidence)

    assert len(leads) == 50
    assert rejected == 0
    smaller, _ = validate_leads(final, evidence, limit=3)
    assert len(smaller) == 3


def test_validate_leads_rejects_missing_source_and_bad_website():
    now = datetime(2026, 12, 17, tzinfo=timezone.utc)
    evidence = [Evidence(id='e1', tool='search_public', source_url='https://example.test/a', observed_at=now, excerpt='Good Dental Clinic')]
    final = {'leads': [
        {'name': 'No Source', 'source_url': None},
        {'name': 'Bad Site', 'website': 'javascript:alert(1)', 'source_url': 'https://example.test/a'},
        {'name': 'Good', 'website': 'https://example.test/a', 'source_url': 'https://example.test/a'},
    ]}

    leads, rejected = validate_leads(final, evidence)

    assert [lead.name for lead in leads] == ['Good']
    assert rejected == 2


def test_run_discovery_rejects_bad_query():
    try:
        run_discovery('x', ScriptedProvider([]), 'fake', 'm', FakeSearch())
    except ValueError as exc:
        assert 'between 3 and 240' in str(exc)
    else:
        raise AssertionError('expected ValueError')


def test_run_discovery_marks_non_contract_final_invalid():
    provider = ScriptedProvider([ModelResponse(final={'text': 'prose, not JSON'})])
    result = run_discovery('dental clinics in mumbai', provider, 'fake', 'm', FakeSearch())
    assert result.status == 'failed'
    assert result.reason == 'invalid_final'
    assert result.proposed_count is None
    assert result.leads == []


def test_field_level_verification_rejects_unsupported_fields():
    from datetime import datetime, timezone
    from vsph_leads.agent_runtime.contracts import Evidence

    now = datetime(2026, 12, 17, tzinfo=timezone.utc)
    search = Evidence(
        id='e1', tool='search_public', source_url='https://example.test/a', observed_at=now,
        excerpt='Example Dental Clinic in Mumbai', payload={'title': 'Example Dental Clinic'},
    )
    page = Evidence(
        id='e2', tool='extract_page', source_url='https://example.test/a', observed_at=now,
        excerpt='Contact us at hello@example.test', payload={'links': ['https://booking.example.net/appointment']},
    )
    final = {'leads': [
        {'name': 'Example Dental Clinic', 'website': 'https://example.test/', 'source_url': 'https://example.test/a'},
        {'name': 'Example Dental Clinic', 'website': 'https://booking.example.net/appointment', 'source_url': 'https://example.test/a'},
        {'name': 'Example Dental Clinic', 'website': 'https://made-up.test/', 'source_url': 'https://example.test/a'},
        {'name': 'Invented Dental', 'website': None, 'source_url': 'https://example.test/a'},
    ]}

    leads, rejected = validate_leads(final, [search, page])

    # The model proposed the same independently supported business three
    # times. Keep one identity; prefer its independently supported own site.
    assert rejected == 1
    assert [lead.website for lead in leads] == ['https://example.test/']
    same_domain = leads[0]
    assert same_domain.field_evidence['name'] == ['e1']
    assert same_domain.field_evidence['source_url'] == ['e1', 'e2']
    assert set(same_domain.field_evidence['website']) == {'e1', 'e2'}
    linked, rejected = validate_leads({'leads':[final['leads'][1]]}, [search,page])
    assert rejected == 0 and linked[0].field_evidence['website'] == ['e2']


def test_rich_lead_fields_are_verified_and_unsupported_optional_fields_dropped():
    now = datetime(2026, 12, 17, tzinfo=timezone.utc)
    page = Evidence(
        id='e1', tool='extract_page', source_url='https://example.test/a', observed_at=now,
        excerpt=(
            'Example Dental Clinic, 12 MG Road, Mumbai. Call +91 98765 43210 or email '
            'hello@example.test. Dr. Asha Rao, Dentist. 25 staff. '
            'https://www.linkedin.com/company/example-dental '
            'https://www.instagram.com/exampledental/'
        ),
    )
    other = Evidence(
        id='e2', tool='search_public', source_url='https://other.test/b', observed_at=now,
        excerpt='Other Clinic in Pune', payload={'title': 'Other Clinic'},
    )
    final = {'leads': [
        {
            'name': 'Example Dental Clinic', 'website': 'https://example.test/a',
            'source_url': 'https://example.test/a', 'location': 'Mumbai',
            'phone': '+91 98765 43210', 'email': 'hello@example.test',
            'person': 'Dr. Asha Rao', 'role': 'Dentist', 'size': '25 staff',
            'linkedin': 'https://www.linkedin.com/company/example-dental',
            'instagram': 'https://www.instagram.com/exampledental/',
        },
        {
            'name': 'Other Clinic', 'source_url': 'https://other.test/b',
            'phone': '+1 555 0100', 'email': 'fake@other.test',
            'linkedin': 'https://www.linkedin.com/in/invented',
            'location': 'Delhi',
        },
    ]}

    leads, rejected = validate_leads(final, [page, other])

    assert rejected == 0
    by_name = {lead.name: lead for lead in leads}
    rich = by_name['Example Dental Clinic']
    assert rich.location == 'Mumbai' and rich.phone == '+91 98765 43210'
    assert rich.email == 'hello@example.test' and rich.person == 'Dr. Asha Rao'
    assert rich.role == 'Dentist' and rich.size == '25 staff'
    assert rich.linkedin == 'https://www.linkedin.com/company/example-dental'
    assert rich.instagram == 'https://www.instagram.com/exampledental/'
    for field in ('location', 'phone', 'email', 'person', 'role', 'size', 'linkedin', 'instagram'):
        assert rich.field_evidence[field] == ['e1']
    plain = by_name['Other Clinic']
    for field in ('location', 'phone', 'email', 'linkedin'):
        assert getattr(plain, field) is None
        assert field not in plain.field_evidence



def test_leads_never_borrow_unrelated_contact_or_visited_website():
    now = datetime(2026, 12, 23, tzinfo=timezone.utc)
    alpha = Evidence(id='a', tool='extract_page', source_url='https://alpha.test/',
        observed_at=now, excerpt='Alpha Dental, Mumbai, contact alpha@alpha.test or +91 98765 43210')
    beta = Evidence(id='b', tool='extract_page', source_url='https://beta.test/',
        observed_at=now, excerpt='Beta Dental in Pune')
    leads, rejected = validate_leads({'leads': [
        {'name':'Alpha Dental','website':'https://alpha.test/','source_url':'https://alpha.test/','email':'alpha@alpha.test'},
        {'name':'Beta Dental','source_url':'https://beta.test/','email':'alpha@alpha.test','phone':'+91 98765 43210','location':'Mumbai'},
        {'name':'Beta Dental','source_url':'https://beta.test/','website':'https://alpha.test/'},
    ]}, [alpha, beta])
    assert rejected == 0
    assert len(leads) == 2
    assert leads[0].email == 'alpha@alpha.test'
    assert leads[1].email is None and leads[1].phone is None and leads[1].location is None


def test_shared_directory_contact_is_not_assigned_without_business_specific_source():
    now = datetime(2026, 12, 23, tzinfo=timezone.utc)
    listing = Evidence(id='list', tool='extract_page', source_url='https://directory.test/list',
        observed_at=now, excerpt='Alpha Dental, alpha@alpha.test. Beta Dental.')
    own = Evidence(id='own', tool='extract_page', source_url='https://alpha.test/',
        observed_at=now, excerpt='Alpha Dental. Contact alpha@alpha.test.')
    leads, rejected = validate_leads({'leads': [
        {'name':'Alpha Dental','source_url':listing.source_url,'website':own.source_url,'email':'alpha@alpha.test'},
        {'name':'Beta Dental','source_url':listing.source_url,'email':'alpha@alpha.test'},
    ]}, [listing, own])
    assert rejected == 0
    assert leads[0].email == 'alpha@alpha.test'
    assert leads[0].field_evidence['email'] == ['own']
    assert leads[1].email is None


def test_failed_page_cannot_support_extracted_lead():
    from vsph_leads.agent_runtime.fetch import PageFetcher, extract_tool, ExtractArgs
    fetcher = PageFetcher()
    fetcher.artifacts['a'] = {'id':'a','url':'https://blocked.test/','status':403,
        'content_type':'text/html','body':'<title>Fictional Dentist</title>'}
    result = extract_tool(fetcher).handler(ExtractArgs(artifact_id='a'))
    assert result.status == 'error'
    assert result.evidence == []

def test_flow_uses_multiple_explicit_pages_and_respects_requested_count():
    calls = []
    rows = [{'name':f'Fixture Clinic {i:02d}', 'source_url':f'https://clinic-{i}.test/'}
            for i in range(30)]

    class PagedSearch:
        def search(self, query, limit=15, page=1):
            calls.append((query, limit, page))
            return [{'rank':i+1,'title':row['name'],'url':row['source_url'],'snippet':row['name']}
                    for i,row in enumerate(rows[(page-1)*15:page*15])]

    query = 'dental clinics in fixture town'
    provider = ScriptedProvider([
        ModelResponse(actions=[ActionProposal(tool='search_public', args={'query':query,'page':1})]),
        ModelResponse(actions=[ActionProposal(tool='search_public', args={'query':query,'page':2})]),
        ModelResponse(final={'leads':rows}),
    ])
    original = provider.complete
    prompts = []
    def complete(request):
        prompts.append(request.messages[0]['content'])
        return original(request)
    provider.complete = complete
    result = run_discovery(query, provider, 'fixture','fixture-model',PagedSearch(),limit=25)
    assert result.status == 'completed'
    assert result.requested_count == 25 and result.proposed_count == 30 and len(result.leads)==25
    assert calls == [(query,15,1),(query,15,2)]
    assert 'Requested count: 25' in prompts[0]
    assert result.tool_calls == 2 and result.steps == 3


def test_valid_business_survives_invalid_optional_website_and_contact_fields():
    now = datetime(2026, 12, 23, tzinfo=timezone.utc)
    first = Evidence(id='one',tool='search_public',source_url='https://listing.test/one',
                     observed_at=now,excerpt='Sunshine Dental in Mumbai')
    second = Evidence(id='two',tool='search_public',source_url='https://elsewhere.test/two',
                      observed_at=now,excerpt='Sunshine Dental in Pune')
    unrelated = Evidence(id='other',tool='extract_page',source_url='https://unrelated.test/',
                         observed_at=now,excerpt='Unrelated Clinic phone +91 98765 43210 email hello@unrelated.test')
    result, rejected = validate_leads({'leads':[
        {'name':'Sunshine Dental','source_url':first.source_url,'location':'Mumbai',
         'website':unrelated.source_url,'email':'hello@unrelated.test','phone':'+91 98765 43210'},
        {'name':'Sunshine Dental','source_url':second.source_url,'location':'Pune',
         'website':'javascript:alert(1)','phone':{'malformed':True}},
        {'name':'Sunshine Dental','source_url':second.source_url,'website':'https://x.test/'+'a'*3000},
        {'name':'Unsupported Name','source_url':first.source_url,'website':unrelated.source_url},
    ]}, [first,second,unrelated])
    assert rejected == 1 and len(result)==2
    assert {lead.location for lead in result}=={'Mumbai','Pune'}
    for lead in result:
        assert lead.website is None and lead.phone is None and lead.email is None
        assert 'website' not in lead.field_evidence
        assert 'other' not in {eid for ids in lead.field_evidence.values() for eid in ids}


def test_stripped_website_cannot_become_identity_key_or_duplicate_same_source():
    now = datetime(2026, 12, 23, tzinfo=timezone.utc)
    src = Evidence(id='one',tool='search_public',source_url='https://good.test/',
                   observed_at=now,excerpt='Good Dental in Mumbai')
    leads, rejected = validate_leads({'leads':[
        {'name':'Good Dental','source_url':src.source_url,'website':'bad URL'},
        {'name':'Good Dental','source_url':src.source_url,'website':'https://good.test/', 'location':'Mumbai'},
    ]}, [src])
    assert rejected == 0
    assert len(leads)==1 and leads[0].website=='https://good.test/'
    assert leads[0].location=='Mumbai'


def test_stripped_website_does_not_borrow_details_from_separate_same_url_evidence():
    now = datetime(2026, 12, 23, tzinfo=timezone.utc)
    url = 'https://directory.test/list'
    first = Evidence(id='alpha',tool='search_public',source_url=url,
                     observed_at=now,excerpt='Alpha Dental in Mumbai')
    unrelated = Evidence(id='beta',tool='extract_page',source_url=url,
                         observed_at=now,excerpt='Beta Dental in Pune. Call +91 98765 43210. beta@beta.test.')
    lead, rejected = validate_leads({'leads':[{'name':'Alpha Dental','source_url':url,
        'website':'https://unrelated.test/',
        'location':'Pune','phone':'+91 98765 43210','email':'beta@beta.test'}]}, [first,unrelated])
    assert rejected==0 and len(lead)==1
    assert lead[0].website is None and lead[0].location is None
    assert lead[0].phone is None and lead[0].email is None
    # The source remains independently supported without attributing beta's fields to alpha.
    assert lead[0].field_evidence['name']==['alpha']
    assert all(key not in lead[0].field_evidence for key in ('location','phone','email','website'))


def test_explicit_hiring_query_requires_source_anchored_employer_and_posting():
    query = 'Hiring for Software Developers'
    rows = [
        {'rank':1,'title':'Acme Careers — Software Engineer','url':'https://acme.test/jobs/engineer','snippet':'Acme job opening. Apply now for Software Engineer.'},
        {'rank':2,'title':'Beta Corp Careers','url':'https://beta.test/careers','snippet':'Beta Corp Software Developer vacancy — apply now.'},
        {'rank':3,'title':'Gamma Consulting','url':'https://gamma.test/','snippet':'Gamma Consulting develops software and employs developers.'},
        {'rank':4,'title':'Delta Software Developer job opening','url':'https://delta.test/jobs/old','snippet':'Delta job opening: Software Developer. This position filled; no longer accepting applications.'},
        {'rank':5,'title':'Browse software developer jobs | Job Board','url':'https://board.test/jobs','snippet':'Companies hiring software developers; search thousands of jobs on Job Board.'},
    ]
    class HiringSearch:
        def search(self, q, limit=15):
            assert q=='software developer openings'
            return rows[:limit]
    provider=ScriptedProvider([
        ModelResponse(actions=[ActionProposal(tool='search_public',args={'query':'software developer openings'})]),
        ModelResponse(final={'leads':[
            {'name':'Acme','source_url':rows[0]['url'],'role':'Software Engineer'},
            {'name':'Beta Corp','source_url':rows[1]['url'],'role':'Software Developer'},
            {'name':'Gamma Consulting','source_url':rows[2]['url']},
            {'name':'Delta','source_url':rows[3]['url']},
            {'name':'Job Board','source_url':rows[4]['url']},
        ]}),
    ])
    original=provider.complete
    prompts=[]
    def complete(request):
        prompts.append(request.messages[0]['content'])
        return original(request)
    provider.complete=complete
    result=run_discovery(query,provider,'fixture','model',HiringSearch(),limit=25)
    assert result.status=='completed' and result.proposed_count==5 and result.rejected_leads==3
    assert [lead.name for lead in result.leads]==['Acme','Beta Corp']
    assert all(lead.role is None and 'role' not in lead.field_evidence for lead in result.leads)
    assert all(lead.field_evidence['source_url'] for lead in result.leads)
    assert 'If no region was specified, do not assume one' in prompts[0]


def test_hiring_evidence_can_use_two_observations_anchored_to_exact_employer_page():
    from vsph_leads.agent_runtime.verify import filter_hiring_sources
    now=datetime.now(timezone.utc);url='https://employer.test/careers'
    title=Evidence(id='title',tool='search_public',source_url=url,observed_at=now,
                   excerpt='Employer careers',payload={'title':'Employer Careers'})
    page=Evidence(id='page',tool='extract_page',source_url=url,observed_at=now,
                  excerpt='Software Development Engineer job opening; apply now.')
    candidates,rejected=validate_leads({'leads':[{'name':'Employer','source_url':url}]},[title,page])
    assert rejected==0
    matched,unmatched=filter_hiring_sources(candidates,[title,page],'Software Developers')
    assert unmatched==0 and len(matched)==1
    assert matched[0].field_evidence['source_url']==['title','page']


def test_hiring_intent_with_unverified_postings_returns_actionable_stop():
    provider=ScriptedProvider([
        ModelResponse(actions=[ActionProposal(tool='search_public',args={'query':'software developer openings'})]),
        ModelResponse(final={'leads':[{'name':'Example Dental','source_url':'https://example.test/a'}]}),
    ])
    result=run_discovery('Hiring for Software Developers',provider,'fixture','model',FakeSearch())
    assert result.status=='failed' and result.reason=='hiring_evidence_missing'
    assert not result.leads and result.rejected_leads==1 and result.proposed_count==1
