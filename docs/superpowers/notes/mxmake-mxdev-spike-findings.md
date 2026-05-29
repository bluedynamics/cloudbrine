# mxmake / mxdev / cookiecutter-zope-instance — spike findings

**Date:** 2026-05-29
**Versions tested:** mxmake 2.2.0, mxdev 5.3.0, Python 3.14.3, cookiecutter-zope-instance (local source).

## Summary table

| Question | Finding | Impact on plan |
|---|---|---|
| mxdev `fs` install-mode default | **editable** (`-e .//abs/path`) | No `install-mode = editable` needed in mx.ini source sections |
| mxmake init non-interactive | **Requires `-p preseed.yaml`** (otherwise interactive `inquirer` prompt fails in non-TTY) | Each setup project ships a `preseed.yaml` |
| Existing mx.ini behaviour | `mxmake init` skips writing mx.ini if it exists: *"Skip generation of mx configuration file, file already exists"* | Ship both `preseed.yaml` AND a hand-written `mx.ini` |
| Topic settings flow | Preseed `topics.<topic>.<domain>` keys → Makefile `?=` defaults | Topic settings go in preseed, NOT in mx.ini topic sections |
| `[applications.zope]` instance hook | `$(ZOPE_INSTANCE_TARGET): $(COOKIECUTTER_TARGET) $(ZOPE_CONFIGURATION_FILE)` | Set `ZOPE_CONFIGURATION_FILE = instance-from-environment.yaml` and add a make rule for that file in `include.mk` |
| `INCLUDE_MAKEFILE` default | `include.mk` (in the project root) | Matches the planned filename |
| Install sentinel | `$(INSTALL_TARGET)` (singular, sentinel file). `INSTALL_TARGETS` (plural) is the append-list. | Use `$(INSTALL_TARGET)` as the prereq in custom run targets |
| Plone site targets | `plone-site-create`, `plone-site-purge`, `plone-site-recreate` — all `zconsole run` + env flags | As planned |
| `transform_from_environment.py` | Needs pyyaml; outputs `instance-from-environment.yaml`. Env vars: `INSTANCE_*`, `_DICT_` separator for nested dicts | Run with `$(VENV_FOLDER)/bin/python` after install |

## Detailed findings

### 1. mxdev `fs` sources are editable by default

`mx.ini`:
```ini
[settings]
default-target = /home/jensens/ws/cdev/cloudbrine/sources

[zodb-pgjsonb]
vcs = fs
url = zodb-pgjsonb
```

→ `requirements-mxdev.txt`:
```
-e .//home/jensens/ws/cdev/cloudbrine/sources/zodb-pgjsonb
```

The double-slash (`.//`) is just the `default-target` (`.`) + `url` (the absolute path) concatenation. Pip handles it fine.

### 2. `mxmake init` needs `-p preseed.yaml` to be non-interactive

Without `-p`, mxmake launches `inquirer` for topic selection, which fails with `termios.error: Inappropriate ioctl for device` in any non-TTY environment (CI, scripts, sub-Makefiles).

`mxmake init` flags:
```
-p, --preseeds PRESEEDS    Preseeds file
--project-path-python PROJECT_PATH_PYTHON
```

### 3. Preseed shape

YAML schema observed (from the `mxmake/main.py` source):

```yaml
mx-ini: false        # if true and mx.ini doesn't exist, mxmake writes a fresh one
topics:
  core:
    mxenv:
      PYTHON_PACKAGE_INSTALLER: uv
      UV_PYTHON: "3.14"
    sources: {}        # empty dict = enable topic with defaults
  applications:
    zope:
      ZOPE_CONFIGURATION_FILE: instance-from-environment.yaml
    plone:
      PLONE_SITE_CREATE_FAIL_IF_EXISTS: "False"
ci-templates: []     # optional CI scaffolds
```

The `topics:` keys must be domain-grouped (e.g. `core.mxenv` becomes `core: {mxenv: {...}}`).

### 4. Workflow each setup project follows

```bash
# 1. Authoring time: commit mx.ini (sources, [plone-site]) + preseed.yaml (topic settings).
# 2. Bootstrap:
uv venv --python 3.14
.venv/bin/pip install mxmake
.venv/bin/mxmake init -p preseed.yaml    # generates Makefile, leaves mx.ini alone
# 3. Run normal targets:
make install                              # mxdev sources + pip install
make zope-instance                        # runs cookiecutter
make plone-site-create
make zope-start
```

### 5. include.mk hook for `instance-from-environment.yaml`

```makefile
INSTANCE_MERGED := instance-from-environment.yaml
TRANSFORM_SCRIPT := ../../../sources/cookiecutter-zope-instance/helpers/transform_from_environment.py

$(INSTANCE_MERGED): instance.yaml $(TRANSFORM_SCRIPT) $(MXENV_TARGET)
	$(VENV_FOLDER)/bin/python $(TRANSFORM_SCRIPT)
```

Because mxmake's zope topic generates the rule
`$(ZOPE_INSTANCE_TARGET): $(COOKIECUTTER_TARGET) $(ZOPE_CONFIGURATION_FILE)`,
setting `ZOPE_CONFIGURATION_FILE = instance-from-environment.yaml` makes the cookiecutter step depend on our merged file — and our rule above produces it from the base `instance.yaml` + env vars.

No `ZOPE_INSTANCE_TARGET_DEPS` variable exists; this prereq-chain approach is the correct hook.

### 6. `applications.plone` topic

Provides:
- `plone-site-create` — `PLONE_SITE_CREATE=True PLONE_SITE_PURGE=False zconsole run zope.conf plone-site.py`
- `plone-site-purge` — `PLONE_SITE_CREATE=False PLONE_SITE_PURGE=True ...`
- `plone-site-recreate` — both `True`

All depend on `$(ZOPE_RUN_TARGET)` which transitively depends on install + instance generation.

The `plone-site.py` script is rendered from `.mxmake/files/plone-site.py.tpl` by mxmake init, consuming the `[plone-site]` section from `mx.ini` (NOT from preseed).

### 7. Two-file authoring model

The clean split:

- **`preseed.yaml`** (per project, committed) — topic settings (UPPERCASE `?=` Makefile vars)
- **`mx.ini`** (per project, committed) — sources block + `[plone-site]` block + anything else mxdev/mxmake consume at runtime (not init)
- **`Makefile`** — generated, gitignored
- **`.mxmake/`** — generated, gitignored
