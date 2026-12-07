"""Bounded local conformance experiment; no universal security or novelty claim."""
import hashlib
import copy
import http.server
import json
import pathlib
import re
import ssl
import subprocess
import sys
import threading
import time
import uuid

ROOT = pathlib.Path(__file__).resolve().parent
# Direct script execution must also work from an unrelated working directory.
_search_path = sys.path[:]
try:
    package_root = next((parent for parent in ROOT.parents
                         if (parent / 'pqc_model').is_dir()), ROOT.parent)
    sys.path.insert(0, str(package_root))
    from pqc_model.toolchain import discover_tool
finally:
    sys.path[:] = _search_path
    del _search_path

CURL = discover_tool('curl')
OPENSSL = discover_tool('openssl')


def write_json(path, value):
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, indent=2), encoding='utf-8')
    temporary.replace(path)


def context(cert, key, classical=False):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.maximum_version = ssl.TLSVersion.TLSv1_3
    ctx.options |= ssl.OP_NO_TICKET
    ctx.num_tickets = 0
    ctx.load_cert_chain(cert, key)
    if classical:
        ctx.set_ecdh_curve('X25519')
    return ctx


class Server(http.server.HTTPServer):
    def __init__(self, cert, key, spec, operation):
        self.events = []
        self.events_lock = threading.Lock()
        self.active_socket = None
        self.counter = 0
        self.spec = spec
        self.operation = operation
        self.contexts = {'hybrid_enabled': context(cert, key),
                         'classical_only': context(cert, key, True)}
        self.context_id = 'classical_only' if spec.get('classical') else 'hybrid_enabled'
        self.stop_requested = threading.Event()
        super().__init__(('127.0.0.1', 0), Handler)
        self.timeout = 0.1
        self.worker = threading.Thread(target=self.loop, daemon=True)

    def event(self, event, **fields):
        with self.events_lock:
            self.events.append({'seq': len(self.events), 'event': event,
                                'monotonic_ns': time.monotonic_ns(), **fields})

    def loop(self):
        while not self.stop_requested.is_set():
            self.handle_request()

    def get_request(self):
        raw, address = self.socket.accept()
        self.active_socket = raw
        raw.settimeout(1.5)
        self.counter += 1
        cid, ctxid = self.counter, self.context_id
        self.event('tcp_accept', connection_id=cid, context_id=ctxid, peer_port=address[1])
        try:
            conn = self.contexts[ctxid].wrap_socket(raw, server_side=True)
        except Exception as exc:
            self.event('handshake_failed', connection_id=cid, context_id=ctxid, reason=str(exc))
            raw.close()
            raise
        conn.pilot_connection_id = cid
        self.active_socket = conn
        self.event('handshake_complete', connection_id=cid, context_id=ctxid,
                   version=conn.version(), session_reused=conn.session_reused)
        return conn, address

    def handle_error(self, request, client_address):
        self.event('fixture_error', reason='HTTP request handler failed')

    def close_bounded(self, timeout=3):
        self.stop_requested.set()
        if self.active_socket is not None:
            try:
                self.active_socket.close()
            except OSError:
                pass
        self.worker.join(timeout)
        self.server_close()
        return not self.worker.is_alive()


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def do_GET(self):
        server = self.server
        cid = self.connection.pilot_connection_id
        status = 503 if not any(e['event'] == 'request_received' for e in server.events) else 200
        operation = self.path.lstrip('/')
        token = f'{operation}:{cid}' if status == 200 else None
        server.event('request_received', connection_id=cid, operation_id=operation,
                     planned_status=status)
        body = (f'PQC_ACK:{token}\n' if token else 'retry requested\n').encode()
        self.send_response(status)
        self.send_header('Connection', 'close')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        self.wfile.flush()
        server.event('response_written', connection_id=cid, status=status, token=token)
        if status == 503 and server.spec.get('transition'):
            server.context_id = 'classical_only'
            server.event('capability_changed', context_id=server.context_id)
        self.close_connection = True

    def log_message(self, *_):
        pass


SPECS = [
    {'case': 'strict_hybrid_retry', 'policy': 'require_hybrid', 'statuses': [503, 200],
     'groups': ['x25519mlkem768', 'x25519mlkem768']},
    {'case': 'strict_classical_refusal', 'policy': 'require_hybrid', 'classical': True,
     'statuses': [], 'groups': []},
    {'case': 'permitted_classical_retry', 'policy': 'allow_classical', 'classical': True,
     'statuses': [503, 200], 'groups': ['x25519', 'x25519']},
    {'case': 'strict_transition', 'policy': 'require_hybrid', 'transition': True,
     'statuses': [503], 'groups': ['x25519mlkem768']},
    {'case': 'permitted_transition', 'policy': 'allow_classical', 'transition': True,
     'statuses': [503, 200], 'groups': ['x25519mlkem768', 'x25519']},
    {'case': 'wrong_hostname', 'policy': 'require_hybrid', 'hostname': 'wrong.local',
     'failure_kind': 'certificate', 'statuses': [], 'groups': ['x25519mlkem768'] * 2},
    {'case': 'untrusted_certificate', 'policy': 'require_hybrid', 'untrusted': True,
     'failure_kind': 'certificate', 'statuses': [], 'groups': ['x25519mlkem768'] * 2},
]


def run_case(spec, cert, key, untrusted_cert, out):
    from pqc_wire import WireRelay
    from pqc_evidence import validate_record
    operation = f"{spec['case']}-{uuid.uuid4().hex}"
    server = relay = None
    result = None
    error = None
    elapsed = None
    cleanup_ok = True
    command = []
    try:
        server = Server(cert, key, spec, operation)
        server.worker.start()
        relay = WireRelay(server.server_port).start()
        hostname = spec.get('hostname', 'localhost')
        group_list = 'X25519MLKEM768' if spec['policy'] == 'require_hybrid' else 'X25519MLKEM768:X25519'
        command = [str(CURL), '-q', '--verbose', '--show-error', '--http1.1', '--tlsv1.3',
                   '--tls-max', '1.3', '--no-sessionid', '--noproxy', hostname,
                   '--ipv4', '--resolve', f'{hostname}:{relay.port}:127.0.0.1',
                   '--cacert', (untrusted_cert if spec.get('untrusted') else cert).as_posix(),
                   '--curves', group_list, '--retry', '1', '--retry-all-errors',
                   '--retry-delay', '1', '--retry-max-time', '8', '--connect-timeout', '2',
                   '--max-time', '3', f'https://{hostname}:{relay.port}/{operation}']
        started = time.monotonic()
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=12)
        finally:
            elapsed = time.monotonic() - started
    except Exception as exc:
        error = repr(exc)
    finally:
        cleanup_started = time.monotonic()
        if relay is not None:
            cleanup_ok = relay.close(timeout=3) and cleanup_ok
        if server is not None:
            cleanup_ok = server.close_bounded(timeout=3) and cleanup_ok
        cleanup_elapsed = time.monotonic() - cleanup_started
    trace = result.stderr if result else ''
    body = result.stdout if result else ''
    if server:
        with server.events_lock:
            events = copy.deepcopy(server.events)
    else:
        events = []
    wire = copy.deepcopy(relay.observations) if relay else []
    completed = [e for e in events if e['event'] == 'handshake_complete']
    groups = [g.casefold() for g in re.findall(
        r'^\* SSL connection using TLSv1\.3 / [^/]+ / ([^/\s]+)', trace, re.MULTILINE)]
    independent = {}
    for accept in (e for e in events if e['event'] == 'tcp_accept'):
        matches = [o for o in wire if o.get('upstream_local_port') == accept['peer_port']]
        if len(matches) == 1 and matches[0].get('group') and matches[0].get('serverhello_seen'):
            independent[str(accept['connection_id'])] = matches[0]['group'].casefold()
    accepts = [e for e in events if e['event'] == 'tcp_accept']
    capture_complete = (bool(accepts) and len(accepts) == len(wire)
        and all(sum(o.get('upstream_local_port') == a['peer_port'] for o in wire) == 1 for a in accepts)
        and all(o.get('relay_closed') is True and not o.get('errors') for o in wire))
    client = {'exit_code': result.returncode if result else None,
              'groups': groups,
              'attempts': [{'connection_id': e['connection_id'], 'group': g}
                           for e, g in zip(completed, groups)],
              'statuses': [int(s) for s in re.findall(r'^< HTTP/1\.1 (\d{3})', trace, re.MULTILINE)],
              'ack_tokens': re.findall(r'^PQC_ACK:([^\r\n]+)$', body, re.MULTILINE),
              'cert_verified_count': trace.count('SSL certificate verified via OpenSSL.'),
              'certificate_error': bool(result and result.returncode == 60 and
                                        ('certificate' in trace.casefold() or 'subject name' in trace.casefold()))}
    record = {'case': spec['case'], 'policy': spec['policy'], 'operation_id': operation,
              'policy_scope': 'application_requests_require_approved_group',
              'expected': {'statuses': spec['statuses'], 'groups': spec['groups'],
                           'transition': spec.get('transition', False),
                           'failure_kind': spec.get('failure_kind')},
              'events': events, 'client': client, 'independent_groups': independent,
              'wire': wire, 'command': command, 'client_elapsed_seconds': elapsed,
              'cleanup_seconds': cleanup_elapsed, 'cleanup_ok': cleanup_ok,
              'transport_complete': capture_complete,
              'capture_complete': capture_complete,
              'fixture_ok': error is None and not any(e['event'] == 'fixture_error' for e in events),
              'harness_error': error}
    try:
        record['assessment'] = validate_record(record)
    except Exception as exc:
        record['assessment'] = {'verdict': 'inconclusive', 'fixture_matches': False,
                                'reasons': ['validator raised ' + repr(exc)]}
    (out / f"{spec['case']}.stderr.log").write_text(trace, encoding='utf-8')
    (out / f"{spec['case']}.stdout.log").write_text(body, encoding='utf-8')
    write_json(out / f"{spec['case']}.json", record)
    print(spec['case'], json.dumps(record['assessment']), flush=True)
    return record


def main():
    runid = uuid.uuid4().hex
    out = pathlib.Path(sys.argv[2]).resolve() if len(sys.argv) == 3 and sys.argv[1] == '--output' else ROOT / 'pqc-hardened-runs' / runid
    out.mkdir(parents=True, exist_ok=True)
    manifest = out / 'manifest.json'
    write_json(manifest, {'run_id': runid, 'status': 'running'})
    print('Run directory:', out, flush=True)
    records = []
    try:
        source_hashes = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                         for name in ('pqc_hardened_pilot.py', 'pqc_evidence.py', 'pqc_wire.py')}
        write_json(out / 'source-before.json', source_hashes)
        for prefix in ('trusted', 'untrusted'):
            result = subprocess.run([str(OPENSSL), 'req', '-x509', '-newkey', 'rsa:2048', '-noenc',
                '-keyout', str(out / f'{prefix}-key.pem'), '-out', str(out / f'{prefix}-cert.pem'),
                '-days', '1', '-subj', '/CN=localhost', '-addext', 'subjectAltName=DNS:localhost'],
                capture_output=True, text=True, timeout=10)
            (out / f'{prefix}-generation.log').write_text(result.stderr, encoding='utf-8')
            result.check_returncode()
        for spec in SPECS:
            records.append(run_case(spec, out / 'trusted-cert.pem', out / 'trusted-key.pem',
                                    out / 'untrusted-cert.pem', out))
        source_after = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                         for name in ('pqc_hardened_pilot.py', 'pqc_evidence.py', 'pqc_wire.py')}
        if source_hashes != source_after:
            raise RuntimeError('Source changed during execution; results inconclusive')
        summary = {'run_id': runid, 'status': 'completed', 'scope': 'Seven serial local scenarios, once each',
                   'source_sha256': source_hashes,
                   'curl_sha256': hashlib.sha256(CURL.read_bytes()).hexdigest(),
                   'curl_version': subprocess.run([str(CURL), '--version'], capture_output=True,
                                                  text=True, timeout=5).stdout,
                   'server_ssl': ssl.OPENSSL_VERSION,
                   'assessments': {r['case']: r['assessment'] for r in records},
                   'limitations': ['one client/backend', 'endpoint actions, no transport fault injection',
                       'wire evidence validates selected group, not authentication by itself',
                       'local RSA authentication', 'not paper replication or measured improvement']}
        write_json(out / 'summary.json', summary)
        all_ok = all(r['assessment']['verdict'] == 'compliant' and
                     r['assessment']['fixture_matches'] for r in records)
        write_json(manifest, {'run_id': runid, 'status': 'completed', 'all_checks_passed': all_ok})
        return 0 if all_ok else 1
    except BaseException as exc:
        write_json(manifest, {'run_id': runid, 'status': 'inconclusive', 'error': repr(exc),
                              'completed_cases': [r['case'] for r in records]})
        raise


if __name__ == '__main__':
    sys.exit(main())
