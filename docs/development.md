# Development

## Setting Up uv

This project is set up to use [uv](https://docs.astral.sh/uv/) to manage Python and
dependencies. First, be sure you
[have uv installed](https://docs.astral.sh/uv/getting-started/installation/).

Then
[fork the jlevy/deep-transcribe repo](https://github.com/jlevy/deep-transcribe/fork)
(having your own fork will make it easier to contribute) and
[clone it](https://docs.github.com/en/repositories/creating-and-managing-repositories/cloning-a-repository).

## Basic Developer Workflows

The `Makefile` wraps common development commands. Install FFmpeg, including `ffprobe`,
before running `make test`. The media tests use both to generate and inspect local
fixtures. GitHub Actions installs FFmpeg for CI and release tests.

```shell
# Apply the supply-chain cool-off to direct uv commands below. The Makefile sets
# the same default for its recipes; override the variable explicitly if needed.
export UV_EXCLUDE_NEWER="14 days"

# First, install all dependencies and set up your virtual environment.
# This runs `uv sync --all-extras --all-groups` to install runtime, development,
# optional, and locked build dependencies.
make install

# Run uv sync, lint, and test:
make

# Build wheel:
make build

# Regenerate public and repository-local skill copies from the packaged source:
make sync-skill

# Linting (auto-fixes formatting and lint issues):
make lint

# Linting in check-only mode, matching CI (fails on issues, does not modify files):
make lint-check

# Run Python tests and language-neutral CLI goldens:
make test

# Delete all the build artifacts:
make clean

# Upgrade dependencies to compatible versions:
make upgrade

# To run tests by hand:
uv run pytest   # all Python tests
uv run pytest -s src/module/some_file.py  # one Python test, showing outputs
NPM_CONFIG_IGNORE_SCRIPTS=true npx --yes tryscript@0.1.7 run \
    tests/tryscript/*.tryscript.md

# Build and install current dev executables, to let you use your dev copies
# as local tools:
uv tool install --editable .

# Dependency management directly with uv:
# Add a new dependency:
uv add package_name
# Add a development dependency:
uv add --dev package_name
# Update to latest compatible versions (including dependencies on git repos):
uv sync --upgrade
# Update a specific package:
uv lock --upgrade-package package_name

# Run a shell within the Python environment:
uv venv
source .venv/bin/activate
```

The Tryscript file executes the development CLI in an isolated workspace and records the
complete help surface, model-profile state transition, and a representative parser
error. Update it only after reviewing the full behavioral diff:

```shell
NPM_CONFIG_IGNORE_SCRIPTS=true npx --yes tryscript@0.1.7 run --update \
    tests/tryscript/*.tryscript.md
```

See [uv docs](https://docs.astral.sh/uv/) for details.

## Packaged Documentation and Skill

Deep Transcribe owns one canonical set of executable guidance:

- `src/deep_transcribe/resources/docs.md` is printed by `deep-transcribe --docs`.
- `src/deep_transcribe/resources/skill/` is the authored skill bundle.
- `skills/deep-transcribe/`, `.agents/skills/deep-transcribe/`, and
  `.claude/skills/deep-transcribe/` are generated discovery and local-agent copies.

Edit only the packaged source, then regenerate the checked-in copies:

```shell
make sync-skill
flowmark --auto \
    src/deep_transcribe/resources/docs.md \
    src/deep_transcribe/resources/skill/SKILL.md \
    skills/deep-transcribe/SKILL.md \
    .agents/skills/deep-transcribe/SKILL.md \
    .claude/skills/deep-transcribe/SKILL.md
uv run pytest tests/test_skill.py tests/test_cli.py
```

The test suite fails if a generated bundle drifts from the canonical source.
It also checks exact release pins, complete bundle contents, idempotency, target
selection, forward-format protection, and preservation of host-authored `AGENTS.md`
content.

Before a release, validate the generated `skills/deep-transcribe/` directory with the
current Agent Skills validator, build the distributions, and confirm that the wheel
contains `resources/docs.md`, `resources/skill/SKILL.md`, and
`resources/skill/agents/openai.yaml`.

## IDE setup

If you use VSCode or a fork like Cursor or Windsurf, you can install the following
extensions:

- [Python](https://marketplace.visualstudio.com/items?itemName=ms-python.python)

- [Based Pyright](https://marketplace.visualstudio.com/items?itemName=detachhead.basedpyright)
  for type checking. Note that this extension works with non-Microsoft VSCode forks like
  Cursor.

## Supply Chain Hardening

Dependencies are an attack surface.
Before adding or upgrading any dependency, follow
[**supply-chain-hardening**](https://github.com/jlevy/supply-chain-hardening), a concise
cross-ecosystem guide on installing dependencies safely.
Its key defaults:

- **Cool-off period:** Don’t install or upgrade to a release less than 14 days old
  (absent a documented exception); most malicious publishes are caught within days.
  For uv, set `UV_EXCLUDE_NEWER` to a cool-off window (recent uv accepts a relative
  duration like `"14 days"`); this project sets it in `pyproject.toml`, CI, and the
  Makefile so direct commands and standard workflows default to the same policy.
  Packages owned and released by jlevy are first-party and permanently exempted with
  `[tool.uv.exclude-newer-package]`; the rolling window still applies to third-party
  dependencies. Override it explicitly for a stricter window, such as
  `UV_EXCLUDE_NEWER="30 days" make upgrade`. A reviewed emergency exception must be
  equally explicit, using `UV_EXCLUDE_NEWER="0 days"` only for that invocation and
  recording why the normal gate was bypassed.

- **Standing per-package exceptions:** A few third-party packages are worth less
  cool-off than the default, and they get a dated entry in
  `[tool.uv.exclude-newer-package]` with the reason recorded beside it.
  Today that is `yt-dlp`, which chases YouTube extractor changes and tends to break in
  the field within weeks of a site change, so running it two weeks behind is its own
  kind of failure. Note each entry is a *cutoff, not a floor*: leaving one in place
  freezes that package at an old release, so re-review the dates on every refresh and
  bump them to just past the newest stable version.
  Never point one at a future date, and never at a `.devN` nightly.

- **Vet before adding:** Confirm the package is actually needed and its name is spelled
  correctly (typosquats are common), and prefer a little first-party code over a new
  dependency.

- **Pin, lock, and audit:** Commit your `uv.lock`, pin GitHub Actions to a commit SHA or
  immutable tag, and run a vulnerability audit (e.g. `pip-audit`) after changes.

## Published Examples

`.github/workflows/pages.yml` publishes the homepage in `docs/site/` and an explicit list
of SNL example outputs from `docs/examples/` to <https://jlevy.github.io/deep-transcribe/>
on each push to main that changes them.
To refresh the SNL example, rerun the README's Steering the Output command with
`--html docs/examples/snl-hotel-check-in-transcript.html` and
`--pdf docs/examples/snl-hotel-check-in-transcript.pdf`, which writes the page, its
`.assets/` folder, and the PDF in place.
The export replaces only an assets folder holding its `deep-transcribe-assets.json`
marker, and the committed folder predates the marker, so delete
`docs/examples/snl-hotel-check-in-transcript.assets/` before the first refresh.
Update the two preview PNGs if the page changed.
The workflow fails if a listed file is missing or any relative link on either page does
not resolve.

## Publishing Releases

See [publishing.md](publishing.md) for instructions on publishing to PyPI.

## Documentation

- [uv docs](https://docs.astral.sh/uv/)

- [basedpyright docs](https://docs.basedpyright.com/latest/)

* * *

*This file was built with
[simple-modern-uv](https://github.com/jlevy/simple-modern-uv).*

<!-- This document follows common-doc-guidelines.md.
See github.com/jlevy/practical-prose and review guidelines before editing.
-->
