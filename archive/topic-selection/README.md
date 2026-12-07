# Historical topic-selection pilots

These early local pilots are retained for reproducibility, not as evidence of
novelty or current research results. Their Python files and regression tests
moved from `topic-selection/`; pilot import bootstrap and source lookup were
adapted to the archive location. Historical evidence artifacts elsewhere in the
repository retain their original paths, bytes and hashes.

`pqc_wire.py` here is the historical observer used by these pilots. The active
runtime uses `pqc_model/wire.py`, initially copied without changes from that
observer. They are distinct files; future active observer changes do not rewrite
the archived pilot copy.

From the repository root, run the retained strict test scope with:

```text
python -B scripts/check_suite.py --legacy
```

The launcher still builds a self-contained frozen `source/topic-selection/`
layout with the exact toolchain dependencies. Its snapshot keys describe that
frozen layout, rather than the current repository archive paths.
