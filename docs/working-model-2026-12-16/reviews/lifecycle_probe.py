"""Local mock-only counterexample: interruption during one resource close."""
from types import SimpleNamespace
from pqc_model.runtime_v3 import _close_resources
calls = []
def interrupt():
    calls.append('relay')
    raise KeyboardInterrupt('control')
def second():
    calls.append('server')
    return True
try:
    _close_resources(SimpleNamespace(close=interrupt), SimpleNamespace(close=second))
except KeyboardInterrupt:
    pass
assert calls == ['relay'], calls
print('Confirmed: BaseException interruption prevents subsequent server.close')
