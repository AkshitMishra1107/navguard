PYTHON ?= python

.PHONY: setup test lint demo dbt-local docs serve evaluate export
setup:
	$(PYTHON) -m pip install -e '.[dev,dbt]'
test:
	$(PYTHON) scripts/verify.py
lint:
	ruff check src tests scripts ingestion
	yamllint .
demo:
	$(PYTHON) -m navguard demo
dbt-local:
	dbt build --project-dir dbt --profiles-dir dbt --target local
docs:
	dbt docs generate --project-dir dbt --profiles-dir dbt --target local
	$(PYTHON) -m navguard site
serve:
	$(PYTHON) -m navguard serve
evaluate:
	$(PYTHON) -m navguard evaluate --provider local
export:
	$(PYTHON) -m navguard export --format csv
