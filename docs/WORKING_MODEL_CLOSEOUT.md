# Local working-model closeout

**Overall acceptance remains blocked by Windows Go strict TLS shutdown.** This is not a fully fixed-model certificate. The reviewed exit-snapshot run retains four failures out of twelve ordinary operations.

| Scope | State |
|---|---|
| Recorded typing, audit, legacy cleanup and Vulture triage | Completed scope remains unchanged; see [current status](WORKING_MODEL_STATUS.md) and its historical acceptance records |
| Portable Windows/macOS setup and ordinary Java/socket/TLS checks | Existing native acceptance records retained; support is limited to their tested configurations |
| Existing Java, Go and curl normal functionality | Existing acceptance records retained; a completed HTTP request does not imply strict Windows Go shutdown passed |
| Completed Windows exit workflow | Reviewed locally: HTTP 12/12, strict 8/12; failed cases 05, 06, 10, 11 preserved; [evidence and limits](go-normal-shutdown/EXIT_RESULT.md) |
| Hypothesis about pending cleanup at main exit | Not supported by this population: complete reported snapshots show no cleanup stack at exit, including all four failures |
| Reset cause / repair | Unresolved; no validated repair within the behavior freeze. No failure reclassified, retry added, or shutdown assertion weakened |
| Held behavior-changing proposals | T01, D03/D04 and R03/R04 remain outside active code, as previously required |
| Original model / paper | Original inputs, behavior and golden data unchanged; paper stays on hold |
| Publication | No push or new workflow dispatch in this review; results and backup are local |

Verification is separated from acceptance: offline readers can pass record-integrity checks while correctly reporting four strict failures. The local review verifies the original executable/arguments/output binding, source-commit provenance, saved-record hashes and original/golden identity. Focused tests exercise metadata interpretation and debugger RPC contracts. No experimental model study is rerun.

No further identical request populations were launched to seek a pass. No behavior-preserving repair has been validated; the current instruction prohibits changing the existing client/endpoint behavior. The project must retain this blocker instead of being declared complete by changing an acceptance rule or relabeling failed evidence.
