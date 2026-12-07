# Measured client configurations

The research matrix selects OpenSSL-backed curl plus the Go and SunJSSE clients
in this directory. Narrowing and guarded wrappers are explicit controls, not
claims about an unmodified library default.

See [Phase 3 status](../docs/PHASE3_STATUS.md),
[Go details](../docs/PHASE3_GO.md), [Java details](../docs/PHASE3_JAVA.md),
[measured results](../docs/PHASE3_RESULTS.md) and
[scenario extension](../docs/HOWTO_ADD_SCENARIO.md).
Local binary distributions live under ignored artifacts and are not source.
Changing binaries, offers or retry profiles requires new capability checks and
a separately frozen campaign. Do not update historical predictions to match a run.
