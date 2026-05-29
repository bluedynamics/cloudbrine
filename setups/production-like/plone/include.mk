INSTANCE_MERGED := instance-from-environment.yaml
TRANSFORM_SCRIPT := transform_from_environment.py
INSTANCE_ENV_SIG := .mxmake/instance-env.sig

# Track changes to INSTANCE_* env vars via a content-addressed sig file.
# If the current env hashes to the same value, the sig file isn't touched and
# the merged YAML doesn't rebuild. This keeps cookiecutter from re-cloning the
# template on every invocation.
$(INSTANCE_ENV_SIG): FORCE
	@mkdir -p $(dir $@)
	@env | grep -E '^INSTANCE_' | sort | sha256sum > $@.new
	@cmp -s $@.new $@ 2>/dev/null || mv $@.new $@
	@rm -f $@.new

FORCE:
.PHONY: FORCE

$(INSTANCE_MERGED): instance.yaml $(TRANSFORM_SCRIPT) $(MXENV_TARGET) $(INSTANCE_ENV_SIG)
	$(VENV_FOLDER)/bin/python $(TRANSFORM_SCRIPT)

# Seed content from sources/plone-pgcatalog/example. This is the only place
# production-like reads the local sources/ tree — as build-time tooling, NOT
# an editable runtime install.
SEED_DATA := ../../../sources/plone-pgcatalog/example/seed_data.json.gz
SEED_SCRIPT := ../../../sources/plone-pgcatalog/example/scripts/seed_content.py

seed: plone-site-create
	@ln -sf $(SEED_DATA) seed_data.json.gz
	$(VENV_FOLDER)/bin/zconsole run instance/etc/zope.conf $(SEED_SCRIPT)
.PHONY: seed
