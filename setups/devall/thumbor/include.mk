thumbor-run: $(INSTALL_TARGET)
	$(VENV_FOLDER)/bin/thumbor --conf=$(CURDIR)/thumbor.conf --port=8888
.PHONY: thumbor-run
