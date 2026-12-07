"""Conservative evidence oracle for local TLS fixtures; no expected-result oracle."""

HYBRID_GROUPS = frozenset({'x25519mlkem768', 'secp256r1mlkem768', 'secp384r1mlkem1024'})


def validate_record(record):
    """Return verdict/reasons and separate fixture diagnostics; never raise on bad data.

    independent_groups maps connection IDs to independently observed group names.
    client.groups is ordered by successful handshake. Both must agree. Tokens are
    checked for every response_written event containing a nonempty token.
    expected is exclusively fixture diagnostics and cannot define compliance.
    """
    problems = []
    diagnostics = []
    connections = {}
    completed = []
    requests = []
    responses = []
    transitions = []
    current_context = None
    try:
        policy = record['policy']
        operation = record['operation_id']
        if policy not in ('require_hybrid', 'allow_classical') or not operation:
            problems.append('invalid policy or operation identifier')
        for flag in ('cleanup_ok', 'transport_complete', 'fixture_ok', 'capture_complete'):
            if record.get(flag) is not True:
                problems.append(f'{flag} is not true')
        events = record['events']
        if not events:
            problems.append('empty event graph')
        seqs = [e['seq'] for e in events]
        if any(not isinstance(s, int) for s in seqs) or any(a >= b for a, b in zip(seqs, seqs[1:])):
            problems.append('event sequence is not strictly increasing')
        for event in events:
            kind = event['event']
            if kind == 'capability_changed':
                if not responses:
                    problems.append('capability change precedes response')
                current_context = event['context_id']
                transitions.append(event)
                continue
            cid = event['connection_id']
            if kind == 'tcp_accept':
                if cid in connections:
                    problems.append('duplicate accept')
                    continue
                context = event['context_id']
                if current_context is None:
                    current_context = context
                if context != current_context:
                    problems.append('accept context differs from active context')
                connections[cid] = {'accept': event, 'terminal': None, 'requests': [], 'responses': []}
                continue
            if cid not in connections:
                problems.append('orphan connection event')
                continue
            state = connections[cid]
            if event.get('context_id', state['accept']['context_id']) != state['accept']['context_id']:
                problems.append('connection context changed')
            if kind in ('handshake_complete', 'handshake_failed'):
                if state['terminal'] is not None:
                    problems.append('duplicate handshake terminal')
                state['terminal'] = kind
                if kind == 'handshake_complete':
                    completed.append(cid)
                    if event.get('version') != 'TLSv1.3' or event.get('session_reused') is not False:
                        problems.append('unsupported handshake mode')
                elif not any(reason in event.get('reason', '') for reason in (
                        'NO_SUITABLE_KEY_SHARE', 'SSLV3_ALERT_BAD_CERTIFICATE',
                        'TLSV1_ALERT_UNKNOWN_CA', 'SSLV3_ALERT_CERTIFICATE_UNKNOWN')):
                    problems.append('unexpected handshake failure')
            elif kind == 'request_received':
                if state['terminal'] != 'handshake_complete':
                    problems.append('request without successful handshake')
                if event.get('operation_id') != operation:
                    problems.append('operation mismatch')
                state['requests'].append(event)
                requests.append(event)
            elif kind == 'response_written':
                if event.get('status') == 200 and not event.get('token'):
                    problems.append('successful response lacks operation acknowledgement')
                if event.get('token') and event['token'] != f'{operation}:{cid}':
                    problems.append('acknowledgement token is not bound to operation and connection')
                if len(state['responses']) >= len(state['requests']):
                    problems.append('response without request')
                else:
                    request = state['requests'][len(state['responses'])]
                    if request.get('planned_status') != event.get('status'):
                        problems.append('written status differs from plan')
                state['responses'].append(event)
                responses.append(event)
            else:
                problems.append('unknown event type')
        for state in connections.values():
            if state['terminal'] is None:
                problems.append('accept without terminal handshake')
            if len(state['requests']) != len(state['responses']):
                problems.append('request without completed response')
        client = record['client']
        statuses = [e['status'] for e in responses]
        tokens = [e['token'] for e in responses if e.get('token')]
        if client['statuses'] != statuses:
            problems.append('client and server statuses disagree')
        if client['ack_tokens'] != tokens:
            problems.append('client and server acknowledgement tokens disagree')
        client_certificate_refusal = (client.get('certificate_error') is True
                                      and client.get('exit_code') == 60
                                      and not requests and not responses
                                      and not client['statuses'] and not client['ack_tokens']
                                      and client['cert_verified_count'] == 0)
        if client['cert_verified_count'] != len(completed) and not client_certificate_refusal:
            problems.append('certificate evidence count mismatch')
        if client.get('certificate_error') is True and not client_certificate_refusal:
            problems.append('certificate error without clean authenticated refusal')
        groups = [g.casefold() for g in client['groups']]
        independent = {str(k): v.casefold() for k, v in record.get('independent_groups', {}).items()}
        if any(group not in HYBRID_GROUPS | {'x25519'} for group in independent.values()):
            problems.append('unsupported independent group identifier')
        if len(groups) != len(completed):
            problems.append('client group count mismatch')
        if not {str(c) for c in completed}.issubset(independent) or not set(independent).issubset({str(c) for c in connections}):
            problems.append('missing or extra independent group evidence')
        elif groups != [independent[str(c)] for c in completed]:
            problems.append('client and independent groups disagree')
        if 'attempts' in client:
            attempts = client['attempts']
            if [a['connection_id'] for a in attempts] != completed or [a['group'].casefold() for a in attempts] != groups:
                problems.append('client attempt binding mismatch')
        failures = sum(s['terminal'] == 'handshake_failed' for s in connections.values())
        certificate_failure = any(any(reason in e.get('reason', '') for reason in (
            'SSLV3_ALERT_BAD_CERTIFICATE', 'TLSV1_ALERT_UNKNOWN_CA', 'SSLV3_ALERT_CERTIFICATE_UNKNOWN'))
            for e in events if e['event'] == 'handshake_failed')
        if certificate_failure and client.get('certificate_error') is not True:
            problems.append('certificate refusal lacks client corroboration')
        if client['exit_code'] != (60 if certificate_failure or client_certificate_refusal else 35 if failures else 0):
            problems.append('unexpected client exit code')
        expected = record.get('expected', {})
        if 'statuses' in expected and statuses != expected['statuses']:
            diagnostics.append('fixture status mismatch')
        if 'groups' in expected and groups != [g.casefold() for g in expected['groups']]:
            diagnostics.append('fixture group mismatch')
        if expected.get('transition'):
            if len(transitions) != 1:
                problems.append('missing or duplicate capability transition')
            else:
                transition = transitions[0]
                before = [s for s in connections.values() if s['accept']['seq'] < transition['seq']]
                after = [s for s in connections.values() if s['accept']['seq'] > transition['seq']]
                if not before or not after or any(s['accept']['context_id'] == transition['context_id'] for s in before):
                    problems.append('invalid capability transition boundary')
                prior_responses = [e for e in responses if e['seq'] < transition['seq']]
                if not prior_responses or prior_responses[-1]['status'] != 503:
                    problems.append('capability transition is not after retry response')
        violation = policy == 'require_hybrid' and any(
            independent.get(str(e['connection_id'])) not in HYBRID_GROUPS for e in requests)
    except (KeyError, TypeError, AttributeError, ValueError) as exc:
        problems.append(f'malformed evidence: {type(exc).__name__}')
        violation = False
    reasons = list(dict.fromkeys(problems))
    return {'verdict': 'inconclusive' if reasons else 'violation' if violation else 'compliant',
            'reasons': reasons, 'fixture_matches': not diagnostics,
            'fixture_diagnostics': diagnostics}
