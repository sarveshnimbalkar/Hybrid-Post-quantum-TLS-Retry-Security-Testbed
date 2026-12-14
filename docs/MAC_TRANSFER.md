# Mac transfer checkpoint — 2026-12-14

The transfer branch is `transfer/mac-2026-12-14`. It preserves the exact paused
audit work and local paper/reporting drafts. It is a work-in-progress snapshot,
not a complete audit release. `main` contains the seven previously committed audit
improvements through `18f5a58`.

The original transfer ZIP preserves the earlier paused checkpoint. The two
unfinished regressions in that snapshot are now fixed on this branch. After
verifying and extracting that ZIP, update from inside its `project/` directory:

```sh
git pull --ff-only origin transfer/mac-2026-12-14
```

## Start from the transfer ZIP

Extract the ZIP to a local folder. `project/` is the current repository with
Git metadata reconstructed from a Git bundle and an HTTPS origin URL; no local
credential configuration is copied. Open this directory for further work.
`repository.bundle` independently preserves the local branches and tags.

The ZIP also contains local research artifacts and logs under `project/`, the
earlier workspace under `legacy-workspace/`, and unapplied refactor candidates
under `paused-candidates/`. Read `TRANSFER_MANIFEST.json` and
`TRANSFER_EXCLUSIONS.json` at the archive root for file hashes and omissions.

Disposable TLS private keys, credential files, Python virtual environments,
caches, and duplicate publishing-checkout files are omitted. Historical
Windows toolchains/dependency archives, where present, are retained for
provenance; they cannot serve as native Mac executables. Do not install old
fixture certificates into the Mac trust store. Recreate disposable keys for
new experiments rather than reusing historical keys.

## GitHub-only alternative

```sh
git clone --branch transfer/mac-2026-12-14 https://github.com/sarveshnimbalkar/Hybrid-Post-quantum-TLS-Retry-Security-Testbed.git
cd Hybrid-Post-quantum-TLS-Retry-Security-Testbed
```

GitHub contains source, drafts, audit notes and selected summaries. The local
research artifacts are in the transfer ZIP, not the source repository. Copy
`project/artifacts/` from the ZIP into the clone to retain the full local study.
The ZIP also preserves ignored logs and older local runs that a clone lacks.

## Recreate the optional audit environment

Use an installed Python compatible with the pinned tools; Python 3.11 was used
for the recorded developer environment. These shell commands create a fresh
Mac environment rather than copying the Windows virtual environment:

```sh
python3 -m venv .venv-quality
.venv-quality/bin/python -m pip install -r requirements-audit.txt
.venv-quality/bin/python -m pip install --require-hashes -r requirements-phase4.txt
.venv-quality/bin/python -B scripts/check_suite.py --analysis
```

For full live TLS tests, use the pinned Dockerfile/Compose workflow documented
in [reproducibility](REPRODUCIBILITY.md). Install a suitable Docker runtime
separately. Mac/Apple Silicon execution has not been verified in this transfer.
Do not substitute the Mac system curl or its Python SSL library and assume
hybrid-group support. `scripts/build_phase3.py` currently targets Windows x64;
the Go/Java study needs separately validated toolchains on another platform.

## Resume the paused audit

Read [the checkpoint](AUDIT_RESUME.md) before running the complete suite or
applying candidates. The two originally RED regression tests are now fixed;
use the branch update above when starting from the original ZIP.
The full post-refactor golden verification was interrupted and must be rerun:

```sh
.venv-quality/bin/python -B scripts/check_golden.py
```

Do not regenerate `tests/golden/invariants.json` to make a change pass. Saved
Windows path strings and provenance remain historical evidence, not current
Mac executable paths. Missing artifacts or platform-dependent failures must
be reported and investigated; passing on Mac is not claimed here.
