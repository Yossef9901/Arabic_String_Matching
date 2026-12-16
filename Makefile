PYTHON ?= python

.PHONY: all test analyze
all:
	$(PYTHON) run_all.py

test:
	$(PYTHON) run_all.py --test-only

analyze:
	$(PYTHON) run_all.py --analyze-only

