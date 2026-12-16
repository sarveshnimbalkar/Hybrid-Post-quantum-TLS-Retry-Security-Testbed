# Client extraction

Saved exact pre-edit source as client.baseline.py. Before editing, characterization passed against baseline. Extracted only config rendering into _render_config, preserving statement sequence and config escaping.

After edit: differential test passed for success, non-ASCII CRLF payload with timeout partial bytes, non-ASCII hostname with spawn OSError, forbidden hostname CRLF, NUL payload, and partial diagnostic persistence failure. Compares complete returned records/errors, subprocess arguments and bytes, pre_spawn event order, and all persisted file bytes. Monotonic values pinned at 11/22.

Commands: .venv-quality/bin/python -m unittest pqc_model.test_client_characterization; Ruff C901 maximum 15; radon cc.

Results: Ruff passes. _transfer Radon 18 -> 13; helper 6. Existing _attempt complexity 22 remains outside bounded extraction. No behavior defects changed.
