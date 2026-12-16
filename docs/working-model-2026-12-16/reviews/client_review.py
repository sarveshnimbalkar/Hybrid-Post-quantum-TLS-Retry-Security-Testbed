import pathlib, tempfile, types, subprocess
from unittest.mock import patch
from pqc_model.test_client_characterization import baseline
from pqc_model import client

def observe(module, payload, hostname, stdout, failure):
    with tempfile.TemporaryDirectory() as d:
        output=pathlib.Path(d); events=[]
        wt=pathlib.Path.write_text; wb=pathlib.Path.write_bytes
        def write_text(path, content, **kw):
            events.append(('text',path.name,content,kw))
            if path.name==failure: raise OSError('write failed')
            return wt(path,content,**kw)
        def write_bytes(path, content):
            events.append(('bytes',path.name,content));return wb(path,content)
        def clock(): events.append(('clock',)); return 42
        def callback():
            events.append(('callback',))
            if failure=='callback': raise OSError('callback failed')
        def spawn(*args,**kw):
            events.append(('spawn',args,kw))
            if failure=='timeout':raise subprocess.TimeoutExpired(args[0],8,output=b'part\xff',stderr=b'err\r\n')
            return types.SimpleNamespace(returncode=0,stdout=stdout,stderr=b'')
        with patch.object(pathlib.Path,'write_text',write_text),patch.object(pathlib.Path,'write_bytes',write_bytes),patch.object(module.time,'monotonic_ns',clock),patch.object(module.subprocess,'run',spawn):
            try: result=module._transfer('curl',443,'a"\\é.pem',types.SimpleNamespace(payload=payload,operation_id='i"\\é'),output,hostname,'X25519MLKEM768',pre_spawn=callback)
            except Exception as e:result=(type(e).__name__,str(e))
        # Normalize temp root only; compare every byte otherwise.
        return repr((result,events,{p.name:p.read_bytes() for p in output.iterdir()})).replace(d,'<temp>')
count=0
for payload in (b'@file', 'é"\\\r\n'.encode(),b'\0'):
 for hostname in ('localhost','é"\\','x\r','x\n','x\0'):
  for stdout in (b'[]',b'null',b'bad',b'{"ok":true}'):
   for failure in (None,'timeout','client.stderr.log','client.metadata.log','client.config','request.json','callback'):
    a=observe(baseline,payload,hostname,stdout,failure);b=observe(client,payload,hostname,stdout,failure)
    if a!=b:raise AssertionError((payload,hostname,stdout,failure,a,b))
    count+=1
print(f'{count} additional differential cases passed; full ordered writes/callback/clock/subprocess args and bytes, results/errors/files agree.')
