"""Manual, synthetic-only evaluation via existing API and worker seams.
Not a held-out evaluation, a real model benchmark, or a manual browser UI test.
Run from the repository root with uv run --locked --extra test python ...
"""
import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tct024_metrics import ratio, summarize

BASE = 'http://127.0.0.1:8765'
BASELINE = '82e3914b25cfe9ba5ceacffa1d5ae14d2dcb67ae'
LABEL_PATH = Path(__file__).with_name('labels.json')


class CampaignExecutionError(RuntimeError):
    def __init__(self, message, partial_detail):
        super().__init__(message)
        self.partial_detail = partial_detail


def request(client, method, path, expected, **kwargs):
    if method != 'GET':
        kwargs['headers'] = {'Origin': BASE, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}
        # Local mutation middleware requires JSON even for parameter-only POST routes.
        if not any(key in kwargs for key in ('json', 'content', 'data', 'files')):
            kwargs['json'] = {}
    response = client.request(method, path, **kwargs)
    if response.status_code != expected:
        raise RuntimeError(f'{method} {path}: HTTP {response.status_code}; expected {expected}')
    return response.json()


def config(adaptive, name='TCT-024 synthetic replay'):
    return {'name': name,
            'skill': {'schema_version': 1, 'skill_id': 'opportunity_finder', 'skill_version': 1,
                      'inputs': {'query': 'campaign demo', 'candidate_limit': 5,
                                 'provider': 'ollama' if adaptive else 'none'}},
            'opportunity_target': 3,
            'stages': {'browser': True, 'adaptive': adaptive, 'contact': True}}


def worker_step(db):
    from vsph_leads.db import engine_for
    from vsph_leads.discovery.service import DiscoveryService
    from vsph_leads.durable_run.worker import run_worker
    from vsph_leads.http_audit.service import AuditService
    engine = engine_for(db)
    try:
        discovery = DiscoveryService(engine)
        run_worker(engine, discovery, AuditService(engine, discovery), once=True)
    finally:
        engine.dispose()


def launch_and_finish(client, db, adaptive, key):
    body = config(adaptive)
    preview = request(client, 'POST', '/api/campaigns/preview', 200, json=body)
    assert preview['valid'] and preview['authorized_external_requests'] == 0
    assert preview['authorized_model_calls'] == 0
    draft = request(client, 'POST', '/api/campaigns/drafts', 201, json=body)
    path = f"/api/campaigns/drafts/{draft['id']}/launch"
    spec = {'draft_revision': draft['revision'], 'request_id': key, 'confirmed': True, 'expected_knowledge_id': (preview['effective'].get('qualification_rules') or {}).get('id')}
    request(client, 'POST', path, 409, json={**spec, 'confirmed': False})
    run = request(client, 'POST', path, 202, json=spec)
    run_id = run['id']
    start = time.perf_counter()
    detail = None
    try:
        for step in range(51):
            detail = request(client, 'GET', f'/api/campaigns/runs/{run_id}', 200)
            if detail['terminal']:
                return detail, {'worker_invocations': step, 'elapsed_seconds': time.perf_counter() - start}
            if step == 50:
                raise RuntimeError('Campaign not terminal after 50 worker invocations')
            worker_step(db)
    except Exception as exc:
        try:
            detail = request(client, 'GET', f'/api/campaigns/runs/{run_id}', 200)
        except Exception:
            pass  # Preserve the last successfully observed snapshot.
        raise CampaignExecutionError(f'{type(exc).__name__}: {exc}', detail) from exc
    raise AssertionError('Unreachable')


def summarize_run(detail, labels, client, db):
    rows, artifacts = [], []
    links = valid = gate_total = gate_good = 0
    for c in detail['candidates']:
        assessment = c['assessment']
        company = c['candidate']['company_id']
        rows.append({'name': c['business_name'], 'company_id': company,
                     'outcome': assessment['outcome'] if assessment else c['candidate']['status'],
                     'candidate_status': c['candidate']['status'], 'reason': c['candidate']['reason'],
                     'assessment_id': assessment['assessment_id'] if assessment else None})
        if not assessment or assessment['outcome'] != 'qualified':
            continue
        gate_total += 1
        gate_good += int(len(assessment['gates']) == 5 and
                         {g['gate'] for g in assessment['gates']} ==
                         {'identity', 'service', 'material_issue', 'evidence', 'policy'} and
                         all(g['status'] == 'pass' for g in assessment['gates']))
        evidence = {e['id']: e for e in assessment['evidence'] if e['company_id'] == company}
        for claim in [*assessment['gates'], *assessment['factors']]:
            for ref in claim['evidence_ids']:
                links += 1
                valid += int(ref in evidence)
        for e in evidence.values():
            if e['kind'] == 'browser' and e['artifact_id']:
                path = f"/api/companies/{company}/browser-audits/{e['parent_id']}/artifacts/{e['artifact_id']}"
                response = client.get(path)
                artifacts.append({'artifact_id': e['artifact_id'], 'status_code': response.status_code,
                                  'png_signature': response.content.startswith(b'\x89PNG\r\n\x1a\n')})
    ledger = {}
    unsettled = 0
    for reservation in detail['reservations']:
        if reservation['attempted'] is None:
            unsettled += 1
            continue
        for category in ('attempted', 'confirmed', 'ambiguous'):
            target = ledger.setdefault(category, {})
            for resource, count in reservation[category].items():
                target[resource] = target.get(resource, 0) + count
    root = db.parent / (db.name + '.browser-artifacts')
    return {'status': detail['run']['status'], 'stop_reason': detail['run']['stop_reason'],
            'observations': rows, 'metrics': summarize(labels['cases'], rows),
            'qualified_gate_invariant': ratio(gate_good, gate_total),
            'structural_reference_membership_only': ratio(valid, links),
            'artifact_reads': artifacts, 'artifact_storage_bytes': sum(p.stat().st_size for p in root.glob('*.png')),
            'ledger': ledger, 'unsettled_reservations': unsettled,
            'remaining': detail['remaining'], 'last_sequence': detail['last_sequence']}


def knowledge_probe(client, db):
    weights_a = {'improvement_need': 30, 'service_fit': 30, 'commercial_potential': 20,
                 'contact_availability': 10, 'evidence_quality': 10}
    weights_b = {'improvement_need': 10, 'service_fit': 10, 'commercial_potential': 60,
                 'contact_availability': 10, 'evidence_quality': 10}
    route = '/api/knowledge/qualification_rules'
    def approve(tag, weights):
        proposed = request(client, 'POST', route, 201, json={
            'kind': 'qualification_rules', 'content_schema': 'v1', 'operator': 'synthetic-evaluator',
            'content': {'rubric_version': tag, 'weights': weights}})
        return request(client, 'POST', f"{route}/{proposed['version']}/approve", 200,
                       json={'operator': 'synthetic-evaluator'})
    a = approve('tct024-a', weights_a)
    first, _ = launch_and_finish(client, db, False, 'knowledge-a')
    b = approve('tct024-b', weights_b)
    second, _ = launch_and_finish(client, db, False, 'knowledge-b')
    old = request(client, 'GET', f"/api/campaigns/runs/{first['run']['id']}", 200)
    historical = request(client, 'GET', f"{route}/{a['version']}", 200)
    def observed(detail):
        return {'rubric_version': detail['run']['config']['rubric_version'],
                'assessments': [{'name': c['business_name'], 'rubric_version': c['assessment']['rubric_version'],
                                 'weights': {f['name']: f['weight'] for f in c['assessment']['factors']}}
                                for c in detail['candidates'] if c['assessment']]}
    one, two = observed(first), observed(second)
    applied = (one['rubric_version'] == 'tct024-a' and two['rubric_version'] == 'tct024-b' and
               bool(one['assessments']) and bool(two['assessments']) and
               all(x['rubric_version'] == 'tct024-a' and x['weights'] == weights_a for x in one['assessments']) and
               all(x['rubric_version'] == 'tct024-b' and x['weights'] == weights_b for x in two['assessments']))
    return {'status': 'PASS' if applied else 'FAIL', 'A': one, 'B': two,
            'version_A_history_preserved': historical['digest'] == a['digest'] and historical['approval_status'] == 'superseded',
            'historical_assessments_unchanged': old['ranked'] == first['ranked'],
            'approved_B_version': b['version'], 'export_version_provenance': 'NOT RUN'}


def operations_probe(client, db, root):
    # No restore confirmation, actual data, or OS schedule is used.
    from vsph_leads.db import engine_for
    from vsph_leads.operations import service as ops_module
    from sqlalchemy import text
    draft = request(client, 'POST', '/api/campaigns/drafts', 201, json=config(False, 'Schedule probe'))
    fixed = datetime(2026, 12, 11, 0, 0, tzinfo=timezone.utc)
    original_now = ops_module._now
    try:
        ops_module._now = lambda: fixed
        schedule = request(client, 'POST', '/api/operations/schedules', 201, json={
            'campaign_id': draft['id'], 'campaign_revision': draft['revision'],
            'timezone': 'Asia/Kolkata', 'recurrence': 'daily 09:00', 'missed_policy': 'skip'})
        # 09:00 IST is 03:30 UTC on this date.
        observed_due = datetime.fromisoformat(schedule['next_due'])
        expected_due = fixed.replace(hour=3, minute=30)
        # Process the genuine stored occurrence rather than overwriting it
        # with a timestamp inconsistent with its local recurrence.
        ops_module._now = lambda: observed_due
        before = request(client, 'GET', '/api/campaigns/runs', 200)['total']
        processed = request(client, 'POST', '/api/operations/schedules/run-due', 200)
        after = request(client, 'GET', '/api/campaigns/runs', 200)['total']
        updated = request(client, 'GET', f"/api/operations/schedules/{schedule['id']}", 200)
        due = {'status': 'PASS' if after == before + 1 and updated['last_outcome'] == 'launched' else 'FAIL',
               'runs_before': before, 'runs_after': after, 'last_outcome': updated['last_outcome'], **processed}
        timezone_result = {'status': 'PASS' if observed_due == expected_due else 'FAIL',
                           'expected_utc': expected_due.isoformat(), 'actual_utc': observed_due.isoformat()}
    finally:
        ops_module._now = original_now
    backup_dir = root / 'backups'
    backup = request(client, 'POST', '/api/operations/backup', 200, params={'backup_dir': str(backup_dir)})
    artifact_dir = db.parent / (db.name + '.browser-artifacts')
    original_hashes = {hashlib.sha256(p.read_bytes()).hexdigest() for p in artifact_dir.glob('*.png')}
    backed_hashes = {hashlib.sha256(p.read_bytes()).hexdigest() for p in backup_dir.rglob('*') if p.is_file()}
    copied = len(original_hashes & backed_hashes)
    artifact_backup = {'status': ('PASS' if copied == len(original_hashes) else 'FAIL') if original_hashes else 'BLOCKED',
                       'unique_original_artifact_hashes': len(original_hashes), 'copied_artifact_hashes': copied,
                       'manifest_entries': len(backup['artifact_manifest'])}
    health = request(client, 'GET', '/api/operations/health', 200)
    return {'schedule_launch': due, 'timezone': timezone_result, 'artifact_backup': artifact_backup,
            'health': health, 'confirmed_restore': 'NOT RUN', 'overlap_and_missed_policy': 'NOT RUN'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True, help='New output JSON file, outside operator data')
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    # Reserve output before any run; never overwrite prior evidence.
    with args.output.open('x', encoding='utf-8') as output:
        labels = json.loads(LABEL_PATH.read_text(encoding='utf-8'))
        report = {'baseline': BASELINE, 'checkout_head': subprocess.check_output(['git','rev-parse','HEAD'], text=True).strip(),
                  'working_tree_status': subprocess.check_output(['git', 'status', '--short'], text=True),
                  'environment': {'os': platform.platform(), 'python': sys.version, 'cpu': platform.processor(),
                                  'cpu_logical_count': os.cpu_count(), 'worker_concurrency': 1,
                                  'peak_ram': 'NOT RUN', 'browser_version': 'NOT RUN'},
                  'labels': labels, 'label_sha256': hashlib.sha256(LABEL_PATH.read_bytes()).hexdigest(),
                  'B1': {'status': 'NOT RUN', 'reason': 'No accepted single-assessment campaign interface established'},
                  'held_out_comparison': 'BLOCKED', 'real_model_intelligence': 'NOT RUN',
                  'manual_operator_ui': 'NOT RUN', 'runs': {}}
        try:
            with tempfile.TemporaryDirectory(prefix='tct024-') as temp:
                root = Path(temp)
                home = root / 'home'
                home.mkdir()
                # Set only this evaluation process; app operations defaults to home.
                os.environ['HOME'] = os.environ['USERPROFILE'] = str(home)
                os.environ['VSPH_PROVIDER_METADATA_AUTHORIZED'] = '0'
                os.environ.pop('OPENAI_API_KEY', None)
                os.environ.pop('VSPH_OPENAI_API_KEY', None)
                from fastapi.testclient import TestClient
                from vsph_leads.app import create_app
                from vsph_leads.db import initialize
                for mode, adaptive in [('B0', False), ('A1', True)]:
                    db = root / f'{mode}.sqlite3'
                    os.environ['VSPH_LEADS_DB'] = str(db)
                    try:
                        initialize(db)
                        with TestClient(create_app(db), base_url=BASE) as client:
                            detail, timing = launch_and_finish(client, db, adaptive, mode.lower())
                            result = summarize_run(detail, labels, client, db)
                            report['runs'][mode] = {**result, **timing, 'execution_status': 'PASS', 'raw_detail': detail}
                            if mode == 'A1':
                                try:
                                    report['operations'] = operations_probe(client, db, root)
                                except Exception as exc:
                                    report['operations'] = {'status': 'BLOCKED', 'error_type': type(exc).__name__, 'error': str(exc)}
                    except Exception as exc:
                        report['runs'][mode] = {'execution_status': 'FAIL', 'error_type': type(exc).__name__, 'error': str(exc),
                                                    'partial_detail': getattr(exc, 'partial_detail', None)}
                db = root / 'knowledge.sqlite3'
                os.environ['VSPH_LEADS_DB'] = str(db)
                try:
                    initialize(db)
                    with TestClient(create_app(db), base_url=BASE) as client:
                        report['knowledge'] = knowledge_probe(client, db)
                except Exception as exc:
                    report['knowledge'] = {'status': 'BLOCKED', 'error_type': type(exc).__name__, 'error': str(exc)}
        finally:
            json.dump(report, output, indent=2, default=str)
            output.write('\n')
    print(f'Synthetic replay evidence written to {args.output}; inspect all statuses, not merely exit code.')
    # Exit code summarizes executed probes only; held-out and release gates remain blocked.
    def failed(node):
        if isinstance(node, dict):
            return any(v in ('FAIL', 'BLOCKED') for k, v in node.items() if k in ('status', 'execution_status') and isinstance(v, str)) or any(failed(v) for v in node.values())
        if isinstance(node, list):
            return any(failed(v) for v in node)
        return False
    return int(failed(report))


if __name__ == '__main__':
    raise SystemExit(main())
