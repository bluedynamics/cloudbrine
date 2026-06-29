# plone.observability Ecosystem Integration — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `plone.observability` ins cloudbrine-Ecosystem aufnehmen — als Source registrieren, im `production-like`-Setup voll verdrahten (PyPI-Pin, WSGI-Filter, Env-Vars, Observability-Backend) und dokumentieren.

**Architecture:** cloudbrine ist ein Meta-Repo. `sources.ini` + mxdev klonen Pakete nach `sources/`. Das `production-like`-Setup installiert ausschließlich **gepinnte PyPI-Versionen** (kein editable). Plone läuft als **Host-Prozess** (Zope auf :8081); Postgres/Tika/Thumbor/nginx und neu das Observability-Backend laufen als Container. Traces gehen per OTLP-Push vom Host an das Backend; Metrics werden per Prometheus-Pull zurück zum Host gescrapet.

**Tech Stack:** mxdev, mxmake, cookiecutter-zope-instance, docker compose, PasteDeploy WSGI-Pipeline, OpenTelemetry (OTLP/gRPC), Prometheus, grafana/otel-lgtm.

## Global Constraints

- production-like installiert **nur gepinnte PyPI-Versionen** — kein editable aus `sources/` (einzige Ausnahme: das Seed-Skript). Editable-Wiring ist ausdrücklich NICHT erlaubt.
- Generierte/ignorierte Dateien (NICHT committen): `setups/*/*/requirements-mxdev.txt`, `setups/*/*/instance/`, `setups/*/*/instance-from-environment.yaml`, `setups/*/.env`, `sources/`. Siehe `.gitignore`.
- Getrackte Setup-Dateien: `compose.yml`, `Makefile`, `README.md`, `plone/requirements.txt`, `plone/mx.ini`, `plone/instance.yaml`, `.env.example`, plus neue Dateien.
- Pin-Version: `plone.observability[opentelemetry]==1.0.0b3`.
- Port-Belegung (Host): Zope **8081**, Health-Server **8082** (8081 ist von Zope belegt!), Grafana **3001** (Container 3000 kollidiert mit dem volto-Profil), OTLP **4317** (gRPC) / **4318** (HTTP).
- Commit-Messages enden mit:
  `Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>`

## Verified package facts (read from `sources/plone.observability`)

- **Metrics** sind **ausschließlich** die Plone-View `@@metrics`, registriert `for="OFS.interfaces.IApplication"` mit Permission `zope.Public` → liegt am **Zope-Root**, erreichbar unter `http://<host>:8081/@@metrics` (umgeht nginx/VHM). Default-Formatter: Prometheus-Text.
- **Access-Control:** `is_allowed()` erlaubt **alles**, solange `PLONE_OBSERVABILITY_METRICS_ALLOWLIST` leer/ungesetzt ist. Wir setzen die Allowlist NICHT (Default offen) — der Endpoint ist ohnehin nur im Host/Docker-Netz erreichbar, nicht öffentlich via nginx.
- **Health-Server** (separater Daemon-Thread, eigener Port) bedient NUR `/live` `/ready` `/startup` (JSON). Default-Port 8081 → muss via `PLONE_OBSERVABILITY_HEALTH_PORT` auf 8082 verschoben werden.
- **Tracing** aktiviert sich automatisch, sobald `OTEL_EXPORTER_OTLP_ENDPOINT` (oder `_TRACES_ENDPOINT`) gesetzt ist (`provider.is_enabled()`); Exporter ist OTLP **gRPC**. Endpoint und `OTEL_SERVICE_NAME` liest das OTel-SDK selbst aus den `OTEL_*`-Env-Vars.
- **WSGI-Filter** (Entry-Points `paste.filter_app_factory`):
  - `observability` → `plone.observability.metrics.providers.request:make_filter` (Request-Metrics)
  - `opentelemetry` → `plone.observability.otel.wsgi:make_filter` (Root-Request-Span)
  Beide MÜSSEN in die WSGI-Pipeline, sonst fehlen Request-Metrics und Request-Spans. cookiecutter-zope-instance unterstützt das über `wsgi_filters` (dict) in `instance.yaml`; der Transform-Skript überlagert nur `INSTANCE_*`-Env, nested dicts aus `instance.yaml` bleiben erhalten.
- Env-Vars erreichen den Host-Zope-Prozess über `.env` → `INSTANCE_environment_DICT_*` → cookiecutter schreibt sie in die `<environment>`-Section der `zope.conf`, Zope setzt sie beim Start in `os.environ`.

---

### Task 1: Source-Registrierung in sources.ini

**Files:**
- Modify: `sources.ini` (root)

**Interfaces:**
- Produces: Geklontes Repo `sources/plone.observability` (für Entwicklung; production-like nutzt es NICHT editable).

- [ ] **Step 1: sources.ini ergänzen**

Am Ende von `sources.ini` (root) anhängen:

```ini
[plone.observability]
url = git@github.com:plone/plone.observability.git
```

- [ ] **Step 2: Clone verifizieren**

Run: `./bootstrap-sources.sh`
Expected: u.a. `Updated 'plone.observability' with git.` (oder „Queued … for checkout" beim ersten Mal). Danach existiert `sources/plone.observability/pyproject.toml`.

Verify: `ls sources/plone.observability/pyproject.toml` → Pfad wird gelistet.

> Hinweis: Falls `sources/plone.observability` durch frühere manuelle Klon-Schritte bereits existiert, ist das ok — mxdev pullt es dann nur.

- [ ] **Step 3: Commit**

```bash
git add sources.ini
git commit -m "feat(sources): register plone.observability

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 2: PyPI-Requirement in production-like

**Files:**
- Modify: `setups/production-like/plone/requirements.txt`

**Interfaces:**
- Consumes: nichts.
- Produces: installiertes `plone.observability` inkl. `opentelemetry`-Extra im venv (via `make install`). NICHT in diesem Task installieren — Installation passiert in der End-to-End-Verifikation (Task 6).

- [ ] **Step 1: requirements.txt ergänzen**

`setups/production-like/plone/requirements.txt` — neue Zeile hinzufügen, sodass die Datei lautet:

```
Plone==6.2.0
plone.classicui
plone.volto
plone.pgcatalog[tika]==1.0.0b64
plone.pgthumbor==0.6.4
zodb-pgjsonb==1.12.0
zodb-json-codec==1.6.1
plone.observability[opentelemetry]==1.0.0b3
```

- [ ] **Step 2: Commit**

```bash
git add setups/production-like/plone/requirements.txt
git commit -m "feat(production-like): pin plone.observability[opentelemetry]==1.0.0b3

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

> `requirements-mxdev.txt` ist gitignored und wird von `make install` aus `requirements.txt` + `mx.ini` regeneriert — nicht von Hand bearbeiten.

---

### Task 3: WSGI-Filter in instance.yaml

**Files:**
- Modify: `setups/production-like/plone/instance.yaml`

**Interfaces:**
- Consumes: Entry-Points `egg:plone.observability#opentelemetry` und `egg:plone.observability#observability` (aus Task 2 installiert).
- Produces: generierte `instance/etc/zope.ini` mit beiden Filtern in `[pipeline:main]` (outermost), gefolgt von `httpexceptions`, `zope`.

- [ ] **Step 1: instance.yaml ergänzen**

`setups/production-like/plone/instance.yaml` vollständig ersetzen durch:

```yaml
default_context:
  target: instance
  db_storage: pgjsonb
  wsgi_listen: "0.0.0.0:8081"
  log_level: "INFO"
  wsgi_filters:
    opentelemetry:
      use: "egg:plone.observability#opentelemetry"
    observability:
      use: "egg:plone.observability#observability"
```

Reihenfolge: `opentelemetry` zuerst = äußerster Filter (umschließt den ganzen Request für den Root-Span), dann `observability` (Request-Metrics). Beide haben Default-`position: outer` und landen vor `egg:Zope#httpexceptions` und `zope`.

- [ ] **Step 2: Commit**

```bash
git add setups/production-like/plone/instance.yaml
git commit -m "feat(production-like): wire observability + opentelemetry WSGI filters

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

> Verifikation der gerenderten `zope.ini` erfolgt in Task 6 (nach `make install`/`bootstrap`).

---

### Task 4: Laufzeit-Env-Vars in .env.example

**Files:**
- Modify: `setups/production-like/.env.example`

**Interfaces:**
- Produces: `<environment>`-Einträge in der generierten `zope.conf`: `PLONE_OBSERVABILITY_HEALTH_PORT=8082`, `OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317`, `OTEL_SERVICE_NAME=plone-production-like`.

- [ ] **Step 1: .env.example ergänzen**

Am Ende von `setups/production-like/.env.example` anhängen:

```
# Observability (plone.observability → grafana/otel-lgtm)
# Health server on 8082 — 8081 is already taken by Zope itself.
INSTANCE_environment_DICT_PLONE_OBSERVABILITY_HEALTH_PORT=8082
# OTLP traces are pushed from the host Zope process to the otel-lgtm container.
INSTANCE_environment_DICT_OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
INSTANCE_environment_DICT_OTEL_SERVICE_NAME=plone-production-like
```

- [ ] **Step 2: Commit**

```bash
git add setups/production-like/.env.example
git commit -m "feat(production-like): add observability env vars (health port, OTLP)

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 5: Observability-Backend (grafana/otel-lgtm) in compose.yml + Prometheus-Scrape

**Files:**
- Modify: `setups/production-like/compose.yml`
- Create: `setups/production-like/observability/prometheus.yaml`

**Interfaces:**
- Consumes: Plone-`@@metrics` am Host (`host.docker.internal:8081`), OTLP-Traces auf 4317.
- Produces: Grafana-UI auf Host `:3001`, OTLP-Receiver auf `:4317`/`:4318`.

- [ ] **Step 1: Prometheus-Scrape-Config anlegen**

Create `setups/production-like/observability/prometheus.yaml`:

```yaml
# Scrape config for the bundled Prometheus inside grafana/otel-lgtm.
# Plone runs as a HOST process; the @@metrics view is served at the Zope
# root on :8081 (permission zope.Public, no VHM), reachable from the
# container via host.docker.internal.
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: plone
    metrics_path: /@@metrics
    static_configs:
      - targets: ["host.docker.internal:8081"]
```

- [ ] **Step 2: observability-Service in compose.yml ergänzen**

In `setups/production-like/compose.yml` direkt vor der `volumes:`-Section (nach dem `volto`-Service) einfügen:

```yaml
  observability:
    image: grafana/otel-lgtm:latest
    ports:
      - "3001:3000"     # Grafana UI (container 3000 collides with the volto profile)
      - "4317:4317"     # OTLP gRPC — host Zope process pushes traces here
      - "4318:4318"     # OTLP HTTP
    volumes:
      - ./observability/prometheus.yaml:/otel-lgtm/prometheus.yaml:ro
    extra_hosts:
      - "host.docker.internal:host-gateway"
```

- [ ] **Step 3: compose-Validität prüfen**

Run: `cd setups/production-like && docker compose config >/dev/null && echo OK`
Expected: `OK` (keine YAML-/Schema-Fehler).

- [ ] **Step 4: Mount-Pfad der lgtm-Prometheus-Config verifizieren**

Das grafana/otel-lgtm-Image erwartet die Prometheus-Config unter `/otel-lgtm/prometheus.yaml`. Verifizieren:

Run: `docker run --rm --entrypoint ls grafana/otel-lgtm:latest -la /otel-lgtm/prometheus.yaml`
Expected: Datei existiert (bestätigt den Mount-Pfad).

Falls der Pfad in der verwendeten Image-Version abweicht: korrekten Pfad ermitteln mit
`docker run --rm --entrypoint sh grafana/otel-lgtm:latest -c 'find / -name "prometheus*.y*ml" 2>/dev/null'`
und das Volume-Target in `compose.yml` entsprechend anpassen. Diese Abweichung im Commit-Body dokumentieren.

- [ ] **Step 5: Commit**

```bash
git add setups/production-like/compose.yml setups/production-like/observability/prometheus.yaml
git commit -m "feat(production-like): add grafana/otel-lgtm observability backend

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 6: End-to-End-Verifikation

**Files:** keine (nur Ausführung/Beobachtung).

**Interfaces:**
- Consumes: Tasks 1–5.

> Dieser Task verändert keine getrackten Dateien. Er erzeugt lokale Artefakte (`.env`, venv, `instance/`) — alle gitignored. Kein Commit.

- [ ] **Step 1: .env anlegen und Stack starten**

```bash
cd setups/production-like
cp -n .env.example .env
make up
```
Expected: docker-Services (postgres, tika, thumbor, tika-worker, nginx, observability) laufen; venv wird installiert (inkl. plone.observability + opentelemetry).

- [ ] **Step 2: Gerenderte zope.ini prüfen (WSGI-Filter)**

Run: `grep -A4 '\[pipeline:main\]' plone/instance/etc/zope.ini`
Expected: Pipeline enthält `opentelemetry` und `observability` vor `egg:Zope#httpexceptions` und `zope`; zusätzlich existieren `[filter:opentelemetry]` und `[filter:observability]` mit `use = egg:plone.observability#...`.

- [ ] **Step 3: zope.conf-Environment prüfen**

Run: `grep -iE 'OTEL_|PLONE_OBSERVABILITY_HEALTH_PORT' plone/instance/etc/zope.conf`
Expected: `PLONE_OBSERVABILITY_HEALTH_PORT 8082`, `OTEL_EXPORTER_OTLP_ENDPOINT http://localhost:4317`, `OTEL_SERVICE_NAME plone-production-like` in der `<environment>`-Section.

- [ ] **Step 4: Site anlegen und Zope starten**

```bash
make plone-site
make plone-run    # läuft im Vordergrund — in separatem Terminal weitermachen
```
Expected: Log-Zeile `Health server started on 0.0.0.0:8082` und (wegen gesetztem OTLP-Endpoint) `Activating plone.observability OpenTelemetry tracing`.

- [ ] **Step 5: Health-Probes prüfen**

Run: `curl -fsS localhost:8082/live; echo; curl -fsS localhost:8082/ready; echo`
Expected: JSON mit `"status": "ok"` (HTTP 200).

- [ ] **Step 6: Metrics-Endpoint prüfen**

Run: `curl -fsS localhost:8081/@@metrics | head`
Expected: Prometheus-Text (z.B. `# HELP …` / `# TYPE …` Zeilen). Optional JSON: `curl -fsS -H 'Accept: application/json' localhost:8081/@@metrics | head`.

- [ ] **Step 7: Traffic erzeugen + Grafana prüfen**

```bash
for i in $(seq 1 20); do curl -fsS -o /dev/null localhost:8080/Plone; done
```
Dann im Browser **http://localhost:3001** (Grafana):
- Explore → Datasource **Prometheus**: Query `up` bzw. eine `plone_*`-Metric → Plone-Target liefert Werte.
- Explore → Datasource **Tempo**: nach Service `plone-production-like` suchen → Request-Spans erscheinen.

Expected: Metrics sichtbar UND mind. ein Trace des Plone-Service vorhanden. Falls Prometheus das Plone-Target nicht scrapet: Prometheus-Targets im lgtm-Container prüfen und ggf. den Mount-Pfad aus Task 5/Step 4 korrigieren.

- [ ] **Step 8: Teardown (optional)**

```bash
make down
```

---

### Task 7: Dokumentation — README + ecosystem.md

**Files:**
- Modify: `setups/production-like/README.md`
- Create: `docs/ecosystem.md`

**Interfaces:**
- Consumes: das in Tasks 1–6 etablierte Verhalten.

- [ ] **Step 1: production-like/README.md ergänzen**

In `setups/production-like/README.md` die „What runs where"-Tabelle um eine Zeile erweitern (nach der Volto-Zeile):

```markdown
| Observability (grafana/otel-lgtm) | container | 3001 (Grafana), 4317/4318 (OTLP) |
```

Und einen neuen Abschnitt vor „## Cleanup" einfügen:

```markdown
## Observability

`plone.observability` liefert Health-Probes, Prometheus-Metrics und optionales
OpenTelemetry-Tracing. Das `grafana/otel-lgtm`-Backend (ein Container: OTLP-Collector +
Prometheus + Tempo + Grafana) sammelt beides.

- **Health-Probes** (Host-Prozess): `curl localhost:8082/live` · `/ready` · `/startup`
  (Port 8082, da 8081 von Zope belegt ist — gesetzt via `PLONE_OBSERVABILITY_HEALTH_PORT`).
- **Metrics:** `@@metrics` am Zope-Root, `curl localhost:8081/@@metrics` (Prometheus-Text;
  `Accept: application/json` für JSON). Die gebündelte Prometheus-Instanz scrapet dies via
  `observability/prometheus.yaml`.
- **Tracing:** aktiviert sich automatisch durch `OTEL_EXPORTER_OTLP_ENDPOINT` (`.env`);
  Spans werden per OTLP/gRPC an `:4317` gepusht.
- **Grafana-UI:** http://localhost:3001 (Datasources Prometheus + Tempo vorkonfiguriert).

Die Request-Metrics und der Root-Request-Span entstehen über zwei WSGI-Filter
(`opentelemetry`, `observability`), die in `plone/instance.yaml` unter `wsgi_filters`
in die Pipeline eingehängt sind.
```

- [ ] **Step 2: docs/ecosystem.md anlegen**

Create `docs/ecosystem.md`:

```markdown
# cloudbrine Ecosystem

cloudbrine ist ein Meta-Repo, das eine Familie zusammengehöriger Pakete bündelt:
ZODB auf PostgreSQL/JSONB statt FileStorage, Postgres-basierter Katalog, externe
Bildskalierung via Thumbor, S3-Blobs, Kubernetes-Deployment und Observability.
Die Pakete leben als eigenständige Repos und werden via `sources.ini` + mxdev nach
`sources/` geklont (siehe `bootstrap-sources.sh`).

## Pakete

| Paket | Zweck | Repo |
|---|---|---|
| zodb-json-codec | Schneller pickle→JSON-Transcoder für ZODB (in Rust) | bluedynamics/zodb-json-codec |
| zodb-pgjsonb | ZODB-Storage-Adapter auf PostgreSQL JSONB (nutzt zodb-json-codec) | bluedynamics/zodb-pgjsonb |
| zodb-pgjsonb-thumborblobloader | Thumbor-Bild-Loader, der Blobs aus der `blob_state`-Tabelle von zodb-pgjsonb liest | bluedynamics/zodb-pgjsonb-thumborblobloader |
| zodb-s3blobs | ZODB-Blobs in S3-kompatiblem Object-Storage ablegen | bluedynamics/zodb-s3blobs |
| zodb-convert | Generisches ZODB-Storage-Konvertierungs-Tool | bluedynamics/zodb-convert |
| plone-pgcatalog | PostgreSQL-basierter Katalog für Plone, ersetzt die ZCatalog-BTree-Indizes | bluedynamics/plone-pgcatalog |
| plone-pgthumbor | Thumbor-Bildskalierung für Plone (ersetzt in-ZODB-Scales durch Thumbor-URLs) | bluedynamics/plone-pgthumbor |
| plone.observability | Kubernetes-Style Health-Probes, Prometheus-Metrics und OpenTelemetry-Tracing für Plone | plone/plone.observability |
| cdk8s-plone | TypeScript/Python-CDK8S-Library zum Deployen von Plone auf Kubernetes | bluedynamics/cdk8s-plone |
| cloud-vinyl | Kubernetes-Operator für Vinyl-Cache-Cluster | bluedynamics/cloud-vinyl |
| cookiecutter-zope-instance | Cookiecutter-Template, das die Zope/Plone-Instance-Konfiguration generiert | plone/cookiecutter-zope-instance |

## Setups

Die Pakete werden in `setups/` zu lauffähigen Stacks komponiert:

- **devall** — „alles an" für Entwicklung; cloudbrine-Pakete editable aus `sources/`.
- **production-like** — gepinnte PyPI-Versionen, Container-Chain (Postgres, Tika,
  Thumbor, nginx) und das Observability-Backend (grafana/otel-lgtm). Siehe
  `setups/production-like/README.md`.

## Observability

`plone.observability` ist im `production-like`-Setup voll verdrahtet: zwei WSGI-Filter
(Request-Metrics + Tracing), Health-Server auf :8082, `@@metrics` am Zope-Root und ein
`grafana/otel-lgtm`-Container (Grafana auf :3001, OTLP auf :4317/:4318). Details im
production-like-README.
```

- [ ] **Step 3: Commit**

```bash
git add setups/production-like/README.md docs/ecosystem.md
git commit -m "docs: document observability backend + add ecosystem overview

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Notes / Resolved Open Detail

Die in der Spec offen gelassene Frage „wie exponiert plone.observability die Metrics?" ist gelöst: **Plone-View `@@metrics` am Zope-Root** (Permission `zope.Public`, keine VHM), Allowlist per Default offen. Zusätzlich entdeckt und in den Plan aufgenommen: die **zwei WSGI-Paste-Filter** sind für Request-Metrics und Request-Spans erforderlich (Task 3) — über das in der Spec nur erwähnte Env-Var-Setup hinaus.
