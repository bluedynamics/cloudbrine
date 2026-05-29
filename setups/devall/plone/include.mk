# Hook: render instance-from-environment.yaml from instance.yaml + INSTANCE_* env vars
# before the cookiecutter step in the applications.zope topic.

INSTANCE_MERGED := instance-from-environment.yaml
TRANSFORM_SCRIPT := ../../../sources/cookiecutter-zope-instance/helpers/transform_from_environment.py

# Declared PHONY so env-var changes always propagate into the merged file.
# cookiecutter is invoked with -f and tolerates regeneration cheaply.
.PHONY: $(INSTANCE_MERGED)
$(INSTANCE_MERGED): instance.yaml $(TRANSFORM_SCRIPT) $(MXENV_TARGET)
	$(VENV_FOLDER)/bin/python $(TRANSFORM_SCRIPT)
