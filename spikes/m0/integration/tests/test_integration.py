import copy
import unittest

from integration import join


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.url = 'https://shop.example.test/'
        self.time = '2026-12-07T00:00:00Z'
        self.candidate = 'cand_4013dbdcc4db56d2'
        self.synthetic = 'synthetic-001'
        self.discovery = {'schema_version': 1, 'result_status': 'ok', 'candidates': [
            {'candidate_id': self.candidate, 'name': 'Example Shop', 'website_url': self.url,
             'result_status': 'found'}]}
        self.audit = {'schema_version': 1, 'candidate_id': self.synthetic, 'website_url': self.url,
                      'observations': [self.observation('e1', 'A-04', 'finding'),
                                       self.observation('e2', 'A-07', 'blocked'),
                                       self.observation('e3', 'A-06', 'not_run'),
                                       self.observation('e4', 'A-01', 'pass'),
                                       self.observation('e5', 'A-10', 'unknown')]}
        self.contact_input = {'candidate_id': self.synthetic, 'company_name': 'Example Shop',
                              'website_url': self.url, 'captured_at': self.time, 'pages': []}
        self.contacts = {'schema_version': 1, 'candidate_id': self.synthetic, 'contacts': [
            {'status': 'unknown', 'source_url': self.url, 'captured_at': self.time,
             'excerpt': 'No supported contact evidence.', 'relevance_reason': 'No matching source.',
             'limitations': ['No matching source examined; URL/time are fixture target metadata.']}]}
        self.assessment = {'schema_version': 1, 'candidate_id': self.synthetic, 'provider': 'openai',
                           'provider_mode': 'mock', 'status': 'completed', 'stop_reason': 'completed',
                           'findings': [{'check_id': 'A-04', 'evidence_ids': ['e1']}],
                           'evidence_ids': ['e1', 'e2', 'e3', 'e5'],
                           'unknowns': [{'check_id': 'A-07', 'status': 'blocked', 'evidence_id': 'e2'},
                                        {'check_id': 'A-06', 'status': 'not_run', 'evidence_id': 'e3'},
                                        {'check_id': 'A-10', 'status': 'unknown', 'evidence_id': 'e5'},
                                        {'check_id': 'purchase_intent', 'status': 'unknown', 'evidence_id': None}],
                           'tool_results': [{'tool': 'search_public', 'status': 'ok', 'candidate_id': self.synthetic, 'website_url': self.url},
                                            {'tool': 'fetch_public_page', 'status': 'ok', 'candidate_id': self.synthetic, 'source_url': self.url, 'available_evidence_ids': ['e1', 'e2', 'e3', 'e4', 'e5']},
                                            {'tool': 'lookup_evidence', 'status': 'ok', 'candidate_id': self.synthetic, 'evidence_ids': ['e1', 'e2', 'e3', 'e4', 'e5']}],
                           'usage': {'model_calls': 4, 'tool_calls': 3, 'paid_requests': 0}}

    def observation(self, evidence_id, check_id, status):
        return {'evidence_id': evidence_id, 'check_id': check_id, 'status': status,
                'source_url': self.url, 'captured_at': self.time, 'excerpt': 'Synthetic', 'limitations': []}

    def joined(self):
        return join(self.discovery, self.audit, self.contact_input, self.contacts, self.assessment)

    def test_join_keeps_original_identity_and_unknowns(self):
        result = self.joined()
        self.assertEqual(result['candidate']['candidate_id'], self.candidate)
        self.assertEqual(result['audit'], self.audit)
        self.assertEqual(result['contacts'], self.contacts)
        self.assertEqual(result['baseline']['finding_evidence_ids'], ['e1'])
        self.assertEqual(result['comparison']['mock_only'], [])
        self.assertEqual(result['comparison']['baseline_only'], [])
        self.assertEqual(result['outcome'], 'inconclusive')
        self.assertEqual(result['assessment'], self.assessment)

    def test_cross_candidate_or_site_rejected(self):
        for document, field, wrong in [(self.audit, 'candidate_id', 'synthetic-other'),
                                       (self.audit, 'website_url', 'https://other.test/'),
                                       (self.contact_input, 'company_name', 'Other Shop'),
                                       (self.contacts, 'candidate_id', 'synthetic-other'),
                                       (self.assessment, 'candidate_id', 'synthetic-other'),
                                       (self.discovery['candidates'][0], 'name', 'Other Shop')]:
            with self.subTest(field=field, wrong=wrong):
                original = document[field]
                document[field] = wrong
                with self.assertRaises(ValueError):
                    self.joined()
                document[field] = original

    def test_finding_must_be_captured_and_correct_check(self):
        for eid, check in [('e2', 'A-07'), ('e4', 'A-01'), ('e1', 'A-07'), ('missing', 'A-04')]:
            with self.subTest(eid=eid, check=check):
                self.assessment['findings'] = [{'check_id': check, 'evidence_ids': [eid]}]
                with self.assertRaises(ValueError):
                    self.joined()
        self.assessment['findings'] = [{'check_id': 'A-04', 'evidence_ids': ['e1']}]
        self.assessment['tool_results'][-1]['evidence_ids'].remove('e1')
        with self.assertRaises(ValueError):
            self.joined()

    def test_unknown_status_cannot_be_changed_or_dropped(self):
        self.assessment['unknowns'][0]['status'] = 'unknown'
        with self.assertRaises(ValueError):
            self.joined()
        self.assessment['unknowns'].pop(0)
        self.assessment['evidence_ids'].remove('e2')
        with self.assertRaises(ValueError):
            self.joined()

    def test_duplicate_or_cross_site_evidence_rejected(self):
        self.audit['observations'].append(copy.deepcopy(self.audit['observations'][0]))
        with self.assertRaises(ValueError):
            self.joined()
        self.audit['observations'].pop()
        self.audit['observations'][0]['source_url'] = 'https://other.test/'
        with self.assertRaises(ValueError):
            self.joined()

    def test_unknown_contact_cannot_carry_value(self):
        self.contacts['contacts'][0]['channel'] = 'sales@shop.example.test'
        with self.assertRaises(ValueError):
            self.joined()

    def test_supported_contact_requires_matching_fixture_page(self):
        contact = self.contacts['contacts'][0]
        contact.update(status='supported', role='owner', source_url=self.url + 'about')
        with self.assertRaises(ValueError):
            self.joined()
        self.contact_input['pages'].append({'candidate_id': self.synthetic, 'source_url': self.url + 'about',
                                           'captured_at': self.time})
        self.assertEqual(self.joined()['contacts']['contacts'][0]['role'], 'owner')

    def test_missing_or_ambiguous_discovery_not_joined(self):
        self.discovery['candidates'][0]['result_status'] = 'not_discovered'
        self.discovery['candidates'][0]['website_url'] = None
        with self.assertRaises(ValueError):
            self.joined()
        self.discovery['candidates'][0].update(result_status='found', website_url=self.url)
        self.discovery['candidates'].append(copy.deepcopy(self.discovery['candidates'][0]))
        with self.assertRaises(ValueError):
            self.joined()

    def test_partial_assessment_retains_uncaptured_as_not_run(self):
        self.assessment.update(status='partial', stop_reason='tool_budget_exhausted', findings=[], evidence_ids=[],
                               tool_results=self.assessment['tool_results'][:1], usage={'model_calls': 2, 'tool_calls': 1, 'paid_requests': 0})
        self.assessment['unknowns'] = [dict(check_id=o['check_id'], status='not_run', evidence_id=None)
                                       for o in self.audit['observations']] + [self.assessment['unknowns'][-1]]
        result = self.joined()
        self.assertEqual(result['comparison']['baseline_only'], ['e1'])
        self.assertEqual(result['assessment']['stop_reason'], 'tool_budget_exhausted')
        self.assertEqual(result['audit']['observations'][1]['status'], 'blocked')

    def test_cross_candidate_tool_result_or_unlisted_reference_rejected(self):
        self.assessment['tool_results'][0]['candidate_id'] = 'synthetic-other'
        with self.assertRaises(ValueError):
            self.joined()
        self.assessment['tool_results'][0]['candidate_id'] = self.synthetic
        self.assessment['evidence_ids'].append('e4')
        with self.assertRaises(ValueError):
            self.joined()


if __name__ == '__main__':
    unittest.main()
