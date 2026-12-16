# Corrected standalone trust-directory diagnostic

Run `sh reproduce.sh` from this directory. The script pins the local phase3 image
by SHA-256, disables container networking, mounts only the diagnostic read-only,
and creates disposable certificates and keys in /tmp. No roots are installed.
The final captured stdout is stdout.json; container stderr is stderr.txt (empty).
No production client arguments or source were changed.

Both prerequisite controls passed: the correct CA file returned 0 and `ok`, while
the unrelated CA file plus empty explicit directory returned certificate error 60.
With the wrong CA file, SSL_CERT_DIR alone returned 60. Explicit --capath to the
hashed correct CA directory returned 0 and `ok`; combining SSL_CERT_DIR and that
explicit --capath also returned 0 and `ok`.

These observations apply to the recorded curl 8.20.0 / OpenSSL 3.5.5 image and
these exact diagnostic invocations. They demonstrate a working directory fixture
and acceptance via explicit CAPATH alongside a wrong CA file. They do not prove
adapter trust-store isolation or describe unconstrained stock defaults. The
SSL_CERT_DIR case retains the image's normal compiled directory behavior; the
negative file control uses an explicit empty directory. No historical key or raw
artifact was accessed. The earlier inconclusive probe remains inconclusive.

The old fixture helper uses the same CA subject for separate roots; that is a
fixture ambiguity, not an established cause of its failure. This fixture uses
separate CA subjects and serials 101/202, with leaf serial 303. An initial local
run exposed missing HTTP response framing (curl 56 despite body delivery); adding
Content-Length established the successful controls recorded here. No conclusion
was drawn from that failed-control run.
