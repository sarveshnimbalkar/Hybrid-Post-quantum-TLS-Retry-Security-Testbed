# Optional Linux ARM64 client toolchains

This lane builds the existing curl/Go/Java client matrix on an Apple Silicon
Docker host. Existing Windows bootstrap, profiles, predictions and evidence
schemas are preserved. Capability probes are controls, not a repeat study.

| Tool | Pin |
| --- | --- |
| TLS Python, OpenSSL, curl | Existing repository Dockerfile |
| Go | Official 1.27.4 Linux ARM64 |
| Java | Oracle JDK 25.0.5.0.3 Linux aarch64 |
| Git | Debian 1:2.39.5-0+deb12u3, for local manifest-history checks |

Prepare the official archives; the build script downloads nothing:

```sh
mkdir -p ../phase3-toolchains
curl -fL https://go.dev/dl/go1.27.4.linux-arm64.tar.gz \
  -o ../phase3-toolchains/go1.27.4.linux-arm64.tar.gz
curl -fL https://download.oracle.com/java/25/archive/jdk-25.0.5.0.3_linux-aarch64_bin.tar.gz \
  -o ../phase3-toolchains/jdk-25.0.5.0.3_linux-aarch64_bin.tar.gz
export PQC_LINUX_TOOLCHAINS="$(cd ../phase3-toolchains && pwd)"
make phase3-linux-build
```

Hashes are verified before extraction:

| Archive | SHA-256 |
| --- | --- |
| Go | `3392582988a273a87ab5043ee1b2c9c17a2c3c00580bf9326c47a2e0aaaeac92` |
| JDK | `fcf80d778fde63110d4856d2518f29da72944f4772a6041270887955e4196d92` |

The command prints a fresh `/workspace/artifacts/phase3-linux/<id>` directory.
It runs Go tests and vet, compiles both clients, runs Java's 29 contract
assertions and four CLI tests, and writes the eleven-profile registry.
Existing output directories are rejected. Build caches are removed on success
or failure; logs and failed output directories are retained.

`build-manifest.json` checks source/tool inputs before and after compilation and
hashes the generated executable, classes and registry. Drift fails the build.
The toolchains stay inside Docker; host Go/Java installation is unnecessary.

Replace `<id>` with the printed build identifier for capability checks:

```sh
export PQC_RUN_UID="$(id -u)" PQC_RUN_GID="$(id -g)"
docker compose -f compose.phase3-linux.yaml run --rm phase3 \
  python3 -B -m pqc_model.evaluate_v3 --capabilities \
  --registry /workspace/artifacts/phase3-linux/<id>/phase3-registry.json \
  --output /workspace/artifacts/phase3-linux/<id>/capabilities
```

All three admissions in `capabilities.json` must be true; CLI exit zero alone
does not establish admission. The maintained `_checked_capabilities` verifier
additionally checks probe bindings and executable hashes before freezing a
campaign. Capabilities cannot be reused for a changed command or registry path.

Runtime containers use no external network, dropped capabilities, read-only
root/source mounts, and writable `/tmp` plus `artifacts/`. TLS test traffic uses
container loopback. Git history is available through the read-only workspace
mount. No host trust store is modified. Artifact directories are operator-owned
working storage; the mount does not isolate sibling runs from the same operator.

The 16 December verification passed all three H/C admissions, Go tests/vet and
race detection, Java contract/CLI checks, and saved-result invariants. See
[the working-model record](working-model-2026-12-16/README.md).
This does not close the Linux N=30-per-cell repeat study or establish the cause
of historical Windows Java timeouts. Debian dependencies are not locked to an
immutable repository snapshot; byte-identical image rebuilds are not claimed.
