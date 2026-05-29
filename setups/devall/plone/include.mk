INSTANCE_MERGED := instance-from-environment.yaml
TRANSFORM_SCRIPT := ../../../sources/cookiecutter-zope-instance/helpers/transform_from_environment.py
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
