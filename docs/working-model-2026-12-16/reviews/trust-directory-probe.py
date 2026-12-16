import json,os,ssl,subprocess,tempfile,threading
from pathlib import Path
from http.server import HTTPServer,BaseHTTPRequestHandler
from pqc_model.demo import make_certificates
from pqc_model.toolchain import OPENSSL,CURL
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  self.send_response(200); self.end_headers(); self.wfile.write(b'ok')
 def log_message(self,*args): pass
with tempfile.TemporaryDirectory() as directory:
 root=Path(directory); a=root/'a';b=root/'b';a.mkdir();b.mkdir()
 ca_a,_,_=make_certificates(OPENSSL,a);ca_b,cert,key=make_certificates(OPENSSL,b)
 trust=root/'trust';trust.mkdir();(trust/'ca.pem').write_bytes(ca_b.read_bytes())
 subprocess.run([str(OPENSSL),'rehash',str(trust)],check=True,capture_output=True)
 server=HTTPServer(('127.0.0.1',0),Handler);context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);context.minimum_version=ssl.TLSVersion.TLSv1_3;context.load_cert_chain(cert,key);server.socket=context.wrap_socket(server.socket,server_side=True)
 thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
 port=server.server_address[1];base=[str(CURL),'-q','--silent','--show-error','--noproxy','*','--resolve',f'localhost:{port}:127.0.0.1','--max-time','3','--cacert',str(ca_a),f'https://localhost:{port}/']
 result={}
 try:
  for label,extra,env in [('wrong_ca',[],os.environ.copy()),('environment_directory',[],dict(os.environ,SSL_CERT_DIR=str(trust))),('explicit_directory',['--capath',str(trust)],os.environ.copy())]:
   p=subprocess.run(base+extra,env=env,capture_output=True,timeout=5);result[label]={'exit':p.returncode,'response':p.stdout.decode('utf8','replace'),'error':p.stderr.decode('utf8','replace')[:180]}
 finally:
  server.shutdown();server.server_close();thread.join(2)
 print(json.dumps(result,indent=2))
