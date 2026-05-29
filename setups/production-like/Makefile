SHELL := bash

ifneq (,$(wildcard ./.env))
include .env
export
endif

.PHONY: up up-volto up-classic down clean logs install bootstrap plone-site plone-run seed help

help:
	@echo "Targets:"
	@echo "  make up           docker compose up + install plone venv"
	@echo "  make plone-site   create the Plone site (run once)"
	@echo "  make plone-run    start Zope in the foreground (host)"
	@echo "  make seed         populate the site with seed content"
	@echo "  make up-volto     enable the Volto frontend profile"
	@echo "  make up-classic   disable the Volto frontend profile"
	@echo "  make down         docker compose down"
	@echo "  make clean        full teardown: venv, mxmake artifacts, pgdata volume"

bootstrap:
	@if [ ! -f plone/Makefile ]; then \
	  cd plone && uv venv --python 3.14 && \
	  uv pip install --python .venv/bin/python mxmake && \
	  .venv/bin/mxmake init -p preseed.yaml; \
	fi

up: bootstrap
	docker compose up -d
	$(MAKE) -C plone install

up-volto:
	docker compose --profile volto up -d
	PLONE_DISTRIBUTION=volto $(MAKE) -C plone plone-site-recreate

up-classic:
	docker compose up -d
	PLONE_DISTRIBUTION=classic $(MAKE) -C plone plone-site-recreate

install: bootstrap
	$(MAKE) -C plone install

plone-site:
	$(MAKE) -C plone plone-site-create

plone-run:
	$(MAKE) -C plone zope-start

seed:
	$(MAKE) -C plone seed

down:
	docker compose --profile volto down

logs:
	docker compose logs -f

clean: down
	-$(MAKE) -C plone clean 2>/dev/null
	rm -rf plone/.venv plone/.mxmake plone/Makefile plone/instance plone/instance-from-environment.yaml plone/requirements-mxdev.txt
	docker compose down -v
