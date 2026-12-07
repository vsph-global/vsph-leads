"""TCT-001: join existing synthetic probe CLI outputs without changing their contracts."""
from collections import Counter
from datetime import datetime, timedelta
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
CANDIDATE = 'cand_4013dbdcc4db56d2'
SYNTHETIC = 'synthetic-001'
NAME = 'Example Shop'
SITE = 'https://shop.example.test/'
QUERY = 'precision manufacturers in Pune'
UNCERTAIN = {'unknown', 'blocked', 'error', 'not_run'}
STATUSES = UNCERTAIN | {'pass', 'finding', 'not_applicable'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def same_site(url):
    parts = urlsplit(url)
    return (parts.scheme, parts.netloc) == ('https', 'shop.example.test') and not parts.fragment


def utc(value):
    return datetime.fromisoformat(value).utcoffset() == timedelta(0)


def ids(values, evidence):
    require(isinstance(values, list) and all(isinstance(v, str) and v in evidence for v in values),
            'unknown evidence reference')
    require(len(values) == len(set(values)), 'duplicate evidence reference')
    return set(values)


def join(discovery, audit, contact_input, contacts, assessment):
    """Validate one explicit synthetic identity and preserve original producer documents."""
    for document in (discovery, audit, contacts, assessment):
        require(type(document.get('schema_version')) is int and document['schema_version'] == 1,
                'unsupported interchange version')
    candidates = discovery['candidates']
    require(discovery['result_status'] == 'ok' and len(candidates) == 1, 'expected one unambiguous seed')
    candidate = candidates[0]
    require((candidate['candidate_id'], candidate['name'], candidate['website_url'], candidate['result_status'])
            == (CANDIDATE, NAME, SITE, 'found'), 'discovery identity mismatch')
    for document in (audit, contact_input, contacts, assessment):
        require(document['candidate_id'] == SYNTHETIC, 'cross-candidate document')
    require(audit['website_url'] == contact_input['website_url'] == SITE
            and contact_input['company_name'] == NAME, 'fixture identity mismatch')
    evidence = {}
    for observation in audit['observations']:
        eid = observation['evidence_id']
        require(isinstance(eid, str) and eid and eid not in evidence, 'duplicate or invalid audit evidence ID')
        require(observation.get('candidate_id', SYNTHETIC) == SYNTHETIC and same_site(observation['source_url']),
                'cross-candidate audit evidence')
        require(observation['status'] in STATUSES and utc(observation['captured_at']), 'invalid audit observation')
        evidence[eid] = observation
    require(bool(evidence), 'audit observations required')
    pages = {(p['source_url'], p['captured_at']) for p in contact_input['pages']
             if p['candidate_id'] == SYNTHETIC and same_site(p['source_url'])}
    require(bool(contacts['contacts']), 'contact absence must be explicit')
    for contact in contacts['contacts']:
        source = (contact['source_url'], contact['captured_at'])
        require(same_site(source[0]) and utc(source[1]), 'cross-site or invalid contact source')
        fields = {'channel', 'role'} & contact.keys()
        require(contact['status'] in {'supported', 'unknown'}, 'invalid contact status')
        if contact['status'] == 'supported':
            require(len(fields) == 1 and source in pages, 'unsupported contact provenance')
            value = contact[next(iter(fields))]
            require(isinstance(value, str) and bool(value.strip()), 'empty contact value')
            if 'channel' in fields:
                require(value.partition('@')[2] == 'shop.example.test', 'cross-company contact channel')
        else:
            require(not fields, 'unknown contact has a value')
            require(source in pages or (not pages and source == (SITE, contact_input['captured_at'])),
                    'unknown contact provenance mismatch')
    require(assessment['provider_mode'] == 'mock' and assessment['provider'] in {'openai', 'ollama'}
            and assessment['usage']['paid_requests'] == 0, 'only mock assessment permitted')
    require(assessment['status'] in {'completed', 'partial'}
            and (assessment['status'] == 'completed') == (assessment['stop_reason'] == 'completed'),
            'inconsistent operational status')
    captured = set()
    for tool in assessment['tool_results']:
        require(tool['candidate_id'] == SYNTHETIC and tool['status'] == 'ok', 'invalid tool scope/status')
        if tool['tool'] == 'search_public':
            require(tool['website_url'] == SITE, 'cross-site search result')
        elif tool['tool'] == 'fetch_public_page':
            require(tool['source_url'] == SITE, 'cross-site fetch result')
            ids(tool['available_evidence_ids'], evidence)
        elif tool['tool'] == 'lookup_evidence':
            captured |= ids(tool['evidence_ids'], evidence)
        else:
            raise ValueError('unexpected tool result')
    selected = set()
    for finding in assessment['findings']:
        refs = ids(finding['evidence_ids'], evidence)
        require(bool(refs) and refs <= captured and not refs & selected, 'invalid finding references')
        require(all(evidence[e]['status'] == 'finding' and evidence[e]['check_id'] == finding['check_id'] for e in refs),
                'finding is unsupported or has wrong check ID')
        selected |= refs
    require(assessment['status'] == 'completed' or not selected, 'partial runtime must not emit findings')
    expected_unknowns = Counter((o['check_id'], o['status'], eid) if eid in captured else
                                (o['check_id'], 'not_run', None)
                                for eid, o in evidence.items() if eid not in captured or o['status'] in UNCERTAIN)
    expected_unknowns[('purchase_intent', 'unknown', None)] += 1
    actual_unknowns = Counter((u['check_id'], u['status'], u['evidence_id']) for u in assessment['unknowns'])
    require(actual_unknowns == expected_unknowns, 'unknown/blocked/not-run evidence mismatch')
    unknown_refs = {eid for _, _, eid in actual_unknowns if eid is not None}
    require(ids(assessment['evidence_ids'], evidence) == selected | unknown_refs, 'assessment evidence list mismatch')
    baseline = {eid for eid, o in evidence.items() if o['status'] == 'finding'}
    return {'schema_version': 1, 'candidate': candidate, 'fixture_candidate_id': SYNTHETIC,
            'identity_basis': 'explicit synthetic seed mapping, not real-world identity resolution',
            'audit': audit, 'contacts': contacts, 'assessment': assessment,
            'baseline': {'finding_evidence_ids': sorted(baseline), 'model_calls': 0},
            'comparison': {'shared': sorted(baseline & selected), 'baseline_only': sorted(baseline - selected),
                           'mock_only': sorted(selected - baseline)},
            'outcome': 'inconclusive', 'purchase_intent': 'unknown'}


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def reproduce():
    """Execute unchanged producer CLIs on fixed fixtures; all generated files are temporary."""
    commands = []

    def run(probe, script, *args, code=0):
        command = [sys.executable, str(ROOT / probe / script), *map(str, args)]
        result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', timeout=30,
                                cwd=ROOT / probe)
        require(result.returncode == code, f'{probe}/{script}: expected exit {code}, got {result.returncode}: {result.stderr}')
        commands.append({'probe': probe, 'args': list(map(str, args)), 'exit': result.returncode,
                         'stderr': result.stderr.strip()})
        return json.loads(result.stdout) if result.stdout.strip() else None

    def fixture(probe, name):
        return ROOT / probe / 'fixtures' / name

    def expected(actual, probe, name):
        require(actual == load(fixture(probe, name)), f'{probe} expected output mismatch: {name}')

    with tempfile.TemporaryDirectory(prefix='vsph-m0-') as temp:
        directory = Path(temp)
        original = run('discovery', 'discovery.py', '--fixture', fixture('discovery', 'recorded_directory_ok.json'), '--query', QUERY)
        expected(original, 'discovery', 'expected_candidates.json')
        source_states = {}
        for case, status in [('blocked', 'blocked'), ('quota', 'quota_exhausted')]:
            output = run('discovery', 'discovery.py', '--fixture', fixture('discovery', f'recorded_directory_{case}.json'), '--query', QUERY, code=3)
            require(output['result_status'] == status and not output['candidates'], 'source failure semantics changed')
            source_states[case] = output
        seed = directory / 'seed.csv'
        seed.write_text('business_name,website_url,source_url,observed_at\nExample Shop,https://shop.example.test/,https://seed.example.test/shop,2026-12-07T00:00:00Z\n', encoding='utf-8')
        discovery = run('discovery', 'discovery.py', '--seeds', seed)
        native = run('runtime', 'runtime.py', '--fixture', fixture('runtime', 'audit.json'), '--provider', 'openai', '--checkpoint', directory / 'native.json')
        expected(native, 'runtime', 'expected_openai.json')
        integrated = {}
        for case, contact_case, expected_findings in [('healthy', 'missing', []), ('broken', 'positive', ['e-a-04-02', 'e-a-07-03', 'e-a-10-04']), ('blocked', 'ambiguous', [])]:
            audit = run('website', 'audit.py', '--url', SITE, '--fixture', fixture('website', f'{case}.json'))
            if case == 'broken':
                expected(audit, 'website', 'expected_broken.json')
            contact_path = fixture('contacts', f'{contact_case}.json')
            contacts = run('contacts', 'contacts.py', '--fixture', contact_path)
            if contact_case == 'positive':
                expected(contacts, 'contacts', 'expected_positive.json')
            else:
                require(all(c['status'] == 'unknown' for c in contacts['contacts']), 'unknown contact lost')
            path = directory / f'{case}-audit.json'
            path.write_text(json.dumps(audit, ensure_ascii=False), encoding='utf-8')
            for provider in ('openai', 'ollama'):
                checkpoint = directory / f'{case}-{provider}.json'
                args = ('--fixture', path, '--provider', provider, '--checkpoint', checkpoint)
                result = run('runtime', 'runtime.py', *args)
                joined = join(discovery, audit, load(contact_path), contacts, result)
                require(joined['baseline']['finding_evidence_ids'] == expected_findings and
                        not joined['comparison']['baseline_only'] and not joined['comparison']['mock_only'],
                        'baseline/mock disagreement')
                if case == 'blocked':
                    require(audit['observations'][0]['status'] == 'blocked', 'blocked site treated as failure')
                integrated[f'{case}-{provider}'] = joined
            if case == 'broken':
                for flag in ('--interrupt-before-commit', '--interrupt-after-tool'):
                    args = ('--fixture', path, '--provider', 'openai', '--checkpoint', directory / f'{flag}.json')
                    run('runtime', 'runtime.py', *args, flag, '3', code=75)
                    recovered = run('runtime', 'runtime.py', *args)
                    require(recovered == integrated['broken-openai']['assessment'], 'recovered result differs')
                    require(run('runtime', 'runtime.py', *args) == recovered, 'terminal replay differs')
                partial = run('runtime', 'runtime.py', '--fixture', path, '--provider', 'openai',
                              '--checkpoint', directory / 'partial.json', '--max-tool-calls', '1', code=1)
                integrated['broken-budget-limited'] = join(discovery, audit, load(contact_path), contacts, partial)
        return {'schema_version': 1, 'mode': 'synthetic_fixture_replay', 'original_discovery': original,
                'source_failures': source_states, 'original_runtime': native, 'investigations': integrated,
                'commands': commands}


if __name__ == '__main__':
    try:
        print(json.dumps(reproduce(), indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        print(f'Integration failed: {error}', file=sys.stderr)
        sys.exit(1)
