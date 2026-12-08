"""Production API, shared durable worker, checkpoint recovery and mixed-run regression."""
from datetime import datetime, timedelta, timezone
import json

import pytest
from fastapi.testclient import TestClient

from vsph_leads.adaptive_research.durable import AdaptiveJobHandler, FixtureTransport
from vsph_leads.adaptive_research.steps import State, reserve
from vsph_leads.adaptive_research.effects import execute_reserved
from vsph_leads.app import create_app
from vsph_leads.db import ROOT, engine_for, initialize
from vsph_leads.discovery.service import DiscoveryService
from vsph_leads.durable_run.contracts import AdaptiveCheckpoint, AdaptiveRunConfig, BudgetUsage
from vsph_leads.durable_run.store import RunStore, StaleLease
from vsph_leads.durable_run.worker import run_worker
from vsph_leads.http_audit.service import AuditService

BASE = 'http://127.0.0.1:8765'
SEED = json.loads((ROOT / 'tests/contracts/seed.json').read_text())


def headers(client):
    return {'Origin': BASE, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}


@pytest.fixture
def workspace(tmp_path):
    db = tmp_path / 'adaptive-worker.sqlite3'
    initialize(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        company = client.post('/api/companies/import', json=SEED, headers=headers(client)).json()['business']
        audit = client.post('/api/companies/'+company['id']+'/audits',
            json={'request_id':'adaptive-broken','confirmed':True,'fixture':'broken'},
            headers=headers(client))
        assert audit.status_code == 200, audit.text
        yield db, client, company['id'], audit.json()['id']


def make_run(client, company, audit, provider='openai', models=4, tools=2, request_id='adaptive-run'):
    payload = {'draft': {'schema_version':1, 'skill_id':'deep_investigation', 'skill_version':1,
        'inputs':{'company_id':company,'audit_id':audit,'provider':provider,'model_limit':models,'tool_limit':tools}}}
    saved = client.post('/api/durable/drafts', json=payload, headers=headers(client))
    assert saved.status_code == 201, saved.text
    draft = saved.json()
    assert draft['config']['evidence'] == 'mocked'
    assert draft['config']['preflight']['tool_calling']['evidence'] == 'mocked'
    assert draft['config']['preflight']['structured_output']['status'] == 'supported'
    assert draft['config']['limits']['http_requests'] == 0
    endpoint = '/api/durable/drafts/'+draft['id']+'/runs'
    assert client.post(endpoint, json={'request_id':request_id}, headers=headers(client)).status_code == 409
    response = client.post(endpoint, json={'request_id':request_id,'confirmed':True}, headers=headers(client))
    assert response.status_code == 202, response.text
    run = response.json()
    assert run['status'] == 'queued' and run['job']['checkpoint'] is None
    assert client.post(endpoint, json={'request_id':request_id,'confirmed':True}, headers=headers(client)).json()['id'] == run['id']
    return run['id']


@pytest.mark.parametrize('provider',['openai','ollama'])
def test_public_seam_and_mixed_history(workspace, provider):
    db, client, company, audit_id = workspace
    run_id = make_run(client,company,audit_id,provider)
    # Other handlers must remain available and preserve old shapes.
    for skill in ('website_audit','contact_research'):
        draft = client.post('/api/durable/drafts', json={'draft': {'schema_version':1,
            'skill_id':skill,'skill_version':1,'inputs':{'company_id':company}}}, headers=headers(client))
        assert draft.status_code == 201, draft.text
        response = client.post('/api/durable/drafts/'+draft.json()['id']+'/runs',
            json={'request_id':skill,'confirmed':True}, headers=headers(client))
        assert response.status_code == 202, response.text
    engine = engine_for(db)
    try:
        discovery = DiscoveryService(engine)
        assert run_worker(engine,discovery,AuditService(engine,discovery),max_jobs=3) == 3
        store = RunStore(engine)
        run = store.get_run(run_id)
        assert run.status == 'completed' and run.stop_reason == 'assessment'
        assert run.job.result.findings == run.job.result.baseline_findings
        assert run.job.result.comparison.omitted_by_model == ()
        assert run.job.result.comparison.additional_by_model == ()
        assert run.job.result.comparison.model_decisions == 0 and not run.job.result.comparison.quality_claim
        assert run.job.result.findings and run.job.result.evidence == 'mocked'
        assert run.job.result.model_usage.confirmed == 2
        assert run.job.result.model_usage.ambiguous == 0
        assert run.budget == BudgetUsage(model_decisions=2,tool_calls=1,http_requests=0)
        batch = store.events_since(run_id,0)
        types = [e.event_type for e in batch.items]
        assert types.count('MODEL_REQUESTED') == types.count('MODEL_COMPLETED') == 2
        assert types.count('TOOL_STARTED') == types.count('TOOL_COMPLETED') == 1
        assert types[-2:] == ['JOB_TERMINATED','RUN_TERMINATED']
        assert batch.terminal and [e.sequence for e in batch.items] == list(range(1,len(types)+1))
        checkpoint = run.job.checkpoint
        assert isinstance(checkpoint,AdaptiveCheckpoint)
        assert AdaptiveCheckpoint.model_validate_json(checkpoint.model_dump_json()) == checkpoint
        mixed = client.get('/api/durable/companies/'+company+'/runs').json()['items']
        assert {r['config']['handler'] for r in mixed} == {'synthetic_http_audit_v1',
            'synthetic_contact_research_v1','synthetic_adaptive_research_v1'}
        response = client.get('/api/durable/runs/'+run_id+'/events')
        assert response.status_code == 200 and 'event: MODEL_COMPLETED' in response.text and 'event: end' in response.text
        assert run_worker(engine,discovery,AuditService(engine,discovery),once=True) == 0
        assert store.get_run(run_id) == run
    finally:
        engine.dispose()


@pytest.mark.parametrize('models,tools,reason,attempted',[(0,2,'model_limit',0),(4,0,'tool_limit',1)])
def test_budget_stops_without_extra_dispatch(workspace,models,tools,reason,attempted):
    db,client,company,audit_id=workspace
    run_id=make_run(client,company,audit_id,models=models,tools=tools)
    engine=engine_for(db)
    try:
        discovery=DiscoveryService(engine)
        assert run_worker(engine,discovery,AuditService(engine,discovery),once=True)==1
        run=RunStore(engine).get_run(run_id)
        assert run.status=='partial' and run.stop_reason==reason
        assert run.budget.model_decisions==attempted and run.budget.tool_calls==0
        assert not run.job.result.findings
    finally:
        engine.dispose()


def test_recovery_of_pending_intent_never_redispatches(workspace,monkeypatch):
    db,client,company,audit_id=workspace
    run_id=make_run(client,company,audit_id)
    engine=engine_for(db)
    try:
        discovery=DiscoveryService(engine)
        audit=AuditService(engine,discovery)
        store=RunStore(engine)
        lease=store.lease('first-worker',30)
        config=store.get_run(run_id).config
        assert isinstance(config,AdaptiveRunConfig)
        state=reserve(State(lease.job_id,company,config.provider,config.model_id,
            config.limits.model_decisions,config.limits.tool_calls,config.scope))
        intent=AdaptiveCheckpoint(adaptive_state=state)
        store.advance_adaptive(lease,None,intent,BudgetUsage(model_decisions=1),
            [('MODEL_REQUESTED',{'action_id':state.action_id})])
        with engine.begin() as conn:
            conn.exec_driver_sql("UPDATE jobs SET lease_expires_at='2000-01-01T00:00:00+00:00'")
        # The fence rejects expiry even before another worker reconciles the lease.
        with pytest.raises(StaleLease):
            store.adaptive_dispatch_guard(lease,intent)
        def forbidden(*args,**kwargs):
            pytest.fail('Ambiguous pending model action was redispatched')
        monkeypatch.setattr(FixtureTransport,'request',forbidden)
        assert run_worker(engine,discovery,audit,once=True)==1
        run=store.get_run(run_id)
        assert run.status=='partial' and run.stop_reason=='interrupted_ambiguous'
        assert run.job.attempt==2 and run.job.result.model_usage.ambiguous==1
        assert run.budget.model_decisions==1
    finally:
        engine.dispose()


def test_cancel_during_model_call_is_committed_as_cancelled(workspace,monkeypatch):
    db,client,company,audit_id=workspace
    run_id=make_run(client,company,audit_id)
    engine=engine_for(db)
    try:
        discovery=DiscoveryService(engine)
        store=RunStore(engine)
        original=FixtureTransport.request
        def cancelling(self,*args,**kwargs):
            store.request_cancel(run_id)
            return original(self,*args,**kwargs)
        monkeypatch.setattr(FixtureTransport,'request',cancelling)
        assert run_worker(engine,discovery,AuditService(engine,discovery),once=True)==1
        run=store.get_run(run_id)
        assert run.status=='cancelled' and run.stop_reason=='cancelled_by_user'
        assert run.job.result.model_usage.confirmed==1 and run.budget.tool_calls==0
        assert not run.job.result.findings
    finally:
        engine.dispose()


def test_denied_foreign_audit_and_provider(workspace):
    _,client,company,audit_id=workspace
    for audit,provider in [('foreign-audit','openai'),(audit_id,'live')]:
        response=client.post('/api/durable/drafts',json={'draft':{'schema_version':1,
            'skill_id':'deep_investigation','skill_version':1,'inputs':{'company_id':company,
            'audit_id':audit,'provider':provider}}},headers=headers(client))
        assert response.status_code==422


@pytest.mark.parametrize('phase,expected_calls,reason',[
    ('ready',2,'assessment'),('tool_ready',1,'assessment'),
    ('tool_pending',0,'interrupted_ambiguous'),('after_tool',1,'assessment')])
def test_checkpoint_recovery_at_each_committed_boundary(workspace,monkeypatch,phase,expected_calls,reason):
    db,client,company,audit_id=workspace
    run_id=make_run(client,company,audit_id)
    engine=engine_for(db)
    try:
        discovery=DiscoveryService(engine)
        audit=AuditService(engine,discovery)
        store=RunStore(engine)
        lease=store.lease('old-worker',30)
        config=store.get_run(run_id).config
        state=State(lease.job_id,company,config.provider,config.model_id,
            config.limits.model_decisions,config.limits.tool_calls,config.scope)
        expected=None
        def persist(next_state):
            nonlocal expected,state
            checkpoint=AdaptiveCheckpoint(adaptive_state=next_state)
            store.advance_adaptive(lease,expected,checkpoint,BudgetUsage(
                model_decisions=next_state.model.attempted,tool_calls=next_state.tool.attempted),[])
            expected,state=checkpoint,next_state
        persist(state)
        if phase!='ready':
            persist(reserve(state))
            persist(execute_reserved(state,FixtureTransport(),audit))
        if phase in ('tool_pending','after_tool'):
            persist(reserve(state))
        if phase=='after_tool':
            persist(execute_reserved(state,FixtureTransport(),audit))
        with engine.begin() as conn:
            conn.exec_driver_sql("UPDATE jobs SET lease_expires_at='2000-01-01T00:00:00+00:00'")
        calls=[]
        original=FixtureTransport.request
        def count(self,*args,**kwargs):
            calls.append(args)
            return original(self,*args,**kwargs)
        monkeypatch.setattr(FixtureTransport,'request',count)
        assert run_worker(engine,discovery,audit,once=True)==1
        run=store.get_run(run_id)
        assert run.stop_reason==reason and len(calls)==expected_calls
        assert run.job.attempt==2
        if phase=='tool_pending':
            assert run.job.result.tool_usage.ambiguous==1
        else:
            assert run.job.result.findings==run.job.result.baseline_findings
            assert run.job.result.model_usage.attempted==2
            assert run.job.result.tool_usage.attempted==1
    finally:
        engine.dispose()


def test_deadline_stops_before_dispatch(workspace,monkeypatch):
    db,client,company,audit_id=workspace
    run_id=make_run(client,company,audit_id)
    engine=engine_for(db)
    try:
        discovery=DiscoveryService(engine)
        with engine.begin() as conn:
            conn.exec_driver_sql("UPDATE runs SET started_at='2000-01-01T00:00:00+00:00'")
        def forbidden(*args,**kwargs):
            pytest.fail('Expired candidate dispatched')
        monkeypatch.setattr(FixtureTransport,'request',forbidden)
        assert run_worker(engine,discovery,AuditService(engine,discovery),once=True)==1
        run=RunStore(engine).get_run(run_id)
        assert run.stop_reason=='deadline' and run.status=='partial'
        assert run.budget==BudgetUsage()
    finally:
        engine.dispose()
