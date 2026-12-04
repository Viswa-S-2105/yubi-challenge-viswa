IMAGE=yubi-auditor

.PHONY: run local test

run:
	docker build -t $(IMAGE) . && docker run --rm $(IMAGE)

local:
	PYTHONPATH=src python3 -m auditor.cli demo

test:
	PYTHONPATH=src python3 -m pytest -q
