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
| plone.registryfromenviron | Überschreibt `plone.registry`-Werte aus Umgebungsvariablen, statt sie in der ZODB zu pflegen (12-Factor-Config) | bluedynamics/plone-registryfromenviron |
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

`plone.observability` (1.2.0) ist im `production-like`-Setup voll verdrahtet: drei
serving-only WSGI-Filter (`healthserver`, `opentelemetry`, `observability`); die ZCML lädt
automatisch (das Paket bringt seit 1.0.0b5 einen `z3c.autoinclude`-Entry-Point mit), Health-Server
auf :8082, `@@metrics` am Zope-Root und ein `grafana/otel-lgtm`-Container (Grafana auf :3001, OTLP
auf :4317/:4318). Das Tracing schlüsselt einen Request bis auf Viewlet/Portlet/Subrequest-Ebene
auf, jeweils mit ZODB-Objekt-Ladezahl **und** -Ladezeit (`plone.zodb.objects_loaded` /
`plone.zodb.load_time_ms`). Health-Probes, Prometheus-Metrics **und** Tracing laufen end-to-end
verifiziert. Details im production-like-README.
