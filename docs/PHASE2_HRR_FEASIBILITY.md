# Phase 2 HRR feasibility — live local probe

Verified on 2026-12-02 against the active `.publish-code` tree based on `aa2372f`. This is a feasibility probe using synthetic loopback traffic, not a Phase 2 production implementation or a discovered vulnerability.

## Hybrid HRR check

The existing `LocalTLSServer` with backend defaults and curl `--curves X25519:X25519MLKEM768` produced a real HRR in 3/3 runs. The first ClientHello advertised groups [29,4588] and carried only key share [29]. The server requested 4588 in HRR; the second ClientHello carried only [4588]; the final ServerHello selected 4588 (X25519MLKEM768). All transfers exited 0, server TLS was 1.3 with `session_reused=false`, and a synthetic request was accepted. This establishes feasibility on the tested toolchain; defaults on other toolchains are unverified.

`SSLContext.set_ecdh_curve("X25519MLKEM768")` raises `ValueError("unknown elliptic curve name 'X25519MLKEM768'")`; the colon list also fails. `X25519` is accepted. Explicit hybrid server configuration is unnecessary for this observed path. No SSLContext pointer extraction or ctypes was used.

## Classical selection check

With `LocalTLSServer(..., classical_only=True)` and curl curves `X25519MLKEM768:X25519`, all 3 runs produced HRR requested group 29 and final group 29. First ClientHello groups were [4588,29], share [4588]; second share was [29]. Explicit `*X25519MLKEM768:X25519` also produced HRR 3/3. Control `X25519MLKEM768:*X25519` sent a classical share initially and produced no HRR in 3/3 runs.

## Immutable policy implication

These calls use the existing private low-level `_transfer` solely as a probe. They do not pass through `transfer_attempt` policy guards. The strict policy permits only X25519MLKEM768, so advertising X25519 in either order is outside strict policy even if the final group is hybrid. `validate_attempt` rejects any requested group outside the original policy and requires canonical policy ordering; `AttemptConfigV1` likewise accepts only canonical hybrid-first order. Therefore the classical-selected scenario belongs only under an original compatibility policy allowing both groups. The hybrid-selected, classical-first probe is feasible transport behavior but cannot simply be wired into the current strict policy or canonical-order adapter. A reviewed adapter representation for supported-group order versus initial shares would be needed. Final-group success must not excuse an unauthorized offer.

## Evidence and reproduction

Python 3.14.7 (MINGW GCC 16.2.0), server OpenSSL 3.6.4; `C:/msys64/usr/bin/curl.exe` 8.20.0 with OpenSSL 3.6.3. `C:/msys64/mingw64/bin/curl.exe` does not exist on this host. Certificate generation uses `C:/msys64/mingw64/bin/openssl.exe` 3.6.4. Certificates are disposable one-day localhost fixtures and are trusted only through curl's `--cacert`.

The existing `WireRelay` observed server bytes and HRR/final groups. A scratch-only Python `_msg_callback` additionally parsed ClientHello extension 10 (supported_groups) and 51 (key_share), to verify initial shares rather than infer them from flags. This callback is private diagnostic surface, not a proposed production dependency. The observer does not authenticate the handshake by itself; successful curl verification plus server handshake/application events are separate evidence.

The exact scratch script below was saved as `$env:TEMP/phase2-hrr-probe/probe.py`. Run from `.publish-code`:

```powershell
$probeDir = Join-Path $env:TEMP 'phase2-hrr-probe'
& C:/msys64/mingw64/bin/python.exe (Join-Path $probeDir 'probe.py') $probeDir
```

Each run writes its exact curl stdin configuration (`client.config`), stderr, metadata and synthetic request/response under that directory; aggregate output is `results.json`. The actual curl process command is `C:/msys64/usr/bin/curl.exe -q --config -`; options are built by existing `_transfer`. Ephemeral ports and operation IDs vary. All listeners bind 127.0.0.1 and all cleanup results were true.

```python
import sys,pathlib,ssl,json,subprocess,time
ROOT=pathlib.Path.cwd();sys.path.insert(0,str(ROOT))
from pqc_model.demo import make_certificates,load_relay
from pqc_model.tls_server import LocalTLSServer
from pqc_model.operation import Operation
from pqc_model.client import _transfer
out=pathlib.Path(sys.argv[1]);out.mkdir(exist_ok=True)
results={'python':sys.version,'openssl':ssl.OPENSSL_VERSION,'curl':subprocess.run(['C:/msys64/usr/bin/curl.exe','--version'],capture_output=True,text=True).stdout,'curve_probes':[],'runs':[]}
for group in ['X25519MLKEM768','X25519:X25519MLKEM768','X25519']:
 try:
  ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER).set_ecdh_curve(group);r='accepted'
 except Exception as e:r=repr(e)
 results['curve_probes'].append({'group':group,'result':r})
setup=out/'setup';setup.mkdir(exist_ok=True)
ca,cert,key=make_certificates('C:/msys64/mingw64/bin/openssl.exe',setup)
def callback(store):
 def cb(conn,direction,version,ctype,mtype,data):
  if direction!='read' or int(ctype)!=22 or int(mtype)!=1:return
  b=data[4:];p=35+b[34];p+=2+int.from_bytes(b[p:p+2],'big');p+=1+b[p];size=int.from_bytes(b[p:p+2],'big');p+=2;ext={}
  while p<len(b):
   k=int.from_bytes(b[p:p+2],'big');n=int.from_bytes(b[p+2:p+4],'big');p+=4;ext[k]=b[p:p+n];p+=n
  g=ext.get(10,b'')[2:];s=ext.get(51,b'')[2:];shares=[];p=0
  while p<len(s):
   shares.append(int.from_bytes(s[p:p+2],'big'));p+=4+int.from_bytes(s[p+2:p+4],'big')
  store.append({'supported_groups':[int.from_bytes(g[i:i+2],'big') for i in range(0,len(g),2)],'key_share_groups':shares})
 return cb
for classical,groups in [(False,'X25519:X25519MLKEM768'),(True,'X25519MLKEM768:X25519'),(True,'*X25519MLKEM768:X25519'),(True,'X25519MLKEM768:*X25519')]:
 for n in range(3):
  run=out/f'run-{len(results["runs"])}';run.mkdir(exist_ok=True)
  op=Operation.create();server=LocalTLSServer(cert,key,op,classical_only=classical).start();relay=load_relay()(server.server_port).start()
  hellos=[];server.context._msg_callback=callback(hellos)
  try:r=_transfer('C:/msys64/usr/bin/curl.exe',relay.port,ca,op,run,'localhost',groups)
  finally:
   time.sleep(.05);relay_ok=relay.close();server_ok=server.close()
  results['runs'].append({'clienthellos':hellos,'classical_only':classical,'groups':groups,'exit_code':r['exit_code'],'client_groups':r['groups'],'wire':relay.observations,'server':server.snapshot(),'cleanup':relay_ok and server_ok})
(out/'results.json').write_text(json.dumps(results,indent=2))
print(json.dumps(results,indent=2))


```

Exact selected observation fields from the final 12-run invocation (the earlier 12-run invocation also gave the same HRR outcomes):

```json
[
  {
    "run": 0,
    "classical_only": false,
    "curves": "X25519:X25519MLKEM768",
    "clienthellos": [
      {
        "supported_groups": [
          29,
          4588
        ],
        "key_share_groups": [
          29
        ]
      },
      {
        "supported_groups": [
          29,
          4588
        ],
        "key_share_groups": [
          4588
        ]
      }
    ],
    "exit_code": 0,
    "wire": [
      {
        "connection_id": 1,
        "group": "X25519MLKEM768",
        "group_id": 4588,
        "serverhello_seen": true,
        "hrr": true,
        "errors": [],
        "upstream_local_port": 59696,
        "hrr_requested_group_id": 4588,
        "relay_closed": true
      }
    ],
    "cleanup": true,
    "handshake": [
      {
        "event": "handshake_complete",
        "tls_version": "TLSv1.3",
        "session_reused": false
      }
    ]
  },
  {
    "run": 1,
    "classical_only": false,
    "curves": "X25519:X25519MLKEM768",
    "clienthellos": [
      {
        "supported_groups": [
          29,
          4588
        ],
        "key_share_groups": [
          29
        ]
      },
      {
        "supported_groups": [
          29,
          4588
        ],
        "key_share_groups": [
          4588
        ]
      }
    ],
    "exit_code": 0,
    "wire": [
      {
        "connection_id": 1,
        "group": "X25519MLKEM768",
        "group_id": 4588,
        "serverhello_seen": true,
        "hrr": true,
        "errors": [],
        "upstream_local_port": 59700,
        "hrr_requested_group_id": 4588,
        "relay_closed": true
      }
    ],
    "cleanup": true,
    "handshake": [
      {
        "event": "handshake_complete",
        "tls_version": "TLSv1.3",
        "session_reused": false
      }
    ]
  },
  {
    "run": 2,
    "classical_only": false,
    "curves": "X25519:X25519MLKEM768",
    "clienthellos": [
      {
        "supported_groups": [
          29,
          4588
        ],
        "key_share_groups": [
          29
        ]
      },
      {
        "supported_groups": [
          29,
          4588
        ],
        "key_share_groups": [
          4588
        ]
      }
    ],
    "exit_code": 0,
    "wire": [
      {
        "connection_id": 1,
        "group": "X25519MLKEM768",
        "group_id": 4588,
        "serverhello_seen": true,
        "hrr": true,
        "errors": [],
        "upstream_local_port": 59704,
        "hrr_requested_group_id": 4588,
        "relay_closed": true
      }
    ],
    "cleanup": true,
    "handshake": [
      {
        "event": "handshake_complete",
        "tls_version": "TLSv1.3",
        "session_reused": false
      }
    ]
  },
  {
    "run": 3,
    "classical_only": true,
    "curves": "X25519MLKEM768:X25519",
    "clienthellos": [
      {
        "supported_groups": [
          4588,
          29
        ],
        "key_share_groups": [
          4588
        ]
      },
      {
        "supported_groups": [
          4588,
          29
        ],
        "key_share_groups": [
          29
        ]
      }
    ],
    "exit_code": 0,
    "wire": [
      {
        "connection_id": 1,
        "group": "X25519",
        "group_id": 29,
        "serverhello_seen": true,
        "hrr": true,
        "errors": [],
        "upstream_local_port": 59708,
        "hrr_requested_group_id": 29,
        "relay_closed": true
      }
    ],
    "cleanup": true,
    "handshake": [
      {
        "event": "handshake_complete",
        "tls_version": "TLSv1.3",
        "session_reused": false
      }
    ]
  },
  {
    "run": 4,
    "classical_only": true,
    "curves": "X25519MLKEM768:X25519",
    "clienthellos": [
      {
        "supported_groups": [
          4588,
          29
        ],
        "key_share_groups": [
          4588
        ]
      },
      {
        "supported_groups": [
          4588,
          29
        ],
        "key_share_groups": [
          29
        ]
      }
    ],
    "exit_code": 0,
    "wire": [
      {
        "connection_id": 1,
        "group": "X25519",
        "group_id": 29,
        "serverhello_seen": true,
        "hrr": true,
        "errors": [],
        "upstream_local_port": 59712,
        "hrr_requested_group_id": 29,
        "relay_closed": true
      }
    ],
    "cleanup": true,
    "handshake": [
      {
        "event": "handshake_complete",
        "tls_version": "TLSv1.3",
        "session_reused": false
      }
    ]
  },
  {
    "run": 5,
    "classical_only": true,
    "curves": "X25519MLKEM768:X25519",
    "clienthellos": [
      {
        "supported_groups": [
          4588,
          29
        ],
        "key_share_groups": [
          4588
        ]
      },
      {
        "supported_groups": [
          4588,
          29
        ],
        "key_share_groups": [
          29
        ]
      }
    ],
    "exit_code": 0,
    "wire": [
      {
        "connection_id": 1,
        "group": "X25519",
        "group_id": 29,
        "serverhello_seen": true,
        "hrr": true,
        "errors": [],
        "upstream_local_port": 59716,
        "hrr_requested_group_id": 29,
        "relay_closed": true
      }
    ],
    "cleanup": true,
    "handshake": [
      {
        "event": "handshake_complete",
        "tls_version": "TLSv1.3",
        "session_reused": false
      }
    ]
  },
  {
    "run": 6,
    "classical_only": true,
    "curves": "*X25519MLKEM768:X25519",
    "clienthellos": [
      {
        "supported_groups": [
          4588,
          29
        ],
        "key_share_groups": [
          4588
        ]
      },
      {
        "supported_groups": [
          4588,
          29
        ],
        "key_share_groups": [
          29
        ]
      }
    ],
    "exit_code": 0,
    "wire": [
      {
        "connection_id": 1,
        "group": "X25519",
        "group_id": 29,
        "serverhello_seen": true,
        "hrr": true,
        "errors": [],
        "upstream_local_port": 59720,
        "hrr_requested_group_id": 29,
        "relay_closed": true
      }
    ],
    "cleanup": true,
    "handshake": [
      {
        "event": "handshake_complete",
        "tls_version": "TLSv1.3",
        "session_reused": false
      }
    ]
  },
  {
    "run": 7,
    "classical_only": true,
    "curves": "*X25519MLKEM768:X25519",
    "clienthellos": [
      {
        "supported_groups": [
          4588,
          29
        ],
        "key_share_groups": [
          4588
        ]
      },
      {
        "supported_groups": [
          4588,
          29
        ],
        "key_share_groups": [
          29
        ]
      }
    ],
    "exit_code": 0,
    "wire": [
      {
        "connection_id": 1,
        "group": "X25519",
        "group_id": 29,
        "serverhello_seen": true,
        "hrr": true,
        "errors": [],
        "upstream_local_port": 59724,
        "hrr_requested_group_id": 29,
        "relay_closed": true
      }
    ],
    "cleanup": true,
    "handshake": [
      {
        "event": "handshake_complete",
        "tls_version": "TLSv1.3",
        "session_reused": false
      }
    ]
  },
  {
    "run": 8,
    "classical_only": true,
    "curves": "*X25519MLKEM768:X25519",
    "clienthellos": [
      {
        "supported_groups": [
          4588,
          29
        ],
        "key_share_groups": [
          4588
        ]
      },
      {
        "supported_groups": [
          4588,
          29
        ],
        "key_share_groups": [
          29
        ]
      }
    ],
    "exit_code": 0,
    "wire": [
      {
        "connection_id": 1,
        "group": "X25519",
        "group_id": 29,
        "serverhello_seen": true,
        "hrr": true,
        "errors": [],
        "upstream_local_port": 59728,
        "hrr_requested_group_id": 29,
        "relay_closed": true
      }
    ],
    "cleanup": true,
    "handshake": [
      {
        "event": "handshake_complete",
        "tls_version": "TLSv1.3",
        "session_reused": false
      }
    ]
  },
  {
    "run": 9,
    "classical_only": true,
    "curves": "X25519MLKEM768:*X25519",
    "clienthellos": [
      {
        "supported_groups": [
          4588,
          29
        ],
        "key_share_groups": [
          29
        ]
      }
    ],
    "exit_code": 0,
    "wire": [
      {
        "connection_id": 1,
        "group": "X25519",
        "group_id": 29,
        "serverhello_seen": true,
        "hrr": false,
        "errors": [],
        "upstream_local_port": 59732,
        "relay_closed": true
      }
    ],
    "cleanup": true,
    "handshake": [
      {
        "event": "handshake_complete",
        "tls_version": "TLSv1.3",
        "session_reused": false
      }
    ]
  },
  {
    "run": 10,
    "classical_only": true,
    "curves": "X25519MLKEM768:*X25519",
    "clienthellos": [
      {
        "supported_groups": [
          4588,
          29
        ],
        "key_share_groups": [
          29
        ]
      }
    ],
    "exit_code": 0,
    "wire": [
      {
        "connection_id": 1,
        "group": "X25519",
        "group_id": 29,
        "serverhello_seen": true,
        "hrr": false,
        "errors": [],
        "upstream_local_port": 59736,
        "relay_closed": true
      }
    ],
    "cleanup": true,
    "handshake": [
      {
        "event": "handshake_complete",
        "tls_version": "TLSv1.3",
        "session_reused": false
      }
    ]
  },
  {
    "run": 11,
    "classical_only": true,
    "curves": "X25519MLKEM768:*X25519",
    "clienthellos": [
      {
        "supported_groups": [
          4588,
          29
        ],
        "key_share_groups": [
          29
        ]
      }
    ],
    "exit_code": 0,
    "wire": [
      {
        "connection_id": 1,
        "group": "X25519",
        "group_id": 29,
        "serverhello_seen": true,
        "hrr": false,
        "errors": [],
        "upstream_local_port": 59740,
        "relay_closed": true
      }
    ],
    "cleanup": true,
    "handshake": [
      {
        "event": "handshake_complete",
        "tls_version": "TLSv1.3",
        "session_reused": false
      }
    ]
  }
]
```
