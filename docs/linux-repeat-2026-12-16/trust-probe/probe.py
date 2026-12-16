import json, os, shutil, ssl, subprocess, tempfile, threading
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
O, C = shutil.which('openssl'), shutil.which('curl')
def run(args):
    return subprocess.run(args, capture_output=True, text=True, timeout=15)
def checked(args):
    p = run([O] + list(map(str, args)))
    if p.returncode:
        raise RuntimeError(p.stderr)
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.send_header('Content-Length','2'); self.end_headers(); self.wfile.write(b'ok')
    def log_message(self, *args): pass
with tempfile.TemporaryDirectory() as tmp:
    r = Path(tmp)
    for name, serial in [('A', '101'), ('B', '202')]:
        checked(['req','-x509','-newkey','rsa:2048','-noenc','-sha256',
                 '-keyout',r/f'{name}.key','-out',r/f'{name}.pem','-days','1',
                 '-set_serial',serial,'-subj',f'/CN=Disposable Probe CA {name}',
                 '-addext','basicConstraints=critical,CA:TRUE',
                 '-addext','keyUsage=critical,keyCertSign,cRLSign'])
    checked(['req','-new','-newkey','rsa:2048','-noenc','-keyout',r/'leaf.key',
             '-out',r/'leaf.csr','-subj','/CN=localhost'])
    (r/'leaf.ext').write_text('subjectAltName=DNS:localhost\nbasicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\n')
    checked(['x509','-req','-in',r/'leaf.csr','-CA',r/'B.pem','-CAkey',r/'B.key',
             '-set_serial','303','-out',r/'leaf.pem','-days','1','-sha256','-extfile',r/'leaf.ext'])
    trust=r/'trust'; trust.mkdir(); shutil.copyfile(r/'B.pem',trust/'B.pem')
    empty=r/'empty'; empty.mkdir(); checked(['rehash',trust])
    server=HTTPServer(('127.0.0.1',0),Handler)
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.minimum_version=ssl.TLSVersion.TLSv1_3
    ctx.load_cert_chain(r/'leaf.pem',r/'leaf.key')
    server.socket=ctx.wrap_socket(server.socket,server_side=True)
    thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
    env=dict(os.environ)
    for k in ('SSL_CERT_FILE','SSL_CERT_DIR','CURL_CA_BUNDLE'): env.pop(k,None)
    port=server.server_address[1]
    base=[C,'-q','--silent','--show-error','--noproxy','*','--resolve',f'localhost:{port}:127.0.0.1','--max-time','5']
    results={}
    cases=[('good_ca_file','B',empty,{}),('wrong_ca_file','A',empty,{}),
           ('ssl_cert_dir','A',None,{'SSL_CERT_DIR':str(trust)}),
           ('explicit_capath','A',trust,{}),
           ('combined_dir_capath','A',trust,{'SSL_CERT_DIR':str(trust)})]
    try:
        for label,ca,capath,extra in cases:
            args=base+['--cacert',str(r/f'{ca}.pem')]
            if capath is not None: args+=['--capath',str(capath)]
            p= subprocess.run(args+[f'https://localhost:{port}/'],env=dict(env,**extra),capture_output=True,text=True,timeout=10)
            results[label]={'exit':p.returncode,'stdout':p.stdout,'stderr':p.stderr}
    finally:
        server.shutdown(); server.server_close(); thread.join(2)
    controls=results['good_ca_file']['exit']==0 and results['good_ca_file']['stdout']=='ok' and results['wrong_ca_file']['exit']==60
    print(json.dumps({'openssl':run([O,'version']).stdout.strip(),'curl':run([C,'--version']).stdout,'controls_valid':controls,'results':results},indent=2))
