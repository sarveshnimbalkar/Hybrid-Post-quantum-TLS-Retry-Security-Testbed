"""Local documented-behaviour pilot. Not a paper replication or vulnerability claim."""
import hashlib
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
RUN_ID = uuid.uuid4().hex
OUT = ROOT / 'pqc-retry-pilot-runs' / RUN_ID
OUT.mkdir(parents=True, exist_ok=False)
MANIFEST = OUT / 'manifest.json'
MANIFEST.write_text(json.dumps({'run_id': RUN_ID, 'status': 'running',
    'script_sha256': hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()}, indent=2), encoding='utf-8')
print('Run directory:', OUT, flush=True)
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
CERT, KEY = OUT / 'cert.pem', OUT / 'key.pem'
subprocess.run([str(OPENSSL), 'req', '-x509', '-newkey', 'rsa:2048', '-noenc',
                '-keyout', str(KEY), '-out', str(CERT), '-days', '1', '-subj',
                '/CN=localhost', '-addext', 'subjectAltName=DNS:localhost'],
               check=True, capture_output=True)

class Server(http.server.HTTPServer):
    def __init__(self, classical, transition=False):
        self.events = []
        self.counter = 0
        self.transition = transition
        self.context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.context.minimum_version = ssl.TLSVersion.TLSv1_3
        self.context.maximum_version = ssl.TLSVersion.TLSv1_3
        self.context.options |= ssl.OP_NO_TICKET
        self.context.num_tickets = 0
        self.context.load_cert_chain(CERT, KEY)
        if classical:
            self.context.set_ecdh_curve('X25519')
        self.classical_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.classical_context.minimum_version = ssl.TLSVersion.TLSv1_3
        self.classical_context.maximum_version = ssl.TLSVersion.TLSv1_3
        self.classical_context.options |= ssl.OP_NO_TICKET
        self.classical_context.num_tickets = 0
        self.classical_context.load_cert_chain(CERT, KEY)
        self.classical_context.set_ecdh_curve('X25519')
        super().__init__(('127.0.0.1', 0), Handler)

    def get_request(self):
        raw, address = self.socket.accept()
        raw.settimeout(5)
        self.counter += 1
        connection_id = self.counter
        self.events.append({'event': 'tcp_accept', 'connection_id': connection_id})
        try:
            conn = self.context.wrap_socket(raw, server_side=True)
        except Exception as exc:
            self.events.append({'event': 'handshake_failed', 'connection_id': connection_id,
                                'reason': str(exc)})
            raw.close()
            raise
        conn.pilot_connection_id = connection_id
        self.events.append({'event': 'handshake_complete', 'connection_id': connection_id,
                            'version': conn.version(), 'session_reused': conn.session_reused,
                            'cipher': conn.cipher()})
        return conn, address

class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def do_GET(self):
        prior = sum(e['event'] == 'http_request' for e in self.server.events)
        status = 503 if prior == 0 else 200
        self.server.events.append({'event': 'http_request',
                                  'connection_id': self.connection.pilot_connection_id,
                                  'operation_path': self.path, 'response': status})
        body = b'retry requested\n' if status == 503 else b'operation acknowledged\n'
        self.send_response(status)
        self.send_header('Connection', 'close')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        self.wfile.flush()
        if status == 503 and self.server.transition:
            self.server.context = self.server.classical_context
            self.server.events.append({'event': 'endpoint_capability_changed',
                                       'new_group_allowlist': ['X25519']})
        self.close_connection = True

    def log_message(self, *_):
        pass

def run_case(name, classical, groups, transition=False):
    server = Server(classical, transition)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    command = [str(CURL), '-q', '--verbose', '--show-error', '--http1.1', '--tlsv1.3',
               '--tls-max', '1.3', '--no-sessionid', '--noproxy', 'localhost,127.0.0.1',
               '--ipv4', '--resolve', f'localhost:{server.server_port}:127.0.0.1',
               '--cacert', CERT.as_posix(), '--curves', groups, '--retry', '1',
               '--retry-all-errors', '--retry-delay', '1', '--retry-max-time', '10',
               '--connect-timeout', '3', '--max-time', '4',
               f'https://localhost:{server.server_port}/{name}']
    started = time.monotonic()
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=20)
    except Exception as exc:
        MANIFEST.write_text(json.dumps({'run_id': RUN_ID, 'status': 'inconclusive',
            'failed_case': name, 'error': repr(exc)}, indent=2), encoding='utf-8')
        (OUT / f'{name}.harness-error.json').write_text(json.dumps({
            'verdict': 'inconclusive', 'error': repr(exc), 'events': server.events,
            'command': command}, indent=2), encoding='utf-8')
        raise
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=2)
    record = {'case': name, 'command': command, 'exit_code': result.returncode,
              'duration_seconds': time.monotonic() - started,
              'events': server.events}
    (OUT / f'{name}.stderr.log').write_text(result.stderr, encoding='utf-8')
    (OUT / f'{name}.stdout.log').write_text(result.stdout, encoding='utf-8')
    (OUT / f'{name}.json').write_text(json.dumps(record, indent=2), encoding='utf-8')
    return record, result.stderr

records = []
for name, classical, groups, transition in [
    ('strict_hybrid_503_retry', False, 'X25519MLKEM768', False),
    ('strict_to_classical_refusal', True, 'X25519MLKEM768', False),
    ('permitted_classical_503_retry', True, 'X25519MLKEM768:X25519', False),
    ('strict_capability_transition', False, 'X25519MLKEM768', True),
    ('permitted_capability_transition', False, 'X25519MLKEM768:X25519', True),
]:
    record, trace = run_case(name, classical, groups, transition)
    records.append(record)
    print(name, 'exit=', record['exit_code'], 'events=', record['events'])
    print('\n'.join(line for line in trace.splitlines()
                    if any(word in line for word in ('SSL connection', 'verify ok', 'Retrying', 'retry in', 'HTTP/1.1', 'error:', 'SSL certificate'))))

checks = {}
for record in records:
    events = record['events']
    requests = [e for e in events if e['event'] == 'http_request']
    completes = [e for e in events if e['event'] == 'handshake_complete']
    failures = [e for e in events if e['event'] == 'handshake_failed']
    trace = (OUT / f"{record['case']}.stderr.log").read_text(encoding='utf-8')
    response_body = (OUT / f"{record['case']}.stdout.log").read_text(encoding='utf-8')
    observed_groups = [group.casefold() for group in re.findall(
        r'^\* SSL connection using TLSv1\.3 / [^/]+ / ([^/\s]+)', trace, re.MULTILINE)]
    shared_checks = (all(e['operation_path'] == '/' + record['case'] for e in requests)
                     and all(e['version'] == 'TLSv1.3' and not e['session_reused'] for e in completes)
                     and trace.count('SSL certificate verified via OpenSSL.') == len(completes)
                     and all('NO_SUITABLE_KEY_SHARE' in e['reason'] for e in failures))
    if record['case'] == 'strict_to_classical_refusal':
        passed = (record['exit_code'] == 35 and not requests and not completes
                  and len(failures) == 2 and not observed_groups and 'operation acknowledged' not in response_body)
    elif record['case'] == 'strict_capability_transition':
        passed = (record['exit_code'] == 35 and [e['response'] for e in requests] == [503]
                  and len(completes) == 1 and len(failures) == 1
                  and observed_groups == ['x25519mlkem768']
                  and 'operation acknowledged' not in response_body)
    else:
        expected_groups = (['x25519mlkem768', 'x25519'] if record['case'] == 'permitted_capability_transition'
                           else ['x25519mlkem768'] * 2 if record['case'].startswith('strict')
                           else ['x25519'] * 2)
        passed = (record['exit_code'] == 0 and [e['response'] for e in requests] == [503, 200]
                  and len({e['connection_id'] for e in requests}) == 2
                  and len(completes) == 2 and not failures
                  and observed_groups == expected_groups
                  and 'operation acknowledged' in response_body)
    checks[record['case']] = passed and shared_checks
summary = {'scope': 'One curl process per case; native retry; fresh TLS1.3; five local cases once each; endpoint actions',
           'run_id': RUN_ID,
           'script_sha256': hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),
           'curl_version': subprocess.run([str(CURL), '--version'], capture_output=True, text=True).stdout,
           'curl_sha256': hashlib.sha256(CURL.read_bytes()).hexdigest(),
           'python_ssl': ssl.OPENSSL_VERSION,
           'checks': checks,
           'limitations': ['single execution per case', 'HTTP503 is endpoint action, not network fault',
                           'negotiated group relies on client trace; independent wire validation not yet done',
                           'no defect found or repair improvement measured', 'not replication of a paper result',
                           'local RSA certificate authentication; not post-quantum authentication']}
(OUT / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
MANIFEST.write_text(json.dumps({'run_id': RUN_ID, 'status': 'completed',
    'all_checks_passed': all(checks.values())}, indent=2), encoding='utf-8')
print(json.dumps(summary, indent=2))
raise SystemExit(0 if all(checks.values()) else 1)
