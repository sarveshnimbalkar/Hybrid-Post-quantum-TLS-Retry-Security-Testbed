# Adversarial evidence-validation repair

Both reported bugs are repaired locally, plus the closely related typed-Boolean
validation defect found by the independent reviewer. Nothing was pushed and no
firewall/security setting was changed. Historical campaigns remain unchanged.

## Changes

- Selected ServerHello groups must be corroborated by actual captured ClientHello
  supported groups and final key shares. Missing, malformed or contradictory
  shares yield INCONCLUSIVE, including the numeric-group-flip attack that
  previously changed a recorded VIOLATION into PASS. Legitimate HRR group
  switching remains supported. The redundant group-name string is diagnostic;
  captured numeric protocol fields are the consistency check.
- Every server event must bind to the envelope's operation via its `:1` invocation
  identity. Consistent foreign attempts can no longer supply either safe or
  violating plaintext witnesses, or capability admission.
- Full-handshake evidence requires the exact Boolean `session_reused=False`;
  integer zero is not accepted as equivalent.

## Verification

Five new regression methods were added before implementation. The initial
classifier run failed all five; after repair, 48 focused classifier/evaluator/
runtime tests passed. The complete strict suite passed **275 tests in 77.790s**,
and the legacy suite passed **22 tests in 2.934s**, both with zero skips.
Read [red log](adversarial-repair-verification/adversarial-repair-red.log),
[focused green log](adversarial-repair-verification/adversarial-repair-green.log),
[full suite](adversarial-repair-verification/adversarial-repair-suite.log) and
[legacy suite](adversarial-repair-verification/adversarial-repair-legacy.log).

Offline reassessment of all 66 retained final campaign envelopes reproduced the
original verdict objects exactly. Both recorded attack mutations now return
INCONCLUSIVE. No original manifest, evidence bundle or observed verdict was
rewritten. This is offline reassessment, not a new three-stack live campaign.
The historical curl prediction mismatch remains a finding and is not erased
by this repair. A future live campaign needs new source-bound preregistration.

A fresh-context EGM codebase-details reviewer inspected the actual diff and
wire/runtime contracts and found no material issue within that scope. That was
a static review, not proof that every bug has been eliminated.

Publication was explicitly authorized by the user on 6 December 2026. The
unrelated design draft remains excluded; the original adversarial-finding
record and historical campaign artifacts are preserved.
