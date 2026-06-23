# plone.observability ins cloudbrine-Ecosystem aufnehmen

**Date:** 2026-06-23
**Status:** Approved (design)

## Summary

`plone.observability` (GitHub org `plone`, written by Jens Klein) wird ins
cloudbrine-Ecosystem aufgenommen. Drei Ebenen:

- **A — Ecosystem-Registrierung (global):** `sources.ini`-Eintrag, damit das
  Repo via mxdev mitgeklont/entwickelt wird (analog `cookiecutter-zope-instance`
  aus der plone-org).
- **B — Voll-Integration in `setups/production-like`:** gepinntes PyPI-Requirement
  + Laufzeit-Konfiguration (Env-Vars) + Observability-Backend in `compose.yml`.
- **C — Doku:** neues `docs/ecosystem.md` mit Überblick aller Ecosystem-Pakete
  und Einordnung von plone.observability.

## Package facts (verified)

- Distribution: `plone.observability`, latest release **1.0.0b3** (2026-06-22).
- Plone 6.2, Python 3.10–3.14.
- Tracing-Extra: `opentelemetry` (respektiert `OTEL_*` Env-Vars, OTLP-Export).
- Metrics: `@@metrics` (Prometheus-Text/JSON). Health-Probes `/live` `/ready`
  `/startup` auf Port 8081 (`PLONE_OBSERVABILITY_HEALTH_PORT`).
- Kein Backend strikt nötig; sinnvoll: OTLP-Collector (Traces) + Prometheus-Scraper
  (Metrics).

## Setup constraints that shape the design

- production-like installiert per Konvention **ausschließlich gepinnte
  PyPI-Versionen** — kein editable aus `sources/` (Ausnahme: Seed-Skript).
- Env-Vars erreichen den **Host**-Plone-Prozess über `.env` →
  `INSTANCE_environment_DICT_*` (cookiecutter schreibt sie in die
  `environment`-Section der `zope.conf`).
- **Zope läuft auf Host-Port 8081** → kollidiert mit dem Default-Health-Port von
  plone.observability (8081). Health-Port muss verschoben werden → **8082**.
- Plone läuft als **Host-Prozess**, das Backend im Docker-Netz: Traces gehen per
  **Push** (`localhost:4317`), Metrics werden per **Pull** zurück zum Host
  gescrapet (`host.docker.internal`).
- Das `grafana/otel-lgtm`-Image nutzt Grafana auf Port 3000 → kollidiert mit dem
  Volto-Profil (3000) → auf Host nach **3001** mappen.

## A — Source-Registrierung

In `sources.ini` ergänzen:

```ini
[plone.observability]
url = git@github.com:plone/plone.observability.git
```

mxdev klont nach `sources/plone.observability`. Rein für Entwicklung/Mitführen —
production-like installiert davon **nicht** editable.

## B — Requirement (PyPI-Pin)

In `setups/production-like/plone/requirements.txt`:

```
plone.observability[opentelemetry]==1.0.0b3
```

`requirements-mxdev.txt` spiegelt das (wird ohnehin aus requirements.txt erzeugt).
Installation via vorhandenem `make install`.

## B — Backend: grafana/otel-lgtm in compose.yml

Neuer Service in `setups/production-like/compose.yml`:

```yaml
  observability:
    image: grafana/otel-lgtm:latest
    ports:
      - "3001:3000"     # Grafana UI (3000 kollidiert mit volto)
      - "4317:4317"     # OTLP gRPC (Plone-Host pusht Traces hierher)
      - "4318:4318"     # OTLP HTTP
    volumes:
      - ./observability/prometheus.yaml:/otel-lgtm/prometheus.yaml:ro
    extra_hosts:
      - "host.docker.internal:host-gateway"
```

Neue Datei `setups/production-like/observability/prometheus.yaml`: Scrape-Job, der
die Plone-Metrics am Host abholt (`host.docker.internal:<metrics-port>`). lgtm
bündelt Collector + Prometheus/Mimir + Tempo + Grafana — Traces (Push) und Metrics
(Pull) landen beide in einer Grafana-UI.

## B — Plone-Laufzeit-Konfiguration (.env.example)

Neue `INSTANCE_environment_DICT_*`-Einträge in
`setups/production-like/.env.example`:

```
INSTANCE_environment_DICT_OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
INSTANCE_environment_DICT_OTEL_SERVICE_NAME=plone-production-like
INSTANCE_environment_DICT_PLONE_OBSERVABILITY_HEALTH_PORT=8082
```

(8082 statt Default 8081 wegen Zope-Port-Kollision.)

## Data flow

```
Host: Zope :8081  ──OTLP push──▶ observability :4317 (Tempo/Traces)
      Plone metrics  ◀──scrape── observability (Prometheus) via host.docker.internal
      Health :8082 (live/ready/startup)
Browser ──▶ Grafana :3001  (Traces + Metrics Dashboards)
```

## Open detail (resolve while writing the plan)

**Wie exponiert plone.observability die Metrics für den Scrape?** Zwei
Möglichkeiten:
- (a) eigener Port (wie der Health-Port, ohne Auth/VHM — ideal für Prometheus), oder
- (b) Plone-View `@@metrics` unter `/Plone/@@metrics` (ggf. Auth/VHM-Themen).

Beim Schreiben des Plans direkt am Paket-Code in `sources/plone.observability`
verifizieren und den Scrape-Target (`host`/`port`/`metrics_path`) in
`prometheus.yaml` entsprechend setzen. Das ist die einzige Unbekannte; alles
andere ist festgelegt.

## C — Doku & README

- Neues `docs/ecosystem.md`: Tabelle aller Pakete (zodb-*, plone-pg*, cloud-vinyl,
  cdk8s-plone, cookiecutter-zope-instance …) + plone.observability mit
  Ein-Zeilen-Zweck und Repo-Link.
- `setups/production-like/README.md`: Observability-Service ergänzen — Grafana-URL
  `:3001`, Health-Port 8082, neue Env-Vars; „What runs where"-Tabelle und
  Quick-Start aktualisieren.
- Kein zentrales CHANGES im Meta-Repo. Ein Changelog-Eintrag gehört ggf. ins
  `plone.observability`-Repo selbst (hier voraussichtlich keine Code-Änderung dort).

## Testing / Verification

Kein Unit-Test-Framework im Meta-Repo (Integrations-Setups). Manuelle Verifikation:

1. `make up && make plone-site && make plone-run`
2. Health: `curl localhost:8082/live` → ok
3. Metrics-Endpoint liefert Prometheus-Text
4. Grafana `:3001`: Plone-Metrics sichtbar; nach ein paar Requests Traces in Tempo

## Out of scope

- devall-Setup (nur production-like wird voll verdrahtet).
- Alternative Backend-Stacks (Prometheus+Grafana+Jaeger, eigenständiger Collector).
- Editable-Install von plone.observability in production-like.
- Vorgefertigte Grafana-Dashboards (Default-Datasources reichen für den Start).
