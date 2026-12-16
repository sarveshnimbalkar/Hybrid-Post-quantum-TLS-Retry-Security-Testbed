# Classifier property domain

Comparator removal properties use its source-defined required fields: allowed_group_ids, operation_id, server_capture, wire, cleanup_ok. compare_v4._prepare_inputs accesses these directly and validates the contract; it does not read payload_sha256. The assessor separately validates payload_sha256. Therefore requiring comparator rejection on digest omission was an unsupported cross-classifier assumption, not a confirmed comparator defect.

Reproduction of that unsupported assumption: construct test_evidence_v3.envelope([4588]), remove payload_sha256, and call compare_v4.classify with parsed connection 1, observed selected_group 4588 and linkage=True. Safety is PASS. This is recorded as a contract difference; no production change is warranted by this observation alone.

Properties cover internally consistent evidence, unique linked connection identities, 1–6 connections and group IDs 29/4588. Independent observation and parsed permutations preserve exact classifier outputs. Server event order and contradictory evidence are outside this domain.
