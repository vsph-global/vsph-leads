import json
from pathlib import Path
import subprocess
import sys
import unittest

from audit import Replay, audit

ROOT = Path(__file__).resolve().parents[1]
URL = 'https://shop.example.test/'
LINK = URL + 'services'
STAMP = '2026-12-07T00:00:00Z'
HTML = '<html><head><title>Shop</title><meta name="description" content="Services"></head><body><h1>Shop</h1><a href="/services">Services</a><a href="mailto:info@example.test">Email us</a></body></html>'


def response(body=HTML, status=200, **updates):
    return dict(status=status, body=body, addresses=['93.184.216.34'], peer='93.184.216.34', elapsed_ms=10, content_type='text/html') | updates


def run(pages, **limits):
    replay = Replay(pages, **limits)
    result = audit('synthetic-001', URL, STAMP, replay)
    return result, replay


def statuses(result, check):
    return [o['status'] for o in result['observations'] if o['check_id'] == check]


class AuditTests(unittest.TestCase):
    def test_healthy(self):
        result, replay = run({URL: response(), LINK: response()})
        for check in ('A-01', 'A-04', 'A-07', 'A-10'):
            self.assertEqual(statuses(result, check), ['pass'])
        self.assertEqual(statuses(result, 'A-06'), ['not_run'])
        self.assertEqual(replay.requests, 2)
        self.assertEqual(result['schema_version'], 1)
        self.assertEqual(result['candidate_id'], 'synthetic-001')
        self.assertEqual(result['website_url'], URL)
        ids = [o['evidence_id'] for o in result['observations']]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(set(o['check_id'] for o in result['observations'])), 14)
        for o in result['observations']:
            self.assertEqual(o['captured_at'], STAMP)
            self.assertTrue(o['source_url'].startswith('https://'))
            self.assertIsInstance(o['limitations'], list)
            self.assertTrue('excerpt' in o or 'measured_value' in o)
        self.assertEqual(result, run({URL: response(), LINK: response()})[0])

    def test_broken_link_and_missing_metadata_enquiry(self):
        html = '<html><body><h1>Shop</h1><a href="/services">Services</a></body></html>'
        result, _ = run({URL: response(html), LINK: response('', 404)})
        for check in ('A-04', 'A-07', 'A-10'):
            self.assertEqual(statuses(result, check), ['finding'])
        self.assertEqual(statuses(result, 'A-01'), ['pass'])
        self.assertEqual(next(o for o in result['observations'] if o['check_id']=='A-07')['source_url'], LINK)

    def test_blocked_home(self):
        for code in (401, 403, 429):
            with self.subTest(code=code):
                result, replay = run({URL: response('', code)})
                self.assertEqual(statuses(result, 'A-01'), ['blocked'])
                self.assertEqual(statuses(result, 'A-04'), ['not_run'])
                self.assertEqual(replay.requests, 1)

    def test_link_statuses(self):
        for code, expected in [(403,'blocked'), (429,'blocked'), (503,'error'), (410,'finding')]:
            with self.subTest(code=code):
                result, _ = run({URL: response(), LINK: response('', code)})
                self.assertEqual(statuses(result, 'A-07'), [expected])

    def test_missing_replay_is_unknown(self):
        result, _ = run({URL: response()})
        self.assertEqual(statuses(result, 'A-07'), ['unknown'])
        result, _ = run({})
        self.assertEqual(statuses(result, 'A-01'), ['unknown'])

    def test_unavailable_home_is_error(self):
        for code in (404, 503):
            result, _ = run({URL: response('', code)})
            self.assertEqual(statuses(result, 'A-01'), ['error'])
            self.assertEqual(statuses(result, 'A-10'), ['not_run'])

    def test_private_dns_ipv4_ipv6_mixed_and_peer(self):
        for addresses, peer in [(['127.0.0.1'],'127.0.0.1'), (['::1'],'::1'), (['10.0.0.1'],'10.0.0.1'), (['fc00::1'],'fc00::1'), (['169.254.1.1'],'169.254.1.1'), (['93.184.216.34','192.168.1.1'],'93.184.216.34'), (['93.184.216.34'],'127.0.0.1'), (['93.184.216.34'],'8.8.8.8'), (['::ffff:127.0.0.1'],'::ffff:127.0.0.1')]:
            with self.subTest(addresses=addresses, peer=peer):
                result, _ = run({URL: response(addresses=addresses, peer=peer)})
                self.assertEqual(statuses(result, 'A-01'), ['blocked'])

    def test_unsafe_redirect(self):
        for target in ('http://127.0.0.1/', 'http://[::1]/', 'http://2130706433/', 'file:///tmp/a', '//evil.example.test/', 'https://user@shop.example.test/', 'https://shop.example.test:444/', 'https://shop.example.test/\\evil'):
            with self.subTest(target=target):
                result, replay = run({URL: response('', 302, location=target)})
                self.assertEqual(statuses(result, 'A-01'), ['blocked'])
                self.assertEqual(replay.requests, 1)

    def test_redirect_success_and_limit(self):
        target = URL+'home'
        pages = {URL: response('', 302, location='/home'), target: response(), LINK: response()}
        result, _ = run(pages)
        self.assertEqual(statuses(result, 'A-01'), ['pass'])
        result, replay = run(pages, max_redirects=0)
        self.assertEqual(statuses(result, 'A-01'), ['error'])
        self.assertEqual(replay.requests, 1)

    def test_redirect_loop(self):
        result, replay = run({URL: response('', 302, location='/')})
        self.assertEqual(statuses(result, 'A-01'), ['error'])
        self.assertEqual(replay.requests, 1)

    def test_timeout_and_total_time(self):
        result, _ = run({URL: response(elapsed_ms=101)}, timeout_ms=100)
        self.assertEqual(statuses(result, 'A-01'), ['error'])
        result, _ = run({URL: response(), LINK: response()}, total_ms=15)
        self.assertEqual(statuses(result, 'A-07'), ['error'])

    def test_response_and_total_byte_limits(self):
        size = len(HTML.encode())
        result, _ = run({URL: response()}, max_bytes=size-1)
        self.assertEqual(statuses(result, 'A-01'), ['error'])
        result, _ = run({URL: response(), LINK: response()}, total_bytes=size+1)
        self.assertEqual(statuses(result, 'A-07'), ['error'])

    def test_request_limit(self):
        result, replay = run({URL: response(), LINK: response()}, max_requests=1)
        self.assertEqual(statuses(result, 'A-07'), ['not_run'])
        self.assertEqual(replay.requests, 1)

    def test_malformed_record(self):
        for updates in ({'status': True}, {'status': 700}, {'body': []}, {'elapsed_ms': -1}, {'addresses': []}, {'content_type': 0}, {'peer':'invalid'}, {'status':302}):
            with self.subTest(updates=updates):
                result, _ = run({URL: response(**updates)})
                self.assertEqual(statuses(result, 'A-01'), ['error'])

    def test_non_html_and_dynamic_empty_unknown(self):
        result, _ = run({URL: response(content_type='application/json')})
        self.assertEqual(statuses(result, 'A-04'), ['not_run'])
        result, _ = run({URL: response('<html><body><div id="app"></div><script>render()</script></body></html>')})
        self.assertEqual(statuses(result, 'A-10'), ['unknown'])
        self.assertEqual(statuses(result, 'A-04'), ['unknown'])

    def test_hidden_and_script_links_not_evidence(self):
        html = '<html><body><h1>Shop</h1><div hidden><a href="/contact">Contact</a></div><script>"<a href=\"/contact\">Contact</a>"</script><a href="https://other.example.test/">External</a></body></html>'
        result, replay = run({URL: response(html)})
        self.assertEqual(statuses(result, 'A-10'), ['finding'])
        self.assertEqual(statuses(result, 'A-07'), ['unknown'])
        self.assertEqual(replay.requests, 1)

    def test_enquiry_requires_relevant_form_or_channel(self):
        for markup, expected in [('<form action="/search"></form>', 'finding'), ('<form aria-label="Contact us"></form>', 'pass'), ('<a href="mailto:not-an-email">Email</a>', 'finding'), ('<a href="tel:abcde">Call</a>', 'finding'), ('<base href="https://other.example.test/"><a href="/contact">Contact</a>', 'unknown')]:
            with self.subTest(markup=markup):
                result, _ = run({URL: response('<html><body><h1>Shop</h1>'+markup+'</body></html>')})
                self.assertEqual(statuses(result, 'A-10'), [expected])

    def test_markup_nesting_cap(self):
        result, _ = run({URL: response('<html><body>' + '<div>'*129 + 'Text' + '</div>'*129 + '</body></html>')})
        self.assertEqual(statuses(result, 'A-04'), ['unknown'])

    def test_invalid_input(self):
        for url in ('https://127.0.0.1/', 'https://[::1]/', 'https://real.example.com/', 'https://shop.example.test:bad/'):
            with self.assertRaises(ValueError):
                audit('synthetic-001', url, STAMP, Replay({}))
        with self.assertRaises(ValueError):
            audit('synthetic-001', URL, '2026-12-07T00:00:00', Replay({}))

    def test_cli_fixtures(self):
        for name, expected in [('healthy','pass'),('broken','finding')]:
            proc = subprocess.run([sys.executable, str(ROOT/'audit.py'), '--url', URL, '--fixture', str(ROOT/'fixtures'/f'{name}.json')], capture_output=True, text=True, timeout=10)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            result = json.loads(proc.stdout)
            self.assertEqual(statuses(result, 'A-07'), [expected])
            self.assertIn('simulated_elapsed_ms', proc.stderr)


if __name__ == '__main__':
    unittest.main()
