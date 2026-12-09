import pytest
from pydantic import ValidationError

from vsph_leads.campaign_journey.budget import Allowance
from vsph_leads.campaign_journey.configuration import (
    CampaignDraftRequest, StageOptions, EffectiveCampaign, preview_campaign,
)
from vsph_leads.skill_draft.registry import DraftRequest


def draft(**changes):
    values = dict(name='  Fixture campaign  ', skill=DraftRequest(
        schema_version=1, skill_id='opportunity_finder', skill_version=1,
        inputs={'query': '  FoRGe  ', 'city': ' Sample North ', 'candidate_limit': 4}))
    values.update(changes)
    return CampaignDraftRequest(**values)


def test_preview_normalizes_effective_recorded_target_without_execution(monkeypatch):
    from vsph_leads.discovery.source import RecordedSourceAdapter
    def denied(*args, **kwargs):
        pytest.fail('Preview attempted source acquisition')
    monkeypatch.setattr(RecordedSourceAdapter, 'acquire', denied)
    plan = preview_campaign(draft())
    assert plan.valid and plan.effective is not None
    assert plan.effective.name == 'Fixture campaign'
    assert plan.effective.query == 'forge'
    assert plan.effective.city == 'sample north'
    assert plan.effective.source_id == 'synthetic_directory_v1'
    assert plan.effective.discovered_candidate_limit == 4
    assert plan.effective.stages == ('discovery', 'identity', 'http', 'contact', 'qualification')
    assert not plan.execution_eligible
    assert plan.authorized_external_requests == plan.authorized_model_calls == 0
    assert plan.blockers


def test_effective_configuration_is_immutable_and_detached_from_editable_draft():
    body = draft()
    plan = preview_campaign(body)
    frozen = plan.effective
    assert frozen is not None
    body.skill.inputs['query'] = 'changed'
    assert frozen.query == 'forge'
    with pytest.raises(ValidationError):
        frozen.query = 'changed'
    with pytest.raises(ValidationError):
        frozen.campaign_limit.http_requests = 999
    assert EffectiveCampaign.model_validate_json(frozen.model_dump_json()) == frozen


def test_mock_adaptive_stage_requires_explicit_provider_and_preserves_order():
    body = draft(stages=StageOptions(adaptive=True, browser=True))
    assert not preview_campaign(body).valid
    body.skill.inputs['provider'] = 'ollama'
    plan = preview_campaign(body)
    assert plan.valid and plan.effective is not None
    assert plan.effective.model_id == 'fixture-ollama-v1'
    assert plan.effective.stages == ('discovery', 'identity', 'http', 'browser', 'adaptive', 'contact', 'qualification')
    assert plan.authorized_model_calls == 0 and not plan.execution_eligible


def test_provider_is_not_silently_ignored():
    body = draft()
    body.skill.inputs['provider'] = 'openai'
    assert 'provider' in preview_campaign(body).errors


def test_unknown_source_filter_and_skill_version_rejected():
    body = draft()
    body.skill.inputs['business_size'] = 'large'
    assert 'business_size' in preview_campaign(body).errors
    body = draft()
    body.skill.inputs['source_id'] = 'live_directory'
    assert 'source_id' in preview_campaign(body).errors
    body = draft()
    body.skill.skill_version = 2
    assert not preview_campaign(body).valid


def test_limits_and_deadlines_rejected():
    assert 'opportunity_target' in preview_campaign(draft(opportunity_target=5)).errors
    assert 'candidate_seconds' in preview_campaign(draft(campaign_seconds=10)).errors
    assert 'http_requests' in preview_campaign(draft(candidate_limit=Allowance())).errors
    assert 'campaign_limit' in preview_campaign(draft(campaign_limit=Allowance(http_requests=501))).errors
    with pytest.raises(ValidationError):
        draft(concurrency=2)


def test_zero_source_cap_is_valid_draft_but_blocked():
    body = draft()
    body.skill.inputs['request_limit'] = 0
    plan = preview_campaign(body)
    assert plan.valid and plan.effective is not None
    assert plan.effective.source_requests == 0
    assert any('zero' in blocker for blocker in plan.blockers)
    assert not plan.execution_eligible


def test_disabled_stages_have_zero_effective_allowance():
    plan = preview_campaign(draft(stages=StageOptions(contact=False)))
    assert plan.valid and plan.effective is not None
    assert plan.effective.model_decisions == plan.effective.evidence_lookups == plan.effective.contact_pages == 0
    assert plan.effective.model_id is None
    assert 'contact' not in plan.effective.stages
