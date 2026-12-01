PYTHON ?= python3
BOUND ?= 2
REPEATS ?= 1
RUNNER ?= docker
# Match the Linux host user so bind-mounted evidence remains writable.
export PQC_RUN_UID := $(shell id -u)
export PQC_RUN_GID := $(shell id -g)
.PHONY: demo test campaign build prepare native-demo native-test native-campaign clean native-clean
ifeq ($(RUNNER),native)
demo: native-demo
test: native-test
campaign: native-campaign
clean: native-clean
else
demo test campaign: prepare
demo:
	docker compose run --rm testbed make native-demo
test:
	docker compose run --rm testbed make native-test
campaign:
	docker compose run --rm testbed make native-campaign BOUND=$(BOUND) REPEATS=$(REPEATS)
clean:
	docker compose run --rm testbed make native-clean
endif
build:
	docker compose build
prepare: build
	mkdir -p artifacts
	docker image inspect pqc-testbed:local > artifacts/container-image.json
# Unique output directories preserve earlier evidence on repeated invocations.
native-demo native-campaign: RUN_ID = $(shell $(PYTHON) -c "import uuid; print(uuid.uuid4().hex)")
native-demo:
	@out=artifacts/demo/$(RUN_ID); $(PYTHON) -B -m pqc_model.evaluate_v1 --bound 1 --repeats 1 --output $$out && $(PYTHON) -B scripts/check_suite.py --campaign $$out/summary.json
native-test:
	$(PYTHON) -B scripts/check_suite.py
	$(PYTHON) -B scripts/check_suite.py --legacy
native-campaign:
	@out=artifacts/campaign/$(RUN_ID); $(PYTHON) -B -m pqc_model.evaluate_v1 --bound $(BOUND) --repeats $(REPEATS) --output $$out && $(PYTHON) -B scripts/check_suite.py --campaign $$out/summary.json
native-clean:
	$(PYTHON) -c "from pathlib import Path; import shutil; root=Path('artifacts').resolve(); base=Path.cwd().resolve(); assert root == base / 'artifacts'; [shutil.rmtree(p) for p in (root/'demo', root/'campaign') if p.exists() and not p.is_symlink() and p.resolve().parent == root]"
