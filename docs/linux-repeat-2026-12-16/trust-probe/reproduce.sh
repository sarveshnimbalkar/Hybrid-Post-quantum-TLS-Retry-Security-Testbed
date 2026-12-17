#!/bin/sh
set -eu
cd "$(dirname "$0")"
docker run --rm --network none --read-only --tmpfs /tmp:rw,exec,nosuid,nodev --cap-drop ALL --security-opt no-new-privileges:true -v "$PWD/probe.py:/probe.py:ro" sha256:e4c59c9f9d0185687b57d6b98f819a62d94da6a427f73eaccc374a1594b5952b python3 /probe.py
