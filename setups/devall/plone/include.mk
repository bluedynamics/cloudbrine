# Hook: render instance-from-environment.yaml from instance.yaml + INSTANCE_* env vars
# before the cookiecutter step in the applications.zope topic.

INSTANCE_MERGED := instance-from-environment.yaml
TRANSFORM_SCRIPT := ../../../sources/cookiecutter-zope-instance/helpers/transform_from_environment.py

$(INSTANCE_MERGED): instance.yaml $(TRANSFORM_SCRIPT) $(MXENV_TARGET)
	$(VENV_FOLDER)/bin/python $(TRANSFORM_SCRIPT)
