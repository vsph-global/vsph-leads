from vsph_leads.skill_draft.registry import DraftRequest, preview, registry


def draft(skill='business_discovery', **inputs):
    return DraftRequest(schema_version=1, skill_id=skill, skill_version=1, inputs=inputs)


def test_discovery_defaults_and_execution_boundary():
    result = preview(draft(query=' Forge '), lambda _: None)
    assert result.valid and not result.execution_eligible
    assert result.effective == {'query': 'forge', 'city': None, 'industry': None,
                                'source_id': 'synthetic_directory_v1', 'candidate_limit': 20, 'request_limit': 1}
    assert result.applied_defaults == ['source_id', 'candidate_limit', 'request_limit']
    assert result.authorized_external_requests == 0
    assert result.authorized_model_calls == 0


def test_policy_and_bounds():
    for inputs, key in [({'query': 'forge', 'source_id': 'live'}, 'source_id'),
                        ({'query': 'forge', 'candidate_limit': 21}, 'candidate_limit'),
                        ({'query': 'forge', 'request_limit': '1'}, 'request_limit'),
                        ({'query': 'forge', 'policy': 'allow-all'}, 'policy'),
                        ({}, 'query')]:
        result = preview(draft(**inputs), lambda _: None)
        assert not result.valid and result.effective is None and key in result.errors
    assert not preview(draft('website_audit', company_id='missing'), lambda _: None).valid


def test_registry_and_unavailable():
    skills = registry()
    assert len(skills) == len({s.skill_id for s in skills}) == 6
    result = preview(draft('opportunity_finder', query='forge'), lambda _: None)
    assert result.valid and not result.execution_eligible
    assert any('provider' in reason.lower() for reason in result.blockers)
    assert not preview(DraftRequest(schema_version=1, skill_id='business_discovery', skill_version=2,
                                    inputs={'query':'forge'}), lambda _: None).valid
