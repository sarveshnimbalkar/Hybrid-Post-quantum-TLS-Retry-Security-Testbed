import copy
import unittest

from pqc_evidence import validate_record


def good_record(group='x25519mlkem768', policy='require_hybrid'):
    return {'case': 'control', 'policy': policy, 'operation_id': 'op1',
            'cleanup_ok': True, 'transport_complete': True, 'fixture_ok': True, 'capture_complete': True,
            'independent_groups': {'1': group},
            'client': {'exit_code': 0, 'groups': [group], 'statuses': [200],
                       'ack_tokens': ['op1:1'], 'cert_verified_count': 1},
            'events': [
                {'seq': 1, 'event': 'tcp_accept', 'connection_id': 1, 'context_id': 'hybrid'},
                {'seq': 2, 'event': 'handshake_complete', 'connection_id': 1,
                 'version': 'TLSv1.3', 'session_reused': False},
                {'seq': 3, 'event': 'request_received', 'connection_id': 1,
                 'operation_id': 'op1', 'planned_status': 200},
                {'seq': 4, 'event': 'response_written', 'connection_id': 1,
                 'status': 200, 'token': 'op1:1'}]}


class EvidenceTests(unittest.TestCase):
    def test_policy_not_fixture_defines_violation(self):
        record = good_record('x25519')
        record['expected'] = {'groups': ['x25519'], 'statuses': [200]}
        self.assertEqual(validate_record(record)['verdict'], 'violation')

    def test_permitted_classical(self):
        self.assertEqual(validate_record(good_record('x25519', 'allow_classical'))['verdict'], 'compliant')
        self.assertEqual(validate_record(good_record('unknown', 'allow_classical'))['verdict'], 'inconclusive')

    def test_expected_mismatch_is_diagnostic(self):
        record = good_record()
        record['expected'] = {'groups': ['x25519']}
        result = validate_record(record)
        self.assertEqual(result['verdict'], 'compliant')
        self.assertFalse(result['fixture_matches'])

    def test_corruptions_are_inconclusive(self):
        mutations = [
            lambda r: r['events'][2].update(connection_id=99),
            lambda r: r['events'].pop(1),
            lambda r: r['events'].pop(),
            lambda r: r['events'][3].update(seq=2),
            lambda r: r['client'].update(ack_tokens=['wrong']),
            lambda r: r['client'].update(statuses=[503]),
            lambda r: r.update(independent_groups={}),
            lambda r: r.update(independent_groups={'1': 'x25519'}),
            lambda r: r['events'][2].update(operation_id='other'),
            lambda r: r['events'][1].update(session_reused=True),
            lambda r: r.update(cleanup_ok=False),
            lambda r: r.update(expected={'transition': True}),
            lambda r: r['events'][3].update(token=None),
        ]
        for mutate in mutations:
            record = good_record()
            mutate(record)
            with self.subTest(record=record):
                self.assertEqual(validate_record(record)['verdict'], 'inconclusive')

    def test_refusal_is_compliant(self):
        record = good_record()
        record['events'] = record['events'][:1] + [{
            'seq': 2, 'event': 'handshake_failed', 'connection_id': 1,
            'reason': 'NO_SUITABLE_KEY_SHARE'}]
        record['independent_groups'] = {}
        record['client'] = {'exit_code': 35, 'groups': [], 'statuses': [],
                            'ack_tokens': [], 'cert_verified_count': 0}
        self.assertEqual(validate_record(record)['verdict'], 'compliant')
        record['events'][1]['reason'] = 'certificate expired'
        self.assertEqual(validate_record(record)['verdict'], 'inconclusive')

    def test_malformed_never_becomes_compliant(self):
        for record in ({}, {'policy': None}, None):
            self.assertEqual(validate_record(record)['verdict'], 'inconclusive')

    def test_transition_order(self):
        record = good_record()
        record['events'][2]['planned_status'] = 503
        record['events'][3].update(status=503, token=None)
        record['events'] += [
            {'seq': 5, 'event': 'capability_changed', 'context_id': 'classical'},
            {'seq': 6, 'event': 'tcp_accept', 'connection_id': 2, 'context_id': 'classical'},
            {'seq': 7, 'event': 'handshake_failed', 'connection_id': 2,
             'reason': 'NO_SUITABLE_KEY_SHARE'}]
        record['expected'] = {'transition': True}
        record['client'].update(exit_code=35, statuses=[503], ack_tokens=[])
        self.assertEqual(validate_record(record)['verdict'], 'compliant')
        record['events'][5]['context_id'] = 'hybrid'
        self.assertEqual(validate_record(record)['verdict'], 'inconclusive')

    def test_certificate_refusal_requires_client_corroboration(self):
        record = good_record()
        record['events'] = record['events'][:1] + [{
            'seq': 2, 'event': 'handshake_failed', 'connection_id': 1,
            'reason': 'TLSV1_ALERT_UNKNOWN_CA'}]
        record['client'] = {'exit_code': 60, 'groups': [], 'statuses': [],
                            'ack_tokens': [], 'cert_verified_count': 0, 'certificate_error': True}
        self.assertEqual(validate_record(record)['verdict'], 'compliant')
        record['client']['certificate_error'] = False
        self.assertEqual(validate_record(record)['verdict'], 'inconclusive')

    def test_certificate_refusal_after_server_handshake_completion(self):
        record = good_record()
        record['events'] = record['events'][:2]
        record['events'] += [
            {'seq': 3, 'event': 'tcp_accept', 'connection_id': 2, 'context_id': 'hybrid'},
            {'seq': 4, 'event': 'handshake_complete', 'connection_id': 2,
             'version': 'TLSv1.3', 'session_reused': False}]
        record['independent_groups']['2'] = 'x25519mlkem768'
        record['client'] = {'exit_code': 60, 'groups': ['x25519mlkem768'] * 2,
                            'statuses': [], 'ack_tokens': [], 'cert_verified_count': 0,
                            'certificate_error': True}
        self.assertEqual(validate_record(record)['verdict'], 'compliant')
        record['events'] += [
            {'seq': 5, 'event': 'request_received', 'connection_id': 2,
             'operation_id': 'op1', 'planned_status': 200},
            {'seq': 6, 'event': 'response_written', 'connection_id': 2,
             'status': 200, 'token': 'op1:2'}]
        record['client'].update(statuses=[200], ack_tokens=['op1:2'])
        self.assertEqual(validate_record(record)['verdict'], 'inconclusive')

    def test_matching_wrong_tokens_are_not_valid_correlation(self):
        record = good_record()
        record['events'][3]['token'] = 'different-operation:99'
        record['client']['ack_tokens'] = ['different-operation:99']
        result = validate_record(record)
        self.assertEqual(result['verdict'], 'inconclusive')
        self.assertIn('acknowledgement token is not bound to operation and connection', result['reasons'])


if __name__ == '__main__':
    unittest.main()
