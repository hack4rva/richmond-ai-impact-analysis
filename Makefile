# Documentation site (MkDocs Material)
#
# Requires Python 3.11+. Commands create/use .venv-docs so analysis
# environments are not disturbed.
#
#   make help          Show targets
#   make docs-install  Install pinned docs dependencies
#   make docs-dev      Live-reload development server
#   make docs-build    Production build into site/
#   make docs-check    Validate links, nav, and production build
#   make docs-clean    Remove generated docs artifacts

PYTHON ?= python3
VENV := .venv-docs
VENV_BIN := $(VENV)/bin
PIP := $(VENV_BIN)/pip
MKDOCS := $(VENV_BIN)/mkdocs
DOCS_REQUIREMENTS := requirements-docs.txt
SITE_DIR := site
PORT ?= 8000

.PHONY: help docs-install docs-dev docs-build docs-clean docs-check docs-sync

help:
	@echo "Documentation site targets"
	@echo ""
	@echo "  make docs-install   Create $(VENV) and install $(DOCS_REQUIREMENTS)"
	@echo "                      Requires $(PYTHON) (3.11+)."
	@echo "  make docs-dev       Serve the docs with live reload on port $(PORT)"
	@echo "                      (override: make docs-dev PORT=8080)."
	@echo "                      Open http://127.0.0.1:$(PORT)/richmond-ai-impact-analysis/"
	@echo "                      (path matches the GitHub Pages site_url)."
	@echo "  make docs-build     Build the production site into $(SITE_DIR)/."
	@echo "  make docs-check     Validate symlinks, navigation, internal links,"
	@echo "                      and a strict production build."
	@echo "  make docs-clean     Remove $(SITE_DIR)/ and $(VENV)/."
	@echo "  make docs-sync      Recreate docsite/ symlinks to source Markdown."
	@echo "  make help           Show this help."
	@echo ""
	@echo "Content source of truth: repository Markdown (README, docs/, reports/,"
	@echo "output/CODEBOOK.md, ATTRIBUTION.md). docsite/ mirrors those files."

$(VENV)/.installed: $(DOCS_REQUIREMENTS) requirements-docs.lock
	$(PYTHON) -c 'import sys; assert sys.version_info >= (3, 11), f"Python 3.11+ required, found {sys.version}"'
	$(PYTHON) -m venv $(VENV)
	$(PIP) install --upgrade pip
	@if [ -f requirements-docs.lock ]; then \
		$(PIP) install -r requirements-docs.lock; \
	else \
		$(PIP) install -r $(DOCS_REQUIREMENTS); \
	fi
	touch $(VENV)/.installed

docs-install: $(VENV)/.installed
	@echo "Documentation dependencies installed in $(VENV)"

docs-sync:
	@mkdir -p docsite/docs docsite/reports docsite/output docsite/guide
	@ln -sfn ../README.md docsite/index.md
	@ln -sfn ../ATTRIBUTION.md docsite/ATTRIBUTION.md
	@ln -sfn ../../docs/methodology.md docsite/docs/methodology.md
	@ln -sfn ../../docs/data-sources.md docsite/docs/data-sources.md
	@ln -sfn ../../docs/robustness.md docsite/docs/robustness.md
	@ln -sfn ../../reports/ai-exposure-and-employment-change.md docsite/reports/ai-exposure-and-employment-change.md
	@ln -sfn ../../reports/transition-capacity.md docsite/reports/transition-capacity.md
	@ln -sfn ../../reports/technical-appendix.md docsite/reports/technical-appendix.md
	@ln -sfn ../../reports/figures docsite/reports/figures
	@ln -sfn ../../output/CODEBOOK.md docsite/output/CODEBOOK.md
	@echo "docsite/ symlinks refreshed"

docs-dev: docs-install docs-sync
	$(MKDOCS) serve -a 127.0.0.1:$(PORT)

docs-build: docs-install docs-sync
	$(MKDOCS) build --strict
	@echo "Built $(SITE_DIR)/"

docs-check: docs-install docs-sync
	$(PYTHON) scripts/docs_check.py
	$(MKDOCS) build --strict
	@echo "docs-check passed"

docs-clean:
	rm -rf $(SITE_DIR)
	rm -rf $(VENV)
	@echo "Removed $(SITE_DIR)/ and $(VENV)/"
