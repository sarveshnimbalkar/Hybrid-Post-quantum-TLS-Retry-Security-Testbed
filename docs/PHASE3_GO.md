# Phase 3 Go adapter

Scope: independent Go standard-library TLS implementation, synthetic loopback
POST requests and explicitly named application retry wrappers. This component
alone does not establish the three-stack campaign or any retry result.

## Toolchain provenance

Portable official `go1.27.4.windows-amd64.zip`, downloaded from
[Go downloads](https://go.dev/dl/?mode=json), SHA-256:
`178ab98950ac69ab25069307dc6ade79f3816e414cce95b4da166a115cde1e7e`.
Archive hash was checked before extraction. Toolchain and binaries remain in
ignored `artifacts/`; nothing is installed globally. This is a pinned version,
not a promise that it will remain the latest version.

[Go TLS documentation](https://pkg.go.dev/crypto/tls@go1.27.4) defines
`X25519MLKEM768` (4588), `X25519` (29), explicit `CurvePreferences`, and
`ConnectionState.CurveID`. The documented group-set order is ignored by Go.
Successful verified handshakes report the API-selected group. Failed handshakes
report no selected group; missing metadata does not prove a group was absent.
Actual supported-group offers need separate server/wire corroboration.

## Build and validation

From the repository root, PowerShell:

```powershell
$go = (Resolve-Path artifacts/toolchains/go1.27.4/go/bin/go.exe).Path
Push-Location clients/go
& $go test ./...
& $go build -o ../../artifacts/bin/pqc-go-client.exe .
Pop-Location
```

See [client protocol](../clients/go/README.md) for argv and stdin format.
The executable path is `artifacts/bin/pqc-go-client.exe`. The optional Python
runner is not required; callers can launch it directly with an argv list.

## Evidence boundaries

Input-validation and policy-plan tests are not network measurements. Local
single-transaction tests can verify the method, path, body, trust validation,
TLS/group metadata and bounded failure. Fault-triggered retry scenarios remain
deferred until the campaign predictions have been frozen and locally committed.

No push is authorized. No retry campaign outcome is claimed here.

## Observed local checks (2026-12-03)

The Go test suite passed, including H-only and C-only single transactions,
verbatim request body/path, untrusted certificate rejection, CLI validation and
a stalled-peer deadline. `go vet ./...` exited zero. `go test -race ./...` could
not build because the available TDM-GCC-32 C compiler lacks 64-bit mode; the
checked MSYS 64-bit compiler paths did not contain a compiler. Race verification
is therefore incomplete, not passing.

Two single-success probes of the earlier binary through `runtime_v3` and
`evidence_v3` produced PASS,
completed verdicts and capability admission for groups 4588 and 29. Their local
evidence is under
`artifacts/phase3-go-capability-df542ee4900e46b5bd8daa15f51a6556/`.
Those records identify the earlier binary. After the operation-identity fix
below, the parent workflow must regenerate bound capabilities for the rebuilt
binary before freezing the campaign. They do not establish retry behavior or
capability of a different executable claiming the same stack name.

A fresh review exposed case-insensitive identity matching in Go struct JSON
decoding. Four regression cases failed before the fix: uppercase-only identity,
both orderings of conflicting case variants, and duplicate exact identity keys.
The decoder now requires one exact `operation_id` member and rejects ambiguous
case variants before dialing. The full Go suite and vet passed after the fix.

SHA-256 at this checkpoint:

- `clients/go/main.go`:
  `3b93dda678306b47987f1fa0b6d65049db57f9d28278cb308f3e6214ecb7f83d`
- `clients/go/main_test.go`:
  `c81e58c23601140b5a18763ef1e5815282dd662b4534d52984d5089de5c04ea8`
- `artifacts/bin/pqc-go-client.exe`:
  `4d19793c29a9793af9597f3fd1e4c1bbdc4859e04f7d3aa8eade60a4d5a9189c`

An initial strict Python-suite attempt used the system Python with an unsuitable
TLS backend and failed live hybrid tests. It was interrupted, and no full-suite
pass is claimed here; the parent workflow runs the final suite with its selected
MSYS Python/OpenSSL environment. No v1/v2 source changes were made for this
adapter.
