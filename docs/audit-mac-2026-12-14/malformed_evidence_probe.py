import copy,sys
sys.path.insert(0,sys.argv[1])
from pqc_model.compare_v4 import classify
from pqc_model.test_evidence_v3 import envelope
p=[dict(connection_id=1,status='observed',selected_group=29,errors=[])]
e=envelope((29,))
print('normal',classify(e,p,linkage=True))
e['server_capture']['events'][1],e['server_capture']['events'][2]=e['server_capture']['events'][2],e['server_capture']['events'][1]
print('receipt actually before handshake; original seq retained',classify(e,p,linkage=True))
e=envelope((29,)); e['server_capture']['events']=[x for x in e['server_capture']['events'] if x['kind'] not in ('plaintext_read','body_received','request_accepted','response_written')]
for i,x in enumerate(e['server_capture']['events']): x['seq']=i
e['server_capture']['events'][-1]['details'].update(capture_started=False,plaintext_total=0)
print('capture never installed',classify(e,p,linkage=True))
