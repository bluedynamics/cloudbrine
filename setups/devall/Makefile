SHELL := bash

# Load .env if present, export to every recipe + sub-make
ifneq (,$(wildcard ./.env))
include .env
export
endif

.PHONY: up up-volto up-classic down clean logs install plone-site plone-run thumbor-run help

help:
	@echo "Targets:"
	@echo "  make up           docker compose up + install both venvs"
	@echo "  make install      install both venvs only (no docker)"
	@echo "  make plone-site   create the Plone site (run once)"
	@echo "  make plone-run    start Zope in the foreground (host)"
	@echo "  make thumbor-run  start Thumbor in the foreground (host)"
	@echo "  make logs         tail docker compose logs"
	@echo "  make down         docker compose down"
	@echo "  make clean        down + remove venvs + remove pgdata volume"

up:
	docker compose up -d
	$(MAKE) -C plone install
	$(MAKE) -C thumbor install

# Switch the Plone site to Volto: bring up the volto frontend container, set
# PLONE_DISTRIBUTION=volto (read by plone-site.py), and recreate the site.
up-volto:
	docker compose --profile volto up -d
	PLONE_DISTRIBUTION=volto $(MAKE) -C plone plone-site-recreate

# Switch back to Classic UI.
up-classic:
	docker compose up -d
	PLONE_DISTRIBUTION=classic $(MAKE) -C plone plone-site-recreate

install:
	$(MAKE) -C plone install
	$(MAKE) -C thumbor install

plone-site:
	$(MAKE) -C plone plone-site-create

plone-run:
	$(MAKE) -C plone zope-start

thumbor-run:
	$(MAKE) -C thumbor thumbor-run

down:
	docker compose --profile volto down

logs:
	docker compose logs -f

clean: down
	-$(MAKE) -C plone clean 2>/dev/null
	-$(MAKE) -C thumbor clean 2>/dev/null
	rm -rf plone/.venv plone/.mxmake plone/Makefile plone/instance plone/instance-from-environment.yaml plone/requirements-mxdev.txt
	rm -rf thumbor/.venv thumbor/.mxmake thumbor/Makefile thumbor/requirements-mxdev.txt
	docker compose down -v
