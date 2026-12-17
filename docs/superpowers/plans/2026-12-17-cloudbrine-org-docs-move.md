# cloudbrine.org: Doku-Umzug, Doppelnamen, Dashboard-Rückbau (Implementation Plan)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Die sechs Paket-Dokus ziehen von `bluedynamics.github.io/<repo>/` nach `<repo>.cloudbrine.org`, tragen ihre Produktnamen in Titel, Startseite, README und PyPI-Kurzbeschreibung, laden nichts mehr von fremden Servern, und das alte Ecosystem-Dashboard verschwindet zugunsten von `https://cloudbrine.org/status/`.

**Architecture:** Jede Doku bleibt in ihrem Repo und baut wie bisher mit Sphinx und shibuya. Ein Umzug ändert je Repo die Adressen in `conf.py`, Templates und Texten, bringt Schrift und Mermaid selbst mit und setzt in GitHub Pages die eigene Domain. Ein Prüfskript im Workspace (`site/scripts/check_docs.py`) prüft jede gebaute Doku auf Anfragen an Dritte, alte Adressen, Fuß und Navigation, bevor ein PR aufgeht. Die Hauptsite verlinkt am Ende direkt auf die neuen Adressen.

**Tech Stack:** Sphinx, myst-parser, shibuya, sphinxcontrib-mermaid (Mermaid 11.12.1 selbst ausgeliefert), GitHub Pages (Actions bzw. Branch `gh-pages`), GitHub REST API über `gh`, pytest für die Workspace-Skripte.

**Spec:** `docs/superpowers/specs/2026-12-13-cloudbrine-org-site-and-rebranding-design.md`, Abschnitte 4 und 6 sowie "Reihenfolge", Schritte 3 bis 6. Schritt 7 (Produktnamen im Fließtext) bekommt Plan 3. Plan 1 (`2026-12-13-cloudbrine-org-workspace-and-main-site.md`) ist abgeschlossen, die Hauptsite ist seit 2026-12-14 live.

## Global Constraints

- Paket-, Namespace-, PyPI- und Repo-Namen bleiben. LICENSE-Dateien der Pakete bleiben unberührt.
- Rollenwörter sind endgültig (Jens, 2026-12-17): Database, Codec, S3 Blobs, Convert, Catalog, Imagescaling, Blob Loader, CDK8s, Config. cloud-vinyl behält überall seinen Namen.
- Titel im Rahmen, wörtlich aus der Spec: `Cloudbrine Database · zodb-pgjsonb`, `Cloudbrine Database Codec · zodb-json-codec`, `Cloudbrine Catalog · plone.pgcatalog`, `Cloudbrine Imagescaling · plone.pgthumbor`, `Cloudbrine Deployment CDK8s · cdk8s-plone`, `cloud-vinyl` (unverändert).
- Neue Adressen: `https://<repo>.cloudbrine.org/`, je Repo ein CNAME-Record auf `bluedynamics.github.io`, kein Wildcard-Record. Der Builder der Dokus bleibt `html`, damit alte tiefe Adressen ihren Pfad behalten.
- Unter `cloudbrine.org` lädt keine Seite etwas von fremden Servern: keine Google Fonts, kein jsDelivr, kein `esm.sh`, kein Iconify, kein Abruf von `api.github.com`. `show_ai_links` ist `False`, `github_url` wird nicht gesetzt.
- Herausgeber ist Klein & Partner KG. Die Copyright-Zeile in `conf.py` nennt "Klein & Partner KG" statt "BlueDynamics Alliance" bzw. "Blue Dynamics Alliance", die Jahreszahlen bleiben.
- Fuß jeder umgezogenen Doku: Links auf `https://cloudbrine.org/about/#legal-notice` und `#privacy`, dazu die KI-Zeile der Hauptsite wörtlich mit Link auf `https://cloudbrine.org/about/#ai`.
- Keine Releases nur für diese Änderungen. Bei cdk8s-plone ändert dieser Plan `.projenrc.ts` nicht, weil das sofort ein Release auslöst.
- Changelog-Eintrag in jedem PR, wo das Repo einen Changelog führt: `CHANGES.md` im offenen Abschnitt (fehlt er, ein neuer Abschnitt mit der nächsten Patch-Version und `(unreleased)` im Stil der Datei), in plone.observability ein towncrier-Fragment unter `news/`. cdk8s-plone und cloud-vinyl führen keinen.
- Doku-Markdown: amerikanisches Englisch, ein Satz pro Zeile, sparsam mit Gedankenstrichen.
- Gearbeitet wird nur in Worktrees: `cd sources/<repo> && git fetch origin && git worktree add ../<repo>-wt/<branch> -b <branch> origin/main`. Die Checkouts unter `sources/<repo>/` sind geteilt, teils mit fremden lokalen Änderungen, und werden nur gelesen.
- Commits, PR-Titel und PR-Texte englisch, letzte Zeile `Assisted-by: <Modellnamen>`, kein `Co-Authored-By`, keine noreply-Adresse. PR-Titel in cdk8s-plone beginnen mit `chore(docs):` (Titel-Linter).
- Interne Hostnamen, Kundennamen und Kundenkürzel stehen in keiner committeten Datei. Vor jedem Push: `git grep -n -I -i -E -f /home/jensens/ws/cdev/cloudbrine/plans/public-scan-patterns.txt` im Worktree ergibt nichts.
- Schritte mit **(Jens)** führt nur Jens aus: DNS, Merges, alles in der Org `plone`. Der Plan wartet dort.

## Review Focus

1. **Alter Link mit Unterseite und Anker** (`https://bluedynamics.github.io/<repo>/explanation/architecture.html#…`, etwa aus einem Issue oder einer Suchmaschine). Erwartet: 301 auf dieselbe Seite unter `<repo>.cloudbrine.org`. Geprüft im Livegang-Ablauf (Abschnitt L), beim Pilot als Abbruchkriterium.
2. **Diagrammseite in einem Unterordner** (`explanation/architecture.html`). Erwartet: Das Diagramm rendert aus dem selbst ausgelieferten Mermaid; GitHub Pages liefert `.mjs` mit einem JavaScript-Content-Type, die relativen Imports der Chunks lösen auf. Geprüft im Livegang-Ablauf mit `curl -I` und Headless-Chrome-DOM.
3. **Lesezeichen auf das alte Dashboard** (`…/zodb-pgjsonb/ecosystem.html`, `plone.github.io/plone.observability/ecosystem.html`). Erwartet: Weiterleitung auf `https://cloudbrine.org/status/`. Geprüft in Task 12 und 13.
4. **Zweiter Doku-Deploy bei cdk8s-plone** (`force_orphan` schreibt `gh-pages` neu). Erwartet: Die Domain bleibt gesetzt, weil die Action die Datei `CNAME` mitschreibt. Geprüft in Task 11 nach dem Deploy.
5. **Adressen in ausgeliefertem Code** (Log-Meldung in plone.pgcatalog, `NOTES.txt` von cloud-vinyl). Erwartet: Sie zeigen auf eine Seite und einen Anker, die unter der neuen Adresse existieren. Geprüft in Task 8 und 10 am lokalen Build.

---

## Rezept U: Umzug einer Doku

Gilt für alle sechs Doku-Repos. Abweichungen stehen in Tabelle A und in der Task des Repos. `<D>` ist der Doku-Ordner, `<S>` = `<D>/sources`, `<H>` der neue Host, `<repo>` der Repo-Name.

**`<S>/conf.py`**

- `html_baseurl = "https://<H>/"` (bei cdk8s-plone den vorhandenen Wert ersetzen).
- `copyright`: Inhaber durch `Klein & Partner KG` ersetzen, Jahre bleiben.
- In `html_theme_options`:
  - `"logo_target": "/"`,
  - `"show_ai_links": False`,
  - `"og_image_url": "https://<H>/_static/og-image.png"`, nur wo Tabelle A ein og-Bild nennt,
  - in `nav_links` ersetzt `{"title": "Cloudbrine", "url": "https://cloudbrine.org/"}` den ganzen Eintrag "Ecosystem" samt `children`. Die übrigen Einträge (GitHub, PyPI) bleiben.
- `mermaid_use_local = "mermaid/mermaid.esm.min.mjs"`.

**`<S>/_templates/`**

- `layout.html` löschen, wo vorhanden. Der Block `metatags`, den es überschreibt, kommt in shibuya nicht vor, die Datei wirkt nicht (die live ausgelieferten Seiten tragen keine ihrer Angaben). Die Open-Graph-Angaben entstehen danach aus `html_baseurl` und `og_image_url` im Theme.
- `partials/extra-head.html`, wo vorhanden: `href="/<repo>/llms.txt"` wird `href="/llms.txt"`.
- `partials/webfonts.html` neu, eine Kopie von `/home/jensens/ws/cdev/cloudbrine/site/sources/_templates/partials/webfonts.html`.
- `components/foot-copyright.html` neu, genau dieser Inhalt:

```html
<div class="sy-foot-copyright">
  <p>© {{ copyright|e }} ·
    <a href="https://cloudbrine.org/about/#legal-notice">Legal notice</a> ·
    <a href="https://cloudbrine.org/about/#privacy">Privacy</a></p>
  <p class="cb-ai-note">Most of the code of the packages, this site and its images were created with AI assistance and are reviewed and maintained by people.
    <a href="https://cloudbrine.org/about/#ai">Details</a></p>
</div>
```

**`<S>/_static/`**

- `fonts/inter-latin-wght-normal.woff2` und `fonts/OFL.txt`: Kopien aus `/home/jensens/ws/cdev/cloudbrine/site/sources/_static/fonts/`.
- `mermaid/`: Mermaid 11.12.1 ohne Source-Maps, aus dem npm-Paket mit geprüfter Prüfsumme:

```bash
T=$(mktemp -d)
curl -sSfL -o "$T/m.tgz" https://registry.npmjs.org/mermaid/-/mermaid-11.12.1.tgz
echo "3bd65ddefe97fb2e01d976a01d4078f8d773bfc56c6a75a9abf08b564ce0f8b2  $T/m.tgz" | sha256sum -c
tar -xzf "$T/m.tgz" -C "$T" package/LICENSE package/dist/mermaid.esm.min.mjs package/dist/chunks/mermaid.esm.min
mkdir -p <S>/_static/mermaid/chunks
cp "$T/package/LICENSE" "$T/package/dist/mermaid.esm.min.mjs" <S>/_static/mermaid/
cp -r "$T/package/dist/chunks/mermaid.esm.min" <S>/_static/mermaid/chunks/
rm <S>/_static/mermaid/chunks/mermaid.esm.min/*.map
```

  Erwartet: 73 Dateien unter `chunks/mermaid.esm.min/`, zusammen rund 2,8 MB. D3 braucht keine der Dokus, weil keine Seite `:zoom:` nutzt und `mermaid_d3_zoom` nirgends gesetzt ist (geprüft); das Prüfskript meldet es, falls sich das ändert. Warum im Repo und nicht beim Build geholt: Der Build bleibt offline reproduzierbar, und jedes Repo bleibt für sich lauffähig, wie bei der Schrift in Plan 1.
- `site.webmanifest`, wo vorhanden: `"start_url": "/<repo>/"` wird `"start_url": "/"`.

**Übrige Dateien des Repos:** jede Nennung von `https://bluedynamics.github.io/<repo>/…` (README, `CLAUDE.md`, weitere READMEs, Doku-Seiten, Code) wird `https://<H>/…` mit demselben Pfad. In `pyproject.toml` steht danach unter `[project.urls]` `Documentation = "https://<H>/"`, neu angelegt, wo es fehlt. Die Liste je Repo steht in Tabelle A. Links auf eine andere Doku werden nur umgestellt, wenn diese schon umgezogen ist (die Reihenfolge der Tasks sorgt dafür).

**Prüfen vor dem Commit**, im Worktree:

```bash
# 1. Build wie im CI (Befehl aus Tabelle A), Ausgabe nach <D>/html
# 2. Prüfskript aus dem Workspace
python3 /home/jensens/ws/cdev/cloudbrine/site/scripts/check_docs.py <D>/html --host <H> --repo <repo>
# erwartet: Exit 0, keine Ausgabe
# 3. Keine alte eigene Adresse mehr im Repo
git grep -n "bluedynamics.github.io/<repo>" -- . ':!CHANGES.md' ':!*/specs/*' ':!*/plans/*' ':!*/superpowers/*'
# erwartet: keine Treffer
# 4. Keine neuen Sphinx-Warnungen: die Zahl der Zeilen mit "WARNING" in der
#    Build-Ausgabe ist nicht größer als beim Build von origin/main (Gegenprobe)
```

Vor der Änderung läuft das Prüfskript einmal auf dem unveränderten Build und meldet mindestens: `fonts.googleapis.com`, die alte Adresse, den fehlenden Fuß und den Ecosystem-Link. So ist belegt, dass es prüft.

## Rezept N: Produktname (Stufe 2)

- `<S>/conf.py`: `project = "<Titel im Rahmen>"` und `html_title = project` (nicht bei cloud-vinyl).
- `<S>/index.md`: Die erste Überschrift wird der Produktname, direkt darunter als eigener Absatz die Paketzeile aus Tabelle B. Der Rest der Seite bleibt.
- `README.md`: direkt unter der ersten Überschrift als eigener Absatz die README-Zeile aus Tabelle B. Die Überschrift bleibt.
- `pyproject.toml`: `description` bekommt den Präfix aus Tabelle B, der Rest bleibt wörtlich.
- Wo `<D>/.vale/styles/config/vocabularies/Project/accept.txt` existiert: eine Zeile `Cloudbrine` ergänzen, falls sie fehlt.
- Prüfen: Build und Prüfskript wie in Rezept U. Die gebaute Startseite enthält `<title>Titel im Rahmen</title>` und im Kopf `<strong>Titel im Rahmen</strong>`, eine Unterseite `<title>… - Titel im Rahmen</title>`.

## Tabelle A: Repos, Hosts, Builds, Adressen

| Repo | Host `<H>` | Doku-Ordner `<D>` | Build wie CI | og-Bild | Alte eigene Adresse außerhalb von `conf.py`/Templates |
|---|---|---|---|---|---|
| zodb-json-codec | `zodb-json-codec.cloudbrine.org` | `docs` | `cd docs && make docs` | ja | `README.md` (7), `pyproject.toml` (neu) |
| zodb-pgjsonb | `zodb-pgjsonb.cloudbrine.org` | `docs` | `cd docs && make html` | ja | `README.md` (8), `CLAUDE.md`, `benchmarks/README.md`, `pyproject.toml`; Querlinks auf zodb-json-codec in `docs/sources/reference/schema.md` |
| plone-pgcatalog | `plone-pgcatalog.cloudbrine.org` | `docs` | venv mit `sphinx myst_parser sphinxcontrib.mermaid shibuya sphinx-design sphinx-copybutton`, dann `.venv/bin/sphinx-build sources html` in `docs` | ja | `README.md`, `pyproject.toml`, `src/plone/pgcatalog/startup.py` (`_DOCS_LOCALE_URL`) |
| plone-pgthumbor | `plone-pgthumbor.cloudbrine.org` | `docs` | wie plone-pgcatalog | ja | `README.md`, `pyproject.toml` (neu) |
| cloud-vinyl | `cloud-vinyl.cloudbrine.org` | `docs` | wie plone-pgcatalog, zusätzlich `sphinx-reredirects` | nein | `README.md`, `charts/cloud-vinyl/templates/NOTES.txt`, `charts/cloud-vinyl/values.yaml` (Kommentar) |
| cdk8s-plone | `cdk8s-plone.cloudbrine.org` | `documentation` | `cd documentation && make docs` | nein | `README.md` (5), `documentation/README.md` (2), `examples/volto/README.md`, `examples/blicca/README.md`, `CLAUDE.md`; Querlink auf cloud-vinyl in `documentation/sources/how-to/deploy-with-vinyl-cache.md`; Workflow (Task 11) |

## Tabelle B: Namen

| Repo | Startseite: erste Überschrift | Paketzeile unter der Überschrift | README-Zeile | Präfix der PyPI-Kurzbeschreibung |
|---|---|---|---|---|
| zodb-json-codec | `# Cloudbrine Database Codec` | ``` `zodb-json-codec` is part of [Cloudbrine](https://cloudbrine.org/). ``` | `**Cloudbrine Database Codec**, part of [Cloudbrine](https://cloudbrine.org/)` | `Cloudbrine Database Codec: ` |
| zodb-pgjsonb | `# Cloudbrine Database` | ``` `zodb-pgjsonb` is part of [Cloudbrine](https://cloudbrine.org/). ``` | `**Cloudbrine Database**, part of [Cloudbrine](https://cloudbrine.org/)` | `Cloudbrine Database: ` |
| plone-pgcatalog | `# Cloudbrine Catalog` | ``` `plone.pgcatalog` is part of [Cloudbrine](https://cloudbrine.org/). ``` | `**Cloudbrine Catalog**, part of [Cloudbrine](https://cloudbrine.org/)` | `Cloudbrine Catalog: ` |
| plone-pgthumbor | `# Cloudbrine Imagescaling` | ``` `plone.pgthumbor` and its blob loader `zodb-pgjsonb-thumborblobloader` are part of [Cloudbrine](https://cloudbrine.org/). ``` | `**Cloudbrine Imagescaling**, part of [Cloudbrine](https://cloudbrine.org/)` | `Cloudbrine Imagescaling: ` |
| cdk8s-plone | `# Cloudbrine Deployment CDK8s` | ``` `cdk8s-plone` is part of [Cloudbrine](https://cloudbrine.org/). ``` | `**Cloudbrine Deployment CDK8s**, part of [Cloudbrine](https://cloudbrine.org/)` | keiner (`.projenrc.ts` bleibt) |
| cloud-vinyl | bleibt `# cloud-vinyl` | `Part of [Cloudbrine Deployment](https://cloudbrine.org/deployment/).` | `Part of [Cloudbrine Deployment](https://cloudbrine.org/deployment/).` | keiner |
| zodb-s3blobs | – | – | `**Cloudbrine Database S3 Blobs**, part of [Cloudbrine](https://cloudbrine.org/)` | `Cloudbrine Database S3 Blobs: ` |
| zodb-convert | – | – | `**Cloudbrine Database Convert**, part of [Cloudbrine](https://cloudbrine.org/)` | `Cloudbrine Database Convert: ` |
| zodb-pgjsonb-thumborblobloader | – | – | `**Cloudbrine Imagescaling Blob Loader**, part of [Cloudbrine](https://cloudbrine.org/)` | `Cloudbrine Imagescaling Blob Loader: ` |
| plone-registryfromenviron | – | – | `**Cloudbrine Deployment Config**, part of [Cloudbrine](https://cloudbrine.org/)` | `Cloudbrine Deployment Config: ` |

## Abschnitt L: Livegang-Ablauf je Doku

`R=<repo>; H=<H>`. Der Controller führt alles aus außer dem Merge.

- [ ] **L1: DNS prüfen.** `dig +short CNAME $H @1.1.1.1` ergibt `bluedynamics.github.io.`
- [ ] **L2: Domain setzen**, unmittelbar vor dem Merge (bis zum Merge zeigt die Subdomain noch den alten Build, dessen Logo-Link ins Leere geht):

```bash
gh api -X PUT repos/bluedynamics/$R/pages -f cname=$H
until [ "$(gh api repos/bluedynamics/$R/pages --jq .https_certificate.state)" = approved ]; do sleep 30; done
gh api -X PUT repos/bluedynamics/$R/pages -F https_enforced=true
gh api repos/bluedynamics/$R/pages --jq '{cname, https_enforced, protected_domain_state}'
# erwartet: $H, true; protected_domain_state verified (über die Org-Verifizierung)
```

- [ ] **L3 (Jens): PR mergen.** Danach den Doku-Workflow auf `main` abwarten: `gh run watch -R bluedynamics/$R <run-id>`, erwartet grün.
- [ ] **L4: Live prüfen.**

```bash
curl -sI https://$H/ | head -1                                                    # HTTP/2 200
curl -sI http://$H/ | grep -i -E '^(HTTP|location)'                               # 301 nach https://$H/
curl -sI https://bluedynamics.github.io/$R/explanation/architecture.html | grep -i -E '^(HTTP|location)'
                                                                                   # 301 nach https://$H/explanation/architecture.html
curl -sI https://$H/_static/mermaid/mermaid.esm.min.mjs | grep -i '^content-type' # …javascript…
curl -s https://$H/ https://$H/explanation/architecture.html | grep -c -E 'fonts\.googleapis|fonts\.gstatic|cdn\.jsdelivr|esm\.sh'   # 0
```

  Dazu Headless-Chrome mit eigenem Profil und `--log-net-log` auf `about:blank` (Grundrauschen des Browsers), `https://$H/` und `https://$H/explanation/architecture.html`. Erwartet: Abzüglich des Grundrauschens nur Anfragen an `$H`. `--dump-dom --virtual-time-budget=10000` der Diagrammseite enthält ein `<svg` im Mermaid-Element. Nicht den geteilten DevTools-Browser benutzen.
- [ ] **L5: Notieren** im Ledger: Run-ID, Ergebnisse von L2 und L4.

---

## Tasks

### Task 1: Prüfskript für gebaute Dokus (Workspace)

**Files:**
- Create: `site/scripts/thirdparty.py`, `site/scripts/check_docs.py`, `site/tests/test_check_docs.py`
- Modify: `site/tests/helpers.py`, `site/tests/test_built_site.py` (Importe)

**Interfaces:**
- Produces: `thirdparty.external_resource_hosts(html: str, own_host: str = "cloudbrine.org") -> set[str]`, `thirdparty.unicode_ranges(value: str) -> list[tuple[int, int]]`, `thirdparty.visible_text(html: str) -> str`, `thirdparty.FLAG_FONT_URL: str`; `check_docs.check(html_dir: Path, host: str, repo: str) -> list[str]`, `check_docs.main(argv: Sequence[str] | None = None) -> int`.
- CLI: `python3 site/scripts/check_docs.py HTML_DIR --host HOST --repo REPO`, Exit 0 ohne Ausgabe, sonst Exit 1 und je Fund eine Zeile `<relativer Pfad>: <Befund>`.
- Beide Module nutzen nur die Standardbibliothek, damit das Skript mit dem System-Python in jedem Repo-Worktree läuft.

- [ ] **Step 1: Hilfsfunktionen verschieben.** `RESOURCE_TAGS`, `RESOURCE_RELS`, `URL_IN_SCRIPT`, `URL_IN_CSS`, `_ResourceCollector`, `external_resource_hosts`, `unicode_ranges`, `_TextCollector`, `visible_text` aus `site/tests/helpers.py` und `FLAG_FONT_URL` aus `site/tests/test_built_site.py` nach `site/scripts/thirdparty.py`. `external_resource_hosts` bekommt den Parameter `own_host` mit Vorgabe `"cloudbrine.org"`. `helpers.py` und `test_built_site.py` importieren die Namen von dort. Run: `site/.venv/bin/pytest site/tests -q -W error`. Expected: 203 passed.

- [ ] **Step 2: Tests für `check_docs` schreiben.** Ein Fixture schreibt eine saubere Mini-Doku nach `tmp_path`: `index.html` und `how-to/page.html` mit `<link rel="canonical" href="https://zodb-json-codec.cloudbrine.org/…">`, Kopf-Link `<a href="https://cloudbrine.org/">Cloudbrine</a>`, dem Fuß aus Rezept U, `_static/theme.css` mit einer `@font-face`-Regel für `FLAG_FONT_URL` und `unicode-range: U+1F1E6-1F1FF, U+1F3F4`. Tests:
  - `test_clean_build_has_no_findings`: `check(...) == []`.
  - `test_foreign_resource_is_reported`, parametrisiert: `<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter">` → Fund nennt `fonts.googleapis.com`; `<script type="module">import mermaid from "https://cdn.jsdelivr.net/npm/mermaid@11.12.1/dist/mermaid.esm.min.mjs";</script>` → Fund nennt `cdn.jsdelivr.net`.
  - `test_foreign_css_url_is_reported`: `url(https://example.org/x.woff2)` in einer CSS-Datei → Fund nennt `example.org`; `test_flag_font_url_in_css_is_allowed`: die Fixture allein ergibt keinen Fund.
  - `test_flag_character_on_a_page_is_reported`: `🇦🇹` im Text einer Seite → Fund nennt die Seite.
  - `test_trigger_markup_is_reported`, parametrisiert über `class="js-repo-stats"`, `<iconify-icon icon="x"></iconify-icon>`, `class="copy-page-wrapper"`.
  - `test_old_address_is_reported`, parametrisiert: `https://bluedynamics.github.io/zodb-json-codec/x.html` in einer Seite; `href="/zodb-json-codec/llms.txt"` in einer Seite; `"start_url": "/zodb-json-codec/"` in `_static/site.webmanifest`.
  - `test_other_github_io_docs_are_allowed`: `<a href="https://bluedynamics.github.io/zodb-pgjsonb/">` ergibt keinen Fund.
  - `test_canonical_is_checked`, parametrisiert: fehlendes `canonical`; `canonical` auf `https://bluedynamics.github.io/…`.
  - `test_footer_is_checked`, parametrisiert: je einer der drei Links `…#legal-notice`, `…#privacy`, `…#ai` fehlt; `class="cb-ai-note"` fehlt.
  - `test_navigation_is_checked`: ein Link auf `…/ecosystem.html` → Fund; der Link auf `https://cloudbrine.org/` fehlt → Fund.
  - `test_main_exit_codes`: saubere Fixture → `main([...]) == 0` ohne Ausgabe; mit einem Fund → `1` und der Fund auf stdout.

- [ ] **Step 3: Tests laufen lassen.** Run: `site/.venv/bin/pytest site/tests/test_check_docs.py -q`. Expected: FAIL, `check_docs` fehlt.

- [ ] **Step 4: `check_docs.py` implementieren.** Durchsucht werden alle `*.html` unter `HTML_DIR` (Ressourcen, Text, Markup, `canonical`, Fuß, Navigation), alle `*.css` (fremde URLs außer `FLAG_FONT_URL`; daraus die `unicode-range` der Flaggenschrift) und für alte Adressen zusätzlich `*.js`, `*.txt`, `*.json`, `*.webmanifest`. Alte Adresse heißt: `bluedynamics.github.io/<repo>` oder ein Pfad, der mit `/<repo>/` beginnt, in einem Attribut oder JSON-Wert (Muster `["'(]/<repo>/`).

- [ ] **Step 5: Tests laufen lassen.** Run: `site/.venv/bin/pytest site/tests -q -W error`. Expected: alle grün.

- [ ] **Step 6: Gegenprobe an einer echten Doku.** Build von `zodb-json-codec` auf `origin/main` in einem Worktree (Befehl aus Tabelle A), dann `python3 site/scripts/check_docs.py <html> --host zodb-json-codec.cloudbrine.org --repo zodb-json-codec`. Expected: Exit 1, Funde mindestens zu `fonts.googleapis.com`, alter Adresse, Fuß und Ecosystem. Den Worktree danach entfernen.

- [ ] **Step 7: Commit.** `feat(site): add a checker for built documentation sites`.

### Task 2: Datenschutzhinweis deckt die Doku-Subdomains ab (Workspace)

**Files:**
- Modify: `site/sources/about.md`, `site/tests/test_built_site.py`

- [ ] **Step 1: Test.** In `test_about_has_publisher_and_legal_sections` die Nadel `"zodb-pgjsonb.cloudbrine.org"` ergänzen. Run: `site/.venv/bin/pytest site/tests -q -k about`. Expected: FAIL. (`test_about_keeps_out_the_draft_notes_and_the_documentation_sites` sucht "Documentation sites" mit großem D und bleibt grün.)
- [ ] **Step 2: Text.** In `about.md`, Abschnitt "The short version", nach dem vorhandenen Absatz ein neuer Absatz, auf 80 Spalten umbrochen:

```
The documentation sites of the packages, such as `zodb-pgjsonb.cloudbrine.org`,
are part of this website.
```

  `Last updated:` bekommt das Datum des Commits.
- [ ] **Step 3: Tests und Build.** Run: `site/.venv/bin/pytest site/tests -q -W error`. Expected: alle grün.
- [ ] **Step 4: Commit.** `docs(site): say that the documentation sites are part of the website`.
- [ ] **Step 5: PR** aus Task 1 und 2: `feat(site): prepare for documentation subdomains`. **(Jens)** mergt ihn, bevor Task 5 beginnt.

### Task 3: DNS für die sechs Subdomains

- [ ] **Step 1 (Jens):** Bei domaindiscount24 je ein CNAME auf `bluedynamics.github.io` für `zodb-json-codec`, `zodb-pgjsonb`, `plone-pgcatalog`, `plone-pgthumbor`, `cloud-vinyl`, `cdk8s-plone`. Alle sechs auf einmal ist sicher: Die Domain ist für die Org verifiziert, nur Repos von `bluedynamics` können die Subdomains beanspruchen.
- [ ] **Step 2: Prüfen.** `for n in zodb-json-codec zodb-pgjsonb plone-pgcatalog plone-pgthumbor cloud-vinyl cdk8s-plone; do echo "$n $(dig +short CNAME $n.cloudbrine.org @1.1.1.1)"; done`. Expected: sechsmal `bluedynamics.github.io.`; `dig +short A zzz-probe.cloudbrine.org @1.1.1.1` ist leer (kein Wildcard).

### Task 4: Pilot zodb-json-codec, Umzug

Worktree `sources/zodb-json-codec-wt/docs-cloudbrine-domain`, Branch `docs/cloudbrine-domain`.

- [ ] **Step 1: Gegenprobe vor der Änderung.** Build und Prüfskript wie in Rezept U, "Prüfen". Expected: Exit 1 mit den dort genannten Funden.
- [ ] **Step 2: Rezept U anwenden**, Werte aus Tabelle A.
- [ ] **Step 3: Prüfen** wie in Rezept U. Expected: Prüfskript Exit 0, `git grep` ohne Treffer, keine neuen Warnungen.
- [ ] **Step 4: Changelog** in `CHANGES.md`, Abschnitt `1.7.1 (unreleased)`: "The documentation moved to https://zodb-json-codec.cloudbrine.org/. Old addresses redirect there. The pages no longer load fonts or scripts from other servers."
- [ ] **Step 5: Commit und PR** `docs: move the documentation to zodb-json-codec.cloudbrine.org`. Der PR-Text nennt den Livegang-Ablauf: Domain wird erst unmittelbar vor dem Merge gesetzt.

### Task 5: Pilot zodb-json-codec, Livegang und Entscheidung

- [ ] **Step 1:** Abschnitt L mit `R=zodb-json-codec`, `H=zodb-json-codec.cloudbrine.org`.
- [ ] **Step 2: Entscheidung.** Alles in L4 wie erwartet: weiter mit Task 6. Leitet die tiefe alte Adresse nicht auf denselben Pfad weiter oder rendert das Diagramm nicht: Domain zurücknehmen (`gh api -X PUT repos/bluedynamics/zodb-json-codec/pages --input - <<< '{"cname": null}'`), **(Jens)** reverted den PR, der Plan hält an, und die Frage geht an Jens (Spec, Abschnitt 4).

### Task 6: Pilot zodb-json-codec, Produktname

Worktree `sources/zodb-json-codec-wt/docs-cloudbrine-names`, Branch `docs/cloudbrine-names`, von `origin/main` nach dem Merge aus Task 5.

- [ ] **Step 1:** Rezept N mit den Werten aus Tabelle B.
- [ ] **Step 2: Prüfen** wie in Rezept N. Expected: `<title>Cloudbrine Database Codec · zodb-json-codec</title>` auf der Startseite, Prüfskript Exit 0.
- [ ] **Step 3: Changelog:** "The documentation, the README and the package description carry the product name Cloudbrine Database Codec. The package name stays `zodb-json-codec`."
- [ ] **Step 4: Commit und PR** `docs: name the product Cloudbrine Database Codec`. **(Jens)** mergt. Live: `curl -s https://zodb-json-codec.cloudbrine.org/ | grep -o '<title>[^<]*'`.

### Tasks 7 bis 11: Die übrigen fünf Dokus

Ab hier ein PR je Repo mit zwei Commits: Umzug (Rezept U), dann Produktname (Rezept N). Die Spec trennt beides, damit Stufe 2 auch ohne Umzug ausgeliefert werden kann, falls der Pilot scheitert. Nach dem Pilot entfällt dieser Grund, und ein PR je Repo halbiert die Merges (Entscheidung des Planers). Ablauf je Task: Worktree `sources/<repo>-wt/docs-cloudbrine-domain`, Gegenprobe, Rezept U, Prüfen, Commit, Rezept N, Prüfen, Commit, Changelog (beide Sätze aus Task 4 und 6 mit Host und Produktname des Repos), PR `docs: move the documentation to <H> and name the product <Produktname>`, dann Abschnitt L.

### Task 7: zodb-pgjsonb

- [ ] **Step 1:** Ablauf wie oben. Das Dashboard bleibt in diesem PR stehen, der Ecosystem-Eintrag in `nav_links` wird trotzdem ersetzt.
- [ ] **Step 2:** Die beiden Links auf die Doku von zodb-json-codec in `docs/sources/reference/schema.md` zeigen auf `https://zodb-json-codec.cloudbrine.org/` mit demselben Pfad.
- [ ] **Step 3:** Zusätzlich zum Build läuft die Prosa-Prüfung wie im CI: `cd docs && bash check-prose.sh $(find sources -name '*.md' -not -path '*/specs/*' -not -name changelog.md)`. Expected: sauber.
- [ ] **Step 4:** Changelog unter `## unreleased`, Unterabschnitt `### Documentation`.

### Task 8: plone-pgcatalog

- [ ] **Step 1:** Ablauf wie oben.
- [ ] **Step 2:** `_DOCS_LOCALE_URL` in `src/plone/pgcatalog/startup.py` zeigt auf `https://plone-pgcatalog.cloudbrine.org/how-to/deploy-production.html#database-locale`. Prüfen: `grep -c 'id="database-locale"' docs/html/how-to/deploy-production.html` ergibt mindestens 1. Die Testsuite des Pakets muss dafür nicht laufen, kein Test liest die Adresse (geprüft mit `git grep -n "how-to/" -- tests`).
- [ ] **Step 3:** Changelog: neuer Abschnitt `## 1.0.1 (unreleased)` über `1.0.0`, mit einer Zeile auch zur geänderten Adresse in der Log-Meldung.

### Task 9: plone-pgthumbor

- [ ] **Step 1:** Ablauf wie oben. Die Paketzeile nennt beide Pakete (Tabelle B), die zwei Paar GitHub- und PyPI-Einträge in `nav_links` bleiben.
- [ ] **Step 2:** Changelog im Abschnitt `0.7.3 (unreleased)`.

### Task 10: cloud-vinyl

- [ ] **Step 1:** Ablauf wie oben mit diesen Abweichungen: kein og-Bild, `project` und Titel bleiben `cloud-vinyl`, Rezept N besteht nur aus der Zeile aus Tabelle B in `docs/sources/index.md` und `README.md` und dem Eintrag `Cloudbrine` in `accept.txt`. Kein Changelog.
- [ ] **Step 2:** `charts/cloud-vinyl/templates/NOTES.txt` und der Kommentar in `charts/cloud-vinyl/values.yaml` zeigen auf `https://cloud-vinyl.cloudbrine.org/how-to/argocd-health.html`. Die Chart-Version bleibt. Prüfen: `helm lint charts/cloud-vinyl/` sauber, und `docs/html/how-to/argocd-health.html` existiert.
- [ ] **Step 3:** Vale wie im CI (Version aus `.github/workflows/ci.yml`, Aufruf aus dem `Makefile`). Expected: keine Fehler.

### Task 11: cdk8s-plone

- [ ] **Step 1:** Ablauf wie oben mit diesen Abweichungen: kein og-Bild, kein `pyproject.toml`, keine PyPI-Kurzbeschreibung, kein Changelog, PR-Titel `chore(docs): move the documentation to cdk8s-plone.cloudbrine.org and name the product Cloudbrine Deployment CDK8s`.
- [ ] **Step 2:** `.github/workflows/documentation.yml`: im Schritt `peaceiris/actions-gh-pages@v4` unter `with:` die Zeile `cname: cdk8s-plone.cloudbrine.org`. Ohne sie löscht jeder Deploy mit `force_orphan` die Domain wieder.
- [ ] **Step 3:** Der Link auf die cloud-vinyl-Doku in `documentation/sources/how-to/deploy-with-vinyl-cache.md` zeigt auf `https://cloud-vinyl.cloudbrine.org/` mit demselben Pfad.
- [ ] **Step 4:** Nach L4 zusätzlich: `gh api 'repos/bluedynamics/cdk8s-plone/contents/CNAME?ref=gh-pages' --jq .content | base64 -d` ergibt `cdk8s-plone.cloudbrine.org`. Den Doku-Workflow danach einmal per `gh workflow run Docs -R bluedynamics/cdk8s-plone` anstoßen und die Prüfung wiederholen. Expected: Domain und Datei bleiben.

### Task 12: Dashboard-Rückbau in zodb-pgjsonb

Worktree `sources/zodb-pgjsonb-wt/docs-drop-dashboard`, Branch `docs/drop-dashboard`, nach Task 7.

**Files:**
- Delete: `docs/sources/ecosystem.md`, `docs/sources/_ext/ecosystem_dashboard.py`, `docs/sources/_static/dashboard.js`, `docs/sources/_static/dashboard.css`
- Create: `docs/sources/_redirects/ecosystem.html`
- Modify: `docs/sources/conf.py`, `docs/sources/index.md`, `CHANGES.md`

- [ ] **Step 1:** Dateien löschen; in `conf.py` die Erweiterung `ecosystem_dashboard` streichen, ebenso `sys.path.insert` für `_ext` und die dann ungenutzten Importe, falls `_ext` leer ist; `html_extra_path = ["llms.txt", "_redirects"]`; in `index.md` den Eintrag `ecosystem` aus der toctree.
- [ ] **Step 2:** `docs/sources/_redirects/ecosystem.html`, genau so:

```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Moved to cloudbrine.org</title>
<link rel="canonical" href="https://cloudbrine.org/status/">
<meta http-equiv="refresh" content="0; url=https://cloudbrine.org/status/">
</head>
<body>
<p>The package overview moved to <a href="https://cloudbrine.org/status/">cloudbrine.org/status/</a>.</p>
</body>
</html>
```

- [ ] **Step 3: Prüfen.** Build ohne neue Warnungen, Prüfskript Exit 0, `docs/html/ecosystem.html` ist die Datei aus Step 2, `grep -rl "eco-card\|dashboard.js" docs/html` ist leer, Prosa-Prüfung wie in Task 7.
- [ ] **Step 4:** Changelog unter `### Documentation`. Commit und PR `docs: replace the ecosystem dashboard with cloudbrine.org/status`. **(Jens)** mergt.
- [ ] **Step 5: Live.** `curl -sL -o /dev/null -w '%{url_effective}\n' https://bluedynamics.github.io/zodb-pgjsonb/ecosystem.html` landet auf `https://zodb-pgjsonb.cloudbrine.org/ecosystem.html`, die Seite enthält den Refresh auf `https://cloudbrine.org/status/`.

### Task 13: Dashboard-Rückbau in plone.observability (Org `plone`)

Worktree `sources/plone.observability-wt/docs-drop-dashboard`, nach Task 7. Die Doku bleibt unter `plone.github.io/plone.observability/`, Titel, Schrift und alles andere dort bleiben.

- [ ] **Step 1:** Wie Task 12, Steps 1 bis 3, im Pfad `docs/sources/`. Dazu in `nav_links` der Eintrag "Ecosystem" ersetzt durch `{"title": "Cloudbrine", "url": "https://cloudbrine.org/"}`, und der Link auf zodb-pgjsonb in `docs/sources/how-to/enable-opentelemetry-tracing.md` zeigt auf `https://zodb-pgjsonb.cloudbrine.org/`. Das Prüfskript läuft hier nicht (fremder Host, eigene Schrift-Einbindung), stattdessen Build mit `-W --keep-going` und die Prosa-Prüfung wie im CI des Repos.
- [ ] **Step 2:** towncrier-Fragment `news/+cloudbrine.documentation.md`: "The ecosystem dashboard moved to https://cloudbrine.org/status/. The old page redirects there, and the navigation links to cloudbrine.org."
- [ ] **Step 3:** Commit, Branch pushen, den PR-Text als Datei ablegen. **(Jens)** öffnet den PR in der Org `plone` und mergt ihn.
- [ ] **Step 4: Live** wie Task 12, Step 5, mit `https://plone.github.io/plone.observability/ecosystem.html`.

### Task 14: Die vier Pakete ohne Doku-Site

Ein PR je Repo, gleiche Form, nach Task 9 (wegen des Links auf die pgthumbor-Doku). Worktree je `sources/<repo>-wt/docs-cloudbrine-name`.

- [ ] **Step 1:** Je Repo: README-Zeile und PyPI-Präfix aus Tabelle B, Changelog-Eintrag "The README and the package description carry the product name <Produktname>. The package name stays `<Paket>`." In `zodb-convert` steht die README-Zeile direkt unter der Überschrift, vor dem Bild.
- [ ] **Step 2:** zodb-pgjsonb-thumborblobloader zusätzlich: der Link auf die pgthumbor-Doku in `README.md` zeigt auf `https://plone-pgthumbor.cloudbrine.org/`.
- [ ] **Step 3: Prüfen** je Repo: `python3 -c "import tomllib; print(tomllib.load(open('pyproject.toml','rb'))['project']['description'])"` beginnt mit dem Präfix, und `uv build --sdist -o "$(mktemp -d)"` läuft durch (kein Code ändert sich, der Build fängt ein kaputtes `pyproject.toml`).
- [ ] **Step 4:** PRs `docs: add the product name <Produktname>`. **(Jens)** mergt.

### Task 15: Hauptsite verlinkt die neuen Adressen (Workspace)

Worktree `sources/cloudbrine-wt/docs-subdomain-links`, nach Task 11.

**Files:**
- Modify: `site/sources/_data/packages.yaml`, `site/sources/database.md`, `site/sources/catalog.md`, `site/sources/imagescaling.md`, `site/sources/deployment.md`, `site/CLAIMS.md`, `site/scripts/fetch_status.py`, `site/tests/test_fetch_status.py`
- Create: `site/scripts/check_links.py`, `site/tests/test_check_links.py`

- [ ] **Step 1: Adressen.** Für jedes der sechs Repos in den genannten Dateien `https://bluedynamics.github.io/<repo>/` durch `https://<repo>.cloudbrine.org/` ersetzen, Pfad bleibt. Danach `git grep -n "bluedynamics.github.io" -- site` ohne Treffer. Run: `site/.venv/bin/pytest site/tests -q -W error`. Expected: alle grün.
- [ ] **Step 2: Linkprüfung als Skript.** Interfaces: `check_links.targets(html_dir: Path, own_host: str = "cloudbrine.org") -> set[str]` (alle externen `http(s)`-Ziele aus `<a href>`, ohne Anker), `check_links.check(urls: Iterable[str], http: Callable[[str], int]) -> list[tuple[str, int]]` (nur die Fehlschläge), `main(argv) -> int`. Verhalten: GET mit Folgen von Weiterleitungen, User-Agent `cloudbrine-linkcheck`, bei 429 eine Wiederholung nach `Retry-After` (höchstens 60 s). Tests mit einer falschen `http`-Funktion: `test_targets_skip_own_host_and_anchors`, `test_failures_are_reported`, `test_429_is_retried_once`, `test_main_exit_codes`.
- [ ] **Step 3: `--strict` erkennt den Ausfall einer Quelle.** Tests in `test_fetch_status.py`: `test_strict_fails_when_pypi_returns_nothing` (alle PyPI-Abrufe `None`, GitHub-Releases liefern) → `main(["--strict", …]) == 1` mit der Meldung `no version from PyPI (--strict)`; `test_strict_fails_when_releases_return_nothing` entsprechend mit `no version from GitHub releases (--strict)`; `test_strict_passes_when_one_package_is_missing` → `0`. Danach in `main` je Quelle zählen (Pakete mit `pypi` gegen Pakete ohne) und `1` liefern, wenn eine Quelle mit mindestens einem Paket keine Version brachte. Die Hilfe von `--strict` nennt das.
- [ ] **Step 4: Prüfen.** Build der Site wie in `README.md`, dann `python3 site/scripts/check_links.py site/html`. Expected: Exit 0.
- [ ] **Step 5:** Commits je Step, PR `feat(site): link the documentation on its subdomains`. **(Jens)** mergt. Danach live: `curl -s https://cloudbrine.org/database/ | grep -c 'zodb-pgjsonb.cloudbrine.org'` mindestens 1.

### Task 16: Die Site-Erweiterung aufteilen (Workspace)

Worktree `sources/cloudbrine-wt/split-site-extension`, nach Task 15. Reines Umordnen, kein Verhalten ändert sich.

- [ ] **Step 1:** `site/sources/_ext/cloudbrine.py` (563 Zeilen) wird zu drei Modulen im selben Ordner: `cloudbrine_data.py` (`DataError`, `Package`, `Family`, Laden und Prüfen von `packages.yaml` und `status.json`, `all_packages`, `display_name`, `paired_name`), `cloudbrine_render.py` (alle `render_*` und ihre Hilfsfunktionen, `site_root`) und `cloudbrine.py` (Direktiven, `check_data`, `setup`). `cloudbrine.py` importiert die öffentlichen Namen der beiden anderen erneut, damit `from cloudbrine import …` in Tests und in `fetch_status.py` unverändert funktioniert.
- [ ] **Step 2:** Run: `site/.venv/bin/pytest site/tests -q -W error`, dann der Build wie in `README.md`. Expected: alle Tests grün ohne Teständerung, Build ohne Warnung, `diff -r` der gebauten HTML-Dateien gegen den Build von `main` zeigt keinen Unterschied außer im Zeitstempel der Statustafel.
- [ ] **Step 3:** Commit und PR `refactor(site): split the site extension into data, rendering and directives`. **(Jens)** mergt.

---

## Nicht in diesem Plan

- Produktnamen im Fließtext der Dokus und READMEs (Spec Schritt 7): Plan 3. Dort auch die Beschreibung des Bildpfads in der pgthumbor-Doku, die den 302-Redirect noch als Hauptweg darstellt.
- Die Paketbeschreibung in `.projenrc.ts` von cdk8s-plone: fährt mit der nächsten Änderung mit, die ohnehin ein Release auslöst.
- Ob die Statustafel cdk8s-plone weiter über PyPI führt oder über npm: offene Frage an Jens.
- Doku-Workflows, die schon in Pull Requests bauen (heute nur zodb-pgjsonb und plone.observability), eigene 404-Seiten, `robots.txt`, Sitemaps, Dependabot für die festgepinnten Site-Abhängigkeiten.
- Die Schrift-Einbindung der Doku von plone.observability (Org `plone`, Host `plone.github.io`) und jede Änderung an cookiecutter-zope-instance.
