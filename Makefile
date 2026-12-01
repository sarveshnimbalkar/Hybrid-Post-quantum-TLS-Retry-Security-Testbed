PYTHON ?= python3
BOUND ?= 2
REPEATS ?= 1
.PHONY: demo test campaign clean
demo:
	$(PYTHON) -m pqc_model.evaluate_v1 --bound 1 --repeats 1 --output artifacts/demo
	$(PYTHON) scripts/check_suite.py --campaign artifacts/demo/summary.json
test:
	$(PYTHON) scripts/check_suite.py
campaign:
	$(PYTHON) -m pqc_model.evaluate_v1 --bound $(BOUND) --repeats $(REPEATS) --output artifacts/campaign
	$(PYTHON) scripts/check_suite.py --campaign artifacts/campaign/summary.json
clean:
	$(PYTHON) -c "from pathlib import Path; import shutil; root=Path('artifacts').resolve(); base=Path.cwd().resolve(); assert root == base / 'artifacts'; [shutil.rmtree(p) for p in (root/'demo', root/'campaign') if p.exists() and not p.is_symlink() and p.resolve().parent == root]"
