INSTANCE_MERGED := instance-from-environment.yaml
TRANSFORM_SCRIPT := transform_from_environment.py

# Declared PHONY so env-var changes always propagate into the merged file.
# cookiecutter is invoked with -f and tolerates regeneration cheaply.
.PHONY: $(INSTANCE_MERGED)
$(INSTANCE_MERGED): instance.yaml $(TRANSFORM_SCRIPT) $(MXENV_TARGET)
	$(VENV_FOLDER)/bin/python $(TRANSFORM_SCRIPT)

# Seed content uses sources/plone-pgcatalog/example/scripts/seed_content.py
# as tooling. This is the only place production-like reads the local sources/
# tree — for build-time tooling, NOT as an editable runtime install.
seed: plone-site-create
	$(VENV_FOLDER)/bin/zconsole run instance/etc/zope.conf \
	  ../../../sources/plone-pgcatalog/example/scripts/seed_content.py
.PHONY: seed
