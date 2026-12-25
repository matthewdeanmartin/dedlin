# if you wrap everything in uv run, it runs slower.
ifeq ($(origin VIRTUAL_ENV),undefined)
    VENV := uv run
else
    VENV :=
endif

uv.lock: pyproject.toml
	@echo "Installing dependencies"
	@uv sync --all-extras

# `make check` is what CI runs. Nothing in it modifies files, so nothing in it can hide a
# problem by fixing it. `make fix` is the one that modifies files.
.PHONY: check
check: format-check ruff mypy ty pylint bandit deptry metadata-sync-check test
	@echo "All checks passed"

.PHONY: fix
fix: isort black
	$(VENV) metametameta pep621
	$(VENV) ruff check --fix dedlin tests scripts
	$(VENV) mdformat $(MARKDOWN)

# The threshold is fail_under in pyproject.toml
.PHONY: test
test: uv.lock
	@echo "Running unit tests"
	$(VENV) pytest --cov --cov-report=term --cov-report=html

.PHONY: isort
isort:
	@echo "Formatting imports"
	$(VENV) isort dedlin tests scripts

.PHONY: black
black: isort
	@echo "Formatting code"
	$(VENV) black dedlin tests scripts

.PHONY: format-check
format-check:
	@echo "Checking formatting"
	$(VENV) isort --check-only dedlin tests scripts
	$(VENV) black --check dedlin tests scripts

.PHONY: pre-commit
pre-commit: isort black
	@echo "Pre-commit checks"
	$(VENV) pre-commit run --all-files

.PHONY: bandit
bandit:
	@echo "Security checks"
	$(VENV) bandit --quiet --recursive dedlin

.PHONY: pylint
pylint:
	@echo "Linting with pylint"
	$(VENV) pylint dedlin

.PHONY: mypy
mypy:
	@echo "Type checking with mypy"
	$(VENV) mypy

.PHONY: ty
ty:
	@echo "Type checking with ty"
	$(VENV) ty check

.PHONY: ruff
ruff:
	@echo "Linting with ruff"
	$(VENV) ruff check dedlin tests scripts

# -- Python 3.15 trial run ---------------------------------------------------
# Uses a dedicated venv so the normal .venv is never clobbered.

PY315 := 3.15.0rc2
VENV315 := .venv315rc2
PY315_EXE := $(VENV315)/Scripts/python.exe

.PHONY: venv315 venv315-clean test315 check315

venv315:
	@echo "Creating Python $(PY315) trial venv at $(VENV315)"
	@test -x $(PY315_EXE) || uv venv $(VENV315) --python $(PY315)
	uv pip install -e . --group dev --python $(PY315_EXE)

venv315-clean:
	@echo "Recreating Python $(PY315) trial venv from scratch"
	uv venv $(VENV315) --python $(PY315) --clear
	@$(MAKE) venv315

test315: venv315
	@echo "Running unit tests on Python $(PY315)"
	$(PY315_EXE) -m pytest tests -q -p no:randomly

check315: test315
	@echo "Python $(PY315) checks passed."

.PHONY: publish
publish:
	rm -rf dist && $(VENV) uv build

.PHONY: docker
docker:
	docker build -t dedlin -f Dockerfile_local .

.PHONY: docker-run
docker-run:
	bash ./scripts/docker_run.sh --version

.PHONY: check_docs
check_docs:
	$(VENV) interrogate --fail-under 95 dedlin

make_docs:
	pdoc dedlin --html -o docs --force

MARKDOWN := README.md CHANGELOG.md docs

.PHONY: check_md
check_md:
	$(VENV) mdformat --check $(MARKDOWN)

.PHONY: linkcheck
linkcheck:
	@echo "Checking documentation links with MkDocs"
	uv run --no-project --with-requirements docs/requirements.txt --no-build mkdocs build --strict

.PHONY: tox
tox:
	@echo "Running tox"
	$(VENV) tox

.PHONY: spellcheck-enchant
spellcheck-enchant:
	@echo "Running spellcheck with pyenchant (via pylint)"
	$(VENV) pylint dedlin --enable C0401,C0402,C0403 --rcfile=.pylintrc_spell

.PHONY: check_spelling
check_spelling:
	$(VENV) codespell README.md docs dedlin --skip "*.pyc,*lorem_data.py,*/.dedlin_history" --ignore-words=private_dictionary.txt

check_changelog:
	# pipx install keepachangelog-manager
	$(VENV) kaclm validate

.PHONY: deptry
deptry:
	@echo "Running deptry"
	$(VENV) deptry .


.PHONY: metadata-sync-check
metadata-sync-check:
	@echo "Checking generated metadata is in sync"
	$(VENV) metametameta sync-check

# Advisory. It goes by test and release signals, but how stable Dedlin is remains a human decision.
.PHONY: dev-status-check
dev-status-check:
	@echo "Verifying Development Status classifier"
	uvx --from troml-dev-status troml-dev-status validate .

# Same checks as workflow-lint.yml. Needs: gh extension install github/gh-actions-lock
.PHONY: gha-validate
gha-validate:
	@echo "Validating GitHub Actions workflows"
	gh actions-lock --verify
	uvx zizmor==1.33.1 --offline --min-confidence medium .github/workflows

.PHONY: gha-pin
gha-pin:
	@echo "Pinning GitHub Actions to current SHAs"
	$(VENV) python -c "import os, subprocess, sys; token=os.environ.get('GITHUB_TOKEN') or subprocess.run(['gh', 'auth', 'token'], capture_output=True, text=True).stdout.strip(); assert token, 'Set GITHUB_TOKEN or log in with gh auth login'; env=dict(os.environ, GITHUB_TOKEN=token); raise SystemExit(subprocess.run(['gha-update'], env=env).returncode)"

.PHONY: gha-upgrade
gha-upgrade: gha-pin gha-validate
	@echo "GitHub Actions upgrade complete"

.PHONY: check_all_docs
check_all_docs: check_docs check_md check_spelling check_changelog linkcheck

.PHONY: prerelease
prerelease: check check_all_docs
	@echo "Pre-release checks complete"

# ── Dogfooding targets (independent, not wired into check) ───────────────────

.PHONY: dev-status
dev-status:
	@uv run troml-dev-status validate .

.PHONY: dont-be-lazy
dont-be-lazy:
	@uv run dont_be_lazy --root . --no-color summary
	@uv run dont_be_lazy --root . --no-color scan dedlin --no-config-suppressions || true

.PHONY: pydoc-docs
pydoc-docs:
	@uv run pydoc_fork dedlin -o ./pydoc/
