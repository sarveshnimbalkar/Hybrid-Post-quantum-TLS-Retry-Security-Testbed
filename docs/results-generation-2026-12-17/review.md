# Independent results generator review

No actionable correctness findings in the reviewed generator, tests, input pins, template, or RESULTS.md diff.

Validation used `.venv-quality/bin/python`: all six reporting tests passed, and `scripts/reproduce_results.py --check` returned success without writing. Independently counted only the three pinned aggregate JSON files; all are tracked by Git:

| Study | Rows | PASS | VIOLATION | INCONCLUSIVE | Invalid | Mismatch | Valid mismatch |
| --- | --- | --- | --- | --- | --- | --- | --- |
| phase3 | 66 | 56 | 10 | 0 | 0 | 1 | 1 |
| phase4 | 1980 | 1579 | 281 | 120 | 11 | 169 | 158 |
| linux | 1980 | 1680 | 300 | 0 | 0 | 30 | 30 |

These reproduce every measured count in RESULTS.md. The diff expands the measurement table without altering historical prose. Input bytes are checked before JSON parsing, original golden hashes constrain reference inputs, and population validation rejects missing/duplicate cell identities and invalid repeat identities. The Linux input has its explicit manifest hash.

Check mode only compares bytes. Write mode renders and validates before opening a temporary file, writes in the destination directory, then atomically replaces the documentation target; its finally block cleans temporary files. This provides atomic visibility, not a durability guarantee across power loss. No production code, evidence, golden invariants, classifier logic, or historical reports were edited by this review. No network or raw evidence browsing was used.
