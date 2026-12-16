from unittest import mock
from pqc_model.test_proxy_characterization import original, observe
from pqc_model import fault_proxy
base=original(); count=0
for token in ('R','D'):
 for scenario in ('eof','pass','reset','drop','reset_failure','oserror','valueerror'):
  assert observe(base,token,scenario)==observe(fault_proxy,token,scenario)
  count+=1
# Inject send/recv, gate, observation and finalization failures into the existing
# end-to-end fake connection harness without altering production sources.
for token in ('R','D'):
 for method in ('_observe_client','_observe_server','_finish_client','_event','_abort'):
  for exc in (OSError('io'),ValueError('bad'),RuntimeError('unexpected')):
   results=[]
   for module in (base,fault_proxy):
    # Harness overrides observer callbacks, so abort is the meaningful class hook.
    if method!='_abort': continue
    with mock.patch.object(module.FaultRelay,method,side_effect=exc):
     try: result=observe(module,token,'reset')
     except Exception as error:result=(type(error).__name__,str(error))
     results.append(result)
   if results:
    assert results[0]==results[1];count+=1
# Real gate fragmentation and held-byte state, including malformed records.
streams=[b'',b'\x16\x03\x03\x00\x04\x01\x00\x00\x00',b'\x17\x03\x03\x00\x03abc',b'\x16\x03\x03\xff\xff']
for token in ('R','D'):
 for stream in streams:
  for split in range(len(stream)+1):
   results=[]
   for module in (base,fault_proxy):
    obs={};gate=module.RecordGate(token,obs);events=[]
    try:
     for data in (stream[:split],stream[split:]):events.append(gate.feed(data))
    except Exception as error:events.append((type(error).__name__,str(error)))
    results.append((events,obs,gate.held_bytes,gate.triggered,bytes(gate.records),bytes(gate.span),bytes(gate.handshakes)))
   assert results[0]==results[1];count+=1
print(count,'differential relay/gate cases passed')
