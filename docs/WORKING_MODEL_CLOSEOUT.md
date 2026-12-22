# Local working-model closeout

**Authorized cleanup repair implemented locally; native Windows acceptance remains pending.** The final macOS build passes strict normal shutdown 12/12. This does not certify that all Windows failures are eliminated.

| Scope | State |
|---|---|
| Recorded typing, audit, legacy cleanup and Vulture triage | Completed scope unchanged; see [current status](WORKING_MODEL_STATUS.md) |
| Portable setup and ordinary Java/socket/TLS checks | Existing native acceptance records retained for their tested configurations |
| Normal/default Go cleanup | Repaired locally in 5214d4bf: TLS notification, TCP send-half-close, TLS/TCP EOF and synchronized physical close |
| Local repair acceptance | Nine race-enabled cleanup tests; go vet; final macOS normal HTTP/strict shutdown 12/12; 11 application/schema contract checks |
| Windows / Intel macOS builds | Windows amd64/arm64 and macOS amd64 compile; repaired Windows executables have not been run natively |
| Historical Windows failures | All retained unchanged; exit-only workflow remains HTTP 12/12 and strict 8/12 |
| Verdicts, schemas, predictions and golden data | No changes; original 157 input hashes remain identical |
| Held unrelated behavior-changing proposals | T01, D03/D04 and R03/R04 remain outside active code |
| Research paper / publication | Paper on hold; no push or new workflow dispatch |

[Repair record](go-normal-shutdown/CLEANUP_REPAIR.md) binds the final source to its local observations, cross-build metadata and regression controls. The before-test demonstrates premature physical close, rather than claiming a Windows reset was reproduced on macOS. The remedy is limited to the newly authorized cleanup behavior; request, policy and result contracts remain unchanged.

Native Windows acceptance remains the only unverified part of this cleanup repair. Local success and compile checks cannot replace that result. No acceptance rule was weakened, no failed Windows observation was relabeled, and no original report was replaced.
