# cloudbrine.org: Workspace öffnen und Hauptsite live (Implementation Plan)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Das Workspace-Repo `bluedynamics/cloudbrine` wird öffentlich und liefert unter `https://cloudbrine.org` die Hauptsite mit Einstieg, vier Familienseiten, Status, Get started und About aus.

**Architecture:** Die Site ist ein Sphinx-Projekt unter `site/` (MyST, Theme shibuya, Builder `dirhtml`). Eine Datei `packages.yaml` beschreibt Familien und Pakete, eine eigene Sphinx-Erweiterung rendert daraus Familienkarten, Paketlisten und die Statustafel. Ein Skript holt Versionen und Zähler zur Build-Zeit und legt sie als `status.json` ab, GitHub Actions baut und deployt nach GitHub Pages.

**Tech Stack:** Sphinx, myst-parser, shibuya, sphinx-design, sphinx-copybutton, PyYAML, pytest, ImageMagick, GitHub Actions, GitHub Pages.

**Spec:** `docs/superpowers/specs/2026-12-13-cloudbrine-org-site-and-rebranding-design.md`, dazu `2026-12-13-cloudbrine-org-legal-texts-draft.md` und `2026-12-13-cloudbrine-org-landing-mockup.png` im selben Ordner. Dieser Plan setzt die Schritte 1 und 2 aus dem Abschnitt "Reihenfolge" um. Die Schritte 3 bis 7 (Doku-Umzug, Dashboard-Rückbau, Fließtext) bekommen eigene Pläne.

## Global Constraints

- Alle Inhalte der Site sind englisch.
- Herausgeber ist ausschließlich "Klein & Partner KG". Der Text "BlueDynamics" kommt im sichtbaren Text der Site nicht vor, nur klein geschrieben in Adressen von Repos.
- Die Site lädt beim Aufruf nichts von fremden Servern: keine Schriften, keine Skripte, keine Bilder, kein Mermaid, keine Flaggen-Emoji. Die Theme-Option `github_url` und Iconify-Icons sind tabu, weil das Skript des Themes dafür `api.github.com` und `api.iconify.design` aufruft. `show_ai_links` bleibt `False`. Die Schrift Inter liefert die Site selbst aus (Jens), eine Datei im Repo statt Google Fonts.
- Ein Produktname steht immer zusammen mit dem Paketnamen: im Fließtext als `Cloudbrine Database Codec (zodb-json-codec)`, in Karten und Tabellen als Rollenwort neben dem Paketnamen in Code-Schrift. cloud-vinyl heißt überall `cloud-vinyl` und steht in der Familie Deployment unter der Rolle `Cache`.
- Jede Aussage über Fähigkeiten muss sich an der Doku eines Pakets oder an einem Setup belegen lassen. `setups/production-like` darf nicht als ganzer Stack beschrieben werden.
- Dieser Plan und alles andere unter `docs/` wird öffentlich. Interne Hostnamen, Kundennamen und Kundenkürzel stehen deshalb nur in `plans/public-scan-patterns.txt` (privat, eine Zeile je Muster) und in keiner Datei, die committet wird.
- Gearbeitet wird nur in Worktrees unter `sources/cloudbrine-wt/<name>`, nie im Haupt-Checkout.
- Commit-Messages, PR-Titel und PR-Texte sind englisch und enden mit `Assisted-by: <Modellname>`. Kein `Co-Authored-By`, keine noreply-Adresse.
- Die Git-History wird nicht umgeschrieben.
- Build-Befehl der Site: `sphinx-build -W --keep-going -b dirhtml site/sources site/html`.
- Action-Versionen wie in `sources/zodb-pgjsonb/.github/workflows/docs.yaml`: `actions/checkout@v6`, `actions/setup-python@v6` mit Python 3.13, `astral-sh/setup-uv@v7`, `actions/upload-pages-artifact@v4`, `actions/deploy-pages@v5`.
- Schritte mit **(Jens)** führt nur Jens aus. Der Plan wartet dort.

## Review Focus

1. **Statusabruf scheitert ganz oder teilweise** (PyPI oder GitHub nicht erreichbar, Rate-Limit, kein Token, ein Repo nicht lesbar). Erwartet: Der Build läuft durch, fehlende Werte erscheinen als `n/a`, und ein geplanter Lauf ersetzt eine gute Tafel nicht durch eine leere. Tests in Task 4.
2. **Ein Eintrag in `packages.yaml` ist fehlerhaft oder unvollständig** (Repo fehlt, Name doppelt, zwei Hauptpakete in einer Familie). Erwartet: Der Build bricht mit einer Meldung ab, die den Eintrag nennt. Test in Task 2.
3. **Werte mit HTML-Sonderzeichen** (`&` in "Klein & Partner", `<` in einer Beschreibung). Erwartet: Sie erscheinen maskiert. Test in Task 3.
4. **Ein Theme-Update oder eine neue Seite bringt wieder eine Anfrage an Dritte mit.** Erwartet: Die Tests prüfen jede gebaute HTML- und CSS-Datei und das Markup, das die Abrufe des Theme-Skripts auslöst, nicht nur bekannte Seiten. Tests in Task 5.
5. **Lokaler Build ohne `status.json`** (frischer Klon, offline). Erwartet: Der Build läuft durch und zeigt `n/a`. Test in Task 3.

## File Structure

```
.gitignore                         geändert
CLAUDE.md                          geändert
sources.ini                        geändert
README.md                          neu
LICENSE                            neu (MIT)
artwork/README.md                  neu (CC BY-SA 4.0, mit ChatGPT erzeugt)
artwork/cloudbrine.png             neu getrackt (Hero-Original)
artwork/cloudbrine-icon.png        neu getrackt (Signet-Original)
docs/ecosystem.md                  gelöscht
docs/blka-naming-proposal.md       gelöscht
.github/workflows/site.yaml        neu
site/requirements.txt              Abhängigkeiten für Build und Tests
site/check-prose.sh                Kopie aus sources/zodb-pgjsonb/docs/
site/CLAIMS.md                     jede Fähigkeitsaussage mit Beleg
site/scripts/fetch_status.py       holt Versionen und Zähler zur Build-Zeit
site/tests/conftest.py             sys.path, Fixture für die gebaute Site
site/tests/helpers.py              Pfade, geladene Daten, HTML-Hilfsfunktionen für die Tests
site/tests/test_packages_data.py
site/tests/test_render.py
site/tests/test_fetch_status.py
site/tests/test_built_site.py
site/sources/conf.py
site/sources/index.md              Einstieg
site/sources/database.md  catalog.md  imagescaling.md  deployment.md
site/sources/status.md  get-started.md  about.md
site/sources/_data/packages.yaml   einzige Paketliste
site/sources/_data/status.json     erzeugt, nicht getrackt
site/sources/_ext/cloudbrine.py    Daten laden, Namen bilden, HTML rendern, Direktiven
site/sources/_static/cloudbrine.css  hero.webp  logo.png  favicon.ico  apple-touch-icon.png  og-image.jpg
site/sources/_static/fonts/inter-latin-wght-normal.woff2  OFL.txt   Schrift Inter mit ihrer Lizenz
site/sources/_templates/partials/webfonts.html          bindet Inter aus _static ein statt von Google Fonts
site/sources/_templates/components/foot-copyright.html   Fuß mit Herausgeber, KI-Hinweis, Rechtslinks
site/sources/_templates/partials/extra-head.html        bindet das Apple-Touch-Icon ein
```

---

## Teil A: Workspace vorbereiten (PR "chore: prepare workspace for going public")

### Task 1: Aufräumen, Lizenz, README

**Voraussetzung (Jens):** Okay, dass der noch nicht committete Abschnitt "Attribution" aus `CLAUDE.md` im Haupt-Checkout in diesen PR wandert.

**Files:**
- Modify: `.gitignore`, `CLAUDE.md`, `sources.ini`
- Delete: `docs/ecosystem.md`, `docs/blka-naming-proposal.md`
- Create: `README.md`, `LICENSE`, `artwork/README.md`
- Add: `artwork/cloudbrine.png`, `artwork/cloudbrine-icon.png`, die drei Dateien `docs/superpowers/specs/2026-12-13-cloudbrine-org-*`, dieser Plan

**Interfaces:**
- Produces: `artwork/cloudbrine.png` (1536 x 1024, RGBA) und `artwork/cloudbrine-icon.png` (1254 x 1254, RGBA) für Task 5. `LICENSE` und `artwork/README.md` für die Lizenztabelle in Task 8.

- [ ] **Step 1: Haupt-Checkout aktualisieren und Worktree anlegen**

```bash
cd /home/jensens/ws/cdev/cloudbrine
git status --short            # erwartet: " M CLAUDE.md" plus unversionierte Dateien, sonst nichts
git pull --ff-only            # main liegt 2 Commits hinter origin/main, sie berühren CLAUDE.md nicht
git worktree add sources/cloudbrine-wt/prepare-public -b chore/prepare-public
```

- [ ] **Step 2: Unversionierte Dateien in den Worktree kopieren**

```bash
W=sources/cloudbrine-wt/prepare-public
mkdir -p $W/artwork $W/docs/superpowers/specs $W/docs/superpowers/plans
cp docs/superpowers/specs/2026-12-13-cloudbrine-org-* $W/docs/superpowers/specs/
cp docs/superpowers/plans/2026-12-13-cloudbrine-org-workspace-and-main-site.md $W/docs/superpowers/plans/
cp artwork/cloudbrine.png artwork/cloudbrine-icon.png $W/artwork/
cp CLAUDE.md $W/CLAUDE.md     # übernimmt den Abschnitt "Attribution"
```

Ab hier ist die Kopie im Worktree maßgeblich. Die Originale im Haupt-Checkout bleiben bis Step 9 unverändert liegen. Die beiden anderen Bilder in `artwork/` (`paint-a-pickle-jar.png`, `read-a-catalog.png`) gehören nicht zu diesem Plan und bleiben unversioniert.

- [ ] **Step 3: `.gitignore` ergänzen**

Diese Zeilen anhängen: `/plans/` (mit führendem Schrägstrich, sonst wäre auch `docs/superpowers/plans/` ignoriert), `.superpowers/`, `site/html/`, `site/linkcheck/`, `site/.venv/`, `site/sources/_data/status.json`, `__pycache__/`, `.pytest_cache/`.

- [ ] **Step 4: `CLAUDE.md` bereinigen**

Im Abschnitt "Docker" lautet der Text danach: "Use the local `default` Docker context. Do not use a remote Docker context." Der Abschnitt "Attribution" aus Step 2 bleibt unverändert.

- [ ] **Step 5: `sources.ini` auf HTTPS umstellen**

In jeder der zwölf Repo-Sektionen wird `url = git@github.com:<org>/<repo>.git` zu zwei Zeilen: `url = https://github.com/<org>/<repo>.git` und `pushurl = git@github.com:<org>/<repo>.git`. mxdev unterstützt `pushurl`. `bootstrap-sources.sh` hier nicht ausführen, es würde in die gemeinsamen Checkouts greifen.

- [ ] **Step 6: Dateien löschen und anlegen**

- `git rm docs/ecosystem.md docs/blka-naming-proposal.md`
- `LICENSE`: MIT-Lizenztext mit `Copyright (c) 2026 Klein & Partner KG`.
- `artwork/README.md`: Die Bilder in diesem Ordner sind mit ChatGPT erzeugt und stehen unter CC BY-SA 4.0 (`https://creativecommons.org/licenses/by-sa/4.0/`). Sie fallen nicht unter die MIT-Lizenz des Repos.
- `README.md` (englisch) mit diesen Abschnitten: was Cloudbrine ist (die drei Kernideen aus der Spec in je einem Satz), Link auf `https://cloudbrine.org`, Tabelle der vier Familien mit Produktname, Paketname und Repo-Link (Werte aus der Spec, Abschnitt "Zuordnung"), Workspace-Bootstrap mit `./bootstrap-sources.sh`, die Setups `devall` und `production-like` mit dem, was sie wirklich starten (aus den READMEs der Setups), Verweis auf `CLAUDE.md` für die Arbeitsregeln, Lizenz (MIT, Bilder CC BY-SA 4.0).

- [ ] **Step 7: Prüfen**

```bash
cd sources/cloudbrine-wt/prepare-public
P=/home/jensens/ws/cdev/cloudbrine/plans/public-scan-patterns.txt
git add -A
git grep --cached -n -I -i -E -f "$P"               # erwartet: keine Treffer (-I: Binärdateien auslassen)
git grep --cached -n -E '192\.168\.'                # erwartet: keine Treffer
grep -c '^url = git@' sources.ini                   # erwartet: 0
grep -c '^url = https://github.com/' sources.ini    # erwartet: 12
grep -c '^pushurl = git@github.com:' sources.ini    # erwartet: 12
test ! -e docs/ecosystem.md && test ! -e docs/blka-naming-proposal.md && echo gone
head -1 LICENSE                                     # erwartet: MIT License
git status --short | grep -c '^.. plans/'           # erwartet: 0 (der private Ordner ist nicht dabei)
```

- [ ] **Step 8: Commit, Push, PR**

```bash
git commit -m "chore: prepare workspace for going public" -m "Assisted-by: <Modellname>"
git push -u origin chore/prepare-public
gh pr create --title "chore: prepare workspace for going public" --body-file <Datei mit englischem PR-Text>
```

- [ ] **Step 9 (Jens): PR prüfen und mergen, danach Haupt-Checkout nachziehen**

```bash
cd /home/jensens/ws/cdev/cloudbrine
W=sources/cloudbrine-wt/prepare-public
for f in docs/superpowers/specs/2026-12-13-cloudbrine-org-* docs/superpowers/plans/2026-12-13-cloudbrine-org-workspace-and-main-site.md artwork/cloudbrine.png artwork/cloudbrine-icon.png; do cmp -s "$f" "$W/$f" && rm "$f" || echo "DIFFERS: $f"; done
git fetch origin && git diff origin/main -- CLAUDE.md
```

Erwartet: keine Zeile `DIFFERS`, und der Diff zeigt nur die beiden Zeilen des Docker-Abschnitts. Zeigt er mehr, hat sich `CLAUDE.md` seit Step 2 geändert: dann stoppen und Jens fragen. Sonst:

```bash
git checkout -- CLAUDE.md
git pull --ff-only
git worktree remove sources/cloudbrine-wt/prepare-public
```

---

## Teil B: Hauptsite bauen (PR "feat: cloudbrine.org main site")

Worktree für alle Tasks dieses Teils, nach dem Merge von Teil A:

```bash
cd /home/jensens/ws/cdev/cloudbrine
git worktree add sources/cloudbrine-wt/main-site -b feat/main-site
cd sources/cloudbrine-wt/main-site
uv venv site/.venv && uv pip install --python site/.venv -r site/requirements.txt   # nach Task 2, Step 1
```

Alle Befehle dieses Teils laufen aus der Wurzel dieses Worktrees. Tests: `site/.venv/bin/pytest site/tests -v`.

### Task 2: Paketliste und Namen

**Files:**
- Create: `site/requirements.txt`, `site/sources/_data/packages.yaml`, `site/sources/_ext/cloudbrine.py`, `site/tests/conftest.py`, `site/tests/helpers.py`
- Modify: `.gitignore` (`sources/` wird `/sources/`, sonst ist auch `site/sources/` ignoriert)
- Test: `site/tests/test_packages_data.py`

**Interfaces:**
- Produces (in `cloudbrine.py`):

```python
class DataError(ValueError): ...

@dataclass(frozen=True)
class Package:
    name: str                      # Anzeigename des Pakets, z. B. "plone.pgcatalog"
    repo: str                      # "org/repo"
    license: str
    summary: str
    role: str | None = None        # Rollenwort, None beim Hauptpaket
    own_name: bool = False         # True nur bei cloud-vinyl
    pypi: str | None = None
    docs: str | None = None
    docs_in: tuple[tuple[str, str], ...] = ()   # (Titel, URL) in Schwester-Dokus

@dataclass(frozen=True)
class Family:
    id: str
    name: str
    tagline: str
    packages: tuple[Package, ...]
    works_with: tuple[Package, ...] = ()

def load_families(path: Path) -> tuple[Family, ...]: ...
def all_packages(families: Sequence[Family]) -> tuple[Package, ...]: ...   # je Familie erst packages, dann works_with
def display_name(family: Family, package: Package) -> str: ...
def paired_name(family: Family, package: Package) -> str: ...
```

- Produces (in `helpers.py`): `REPO = Path(__file__).resolve().parents[2]`, `DATA = REPO / "site/sources/_data/packages.yaml"`.

- [ ] **Step 1: `site/requirements.txt` anlegen**

```
sphinx
myst-parser
shibuya
sphinx-design
sphinx-copybutton
pyyaml
pytest
```

`site/tests/conftest.py` setzt `site/sources/_ext` und `site/scripts` auf `sys.path`.

- [ ] **Step 2: `packages.yaml` anlegen**

Die Beschreibungen folgen den Paket-Metadaten der Repos. Alle PyPI-Namen und Doku-Adressen sind am 2026-12-13 geprüft.

```yaml
families:
  - id: database
    name: Cloudbrine Database
    tagline: ZODB on PostgreSQL, with object state stored as queryable JSONB.
    packages:
      - name: zodb-pgjsonb
        repo: bluedynamics/zodb-pgjsonb
        pypi: zodb-pgjsonb
        docs: https://bluedynamics.github.io/zodb-pgjsonb/
        license: ZPL-2.1
        summary: ZODB storage adapter using PostgreSQL JSONB
      - name: zodb-json-codec
        role: Codec
        repo: bluedynamics/zodb-json-codec
        pypi: zodb-json-codec
        docs: https://bluedynamics.github.io/zodb-json-codec/
        license: MIT
        summary: Fast pickle to JSON transcoder for ZODB, implemented in Rust
      - name: zodb-s3blobs
        role: S3 Blobs
        repo: bluedynamics/zodb-s3blobs
        pypi: zodb-s3blobs
        license: ZPL-2.1
        summary: Store ZODB blobs in S3-compatible object storage
        docs_in:
          - title: Configure S3 blobs
            url: https://bluedynamics.github.io/zodb-pgjsonb/how-to/configure-s3-blobs.html
      - name: zodb-convert
        role: Convert
        repo: bluedynamics/zodb-convert
        pypi: zodb-convert
        license: ZPL-2.1
        summary: Generic ZODB storage conversion tool
        docs_in:
          - title: Migrate with zodb-convert
            url: https://bluedynamics.github.io/zodb-pgjsonb/how-to/migrate-with-zodbconvert.html
  - id: catalog
    name: Cloudbrine Catalog
    tagline: The Plone catalog in PostgreSQL.
    packages:
      - name: plone.pgcatalog
        repo: bluedynamics/plone-pgcatalog
        pypi: plone.pgcatalog
        docs: https://bluedynamics.github.io/plone-pgcatalog/
        license: GPL-2.0-only
        summary: PostgreSQL-backed catalog for Plone
  - id: imagescaling
    name: Cloudbrine Imagescaling
    tagline: Thumbor scales images on demand.
    packages:
      - name: plone.pgthumbor
        repo: bluedynamics/plone-pgthumbor
        pypi: plone.pgthumbor
        docs: https://bluedynamics.github.io/plone-pgthumbor/
        license: GPL-2.0-only
        summary: Thumbor image scaling for Plone
      - name: zodb-pgjsonb-thumborblobloader
        role: Blob Loader
        repo: bluedynamics/zodb-pgjsonb-thumborblobloader
        pypi: zodb-pgjsonb-thumborblobloader
        license: ZPL-2.1
        summary: Thumbor image loader reading blobs from zodb-pgjsonb
        docs_in:
          - title: Install plone.pgthumbor
            url: https://bluedynamics.github.io/plone-pgthumbor/how-to/install.html
  - id: deployment
    name: Cloudbrine Deployment
    tagline: Tools for running Plone in containers and on Kubernetes.
    packages:
      - name: cdk8s-plone
        role: CDK8s
        repo: bluedynamics/cdk8s-plone
        pypi: cdk8s-plone
        docs: https://bluedynamics.github.io/cdk8s-plone/
        license: Apache-2.0
        summary: Plone backend and frontend for Kubernetes with cdk8s
      - name: cloud-vinyl
        role: Cache
        own_name: true
        repo: bluedynamics/cloud-vinyl
        docs: https://bluedynamics.github.io/cloud-vinyl/
        license: Apache-2.0
        summary: Kubernetes operator for Vinyl Cache clusters
      - name: plone.registryfromenviron
        role: Config
        repo: bluedynamics/plone-registryfromenviron
        pypi: plone.registryfromenviron
        license: GPL-2.0-only
        summary: Override plone.registry values from environment variables
    works_with:
      - name: plone.observability
        repo: plone/plone.observability
        pypi: plone.observability
        docs: https://plone.github.io/plone.observability/
        license: GPL-2.0-only
        summary: Kubernetes-style health probes and metrics for Plone
      - name: cookiecutter-zope-instance
        repo: plone/cookiecutter-zope-instance
        docs: https://plone.github.io/cookiecutter-zope-instance/
        license: BSD-3-Clause
        summary: Cookiecutter template for the configuration of a Zope 5 WSGI instance
```

- [ ] **Step 3: Failing tests schreiben**

```python
def by_name(families):
    return {p.name: (f, p) for f in families for p in f.packages}

def test_real_data_shape():
    families = load_families(DATA)
    assert [f.id for f in families] == ["database", "catalog", "imagescaling", "deployment"]
    assert sum(len(f.packages) for f in families) == 10
    assert [p.name for p in families[3].works_with] == ["plone.observability", "cookiecutter-zope-instance"]
    assert len(all_packages(families)) == 12
    assert all_packages(families)[0].name == "zodb-pgjsonb"

def test_names_follow_the_rule():
    pk = by_name(load_families(DATA))
    assert display_name(*pk["zodb-pgjsonb"]) == "Cloudbrine Database"
    assert display_name(*pk["zodb-json-codec"]) == "Cloudbrine Database Codec"
    assert display_name(*pk["cdk8s-plone"]) == "Cloudbrine Deployment CDK8s"
    assert display_name(*pk["cloud-vinyl"]) == "cloud-vinyl"
    assert paired_name(*pk["zodb-pgjsonb"]) == "Cloudbrine Database (zodb-pgjsonb)"
    assert paired_name(*pk["zodb-json-codec"]) == "Cloudbrine Database Codec (zodb-json-codec)"
    assert paired_name(*pk["cloud-vinyl"]) == "cloud-vinyl"

def test_deployment_has_no_main_package():
    deployment = load_families(DATA)[3]
    assert all(p.role for p in deployment.packages)

@pytest.mark.parametrize("mutate, needle", [
    (lambda d: d["families"][0]["packages"][0].pop("repo"), "zodb-pgjsonb"),
    (lambda d: d["families"][0]["packages"][1].pop("role"), "database"),          # zwei Hauptpakete
    (lambda d: d["families"][1]["packages"][0].update(name="zodb-pgjsonb"), "zodb-pgjsonb"),  # Name doppelt
    (lambda d: d["families"][0]["packages"][0].update(repo="no-slash"), "zodb-pgjsonb"),
    (lambda d: d["families"][0]["packages"][0].update(colour="red"), "colour"),   # unbekannter Schlüssel
    (lambda d: d["families"][3]["packages"][1].pop("role"), "cloud-vinyl"),        # own_name ohne Rolle
    (lambda d: d["families"][0]["packages"][0].pop("license"), "zodb-pgjsonb"),
    (lambda d: d["families"][3]["works_with"][0].update(role="Probes"), "plone.observability"),
])
def test_broken_entries_are_named(tmp_path, mutate, needle):
    data = yaml.safe_load(DATA.read_text())
    mutate(data)
    broken = tmp_path / "packages.yaml"
    broken.write_text(yaml.safe_dump(data))
    with pytest.raises(DataError, match=needle):
        load_families(broken)
```

- [ ] **Step 4: Tests laufen lassen**

Run: `site/.venv/bin/pytest site/tests/test_packages_data.py -v`
Expected: FAIL, `cloudbrine` lässt sich nicht importieren.

- [ ] **Step 5: `load_families`, `all_packages`, `display_name`, `paired_name` implementieren**

Regeln für `load_families`: Familien-IDs und Paketnamen sind über alles eindeutig, `repo` hat die Form `org/repo`, je Familie höchstens ein Paket ohne `role`, `own_name` verlangt eine `role`, Einträge unter `works_with` haben keine `role`, `license` und `summary` sind Pflicht, unbekannte Schlüssel sind ein Fehler. Jede `DataError` nennt den Paketnamen, die Familien-ID oder den unbekannten Schlüssel. `display_name`: bei `own_name` der Paketname, ohne `role` der Familienname, sonst Familienname plus Rollenwort. `paired_name`: bei `own_name` der Paketname, sonst `"<display_name> (<name>)"`.

- [ ] **Step 6: Tests laufen lassen**

Run: `site/.venv/bin/pytest site/tests/test_packages_data.py -v`
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add site/requirements.txt site/sources/_data/packages.yaml site/sources/_ext/cloudbrine.py site/tests
git commit -m "feat(site): add package data and naming rule" -m "Assisted-by: <Modellname>"
```

### Task 3: HTML aus den Daten und Sphinx-Direktiven

**Files:**
- Modify: `site/sources/_ext/cloudbrine.py`, `site/tests/helpers.py`
- Test: `site/tests/test_render.py`

**Interfaces:**
- Consumes: `Family`, `Package`, `load_families`, `all_packages`, `display_name`, `paired_name` aus Task 2. Das Format von `status.json` aus Task 4: `{"generated": "2026-12-13T12:00:00Z", "packages": {"<org/repo>": {"version": "1.19.2" | null, "issues": 3 | null, "prs": 1 | null}}}`.
- Produces (in `cloudbrine.py`):

```python
def load_status(path: Path) -> dict: ...                       # {} wenn die Datei fehlt
def render_family_cards(families: Sequence[Family], *, root: str = "") -> str: ...
def render_package_list(family: Family) -> str: ...
def render_status(families: Sequence[Family], status: dict, *, compact: bool = False) -> str: ...
def setup(app) -> dict: ...
```

`setup` registriert die Direktiven `cloudbrine-families`, `cloudbrine-packages` (ein Pflichtargument: Familien-ID) und `cloudbrine-status` (Flag `compact`), liest `_data/packages.yaml` und `_data/status.json` relativ zu `app.srcdir` und bindet `cloudbrine.css` ein. Jedes Paket-Element im HTML trägt `data-package="<name>"`, jede Familienkarte `data-family="<id>"`. `root` ist der relative Weg zur Wurzel der Site (`""` auf der Einstiegsseite), eine Karte verlinkt ihre Familienseite als `<root><id>/`.

- Produces (in `helpers.py`): `FAMILIES = load_families(DATA)`, `FAMILY = {f.id: f for f in FAMILIES}`, `ALL_PACKAGE_NAMES`, `element(html: str, marker: str) -> str` (äußeres HTML des ersten Elements, dessen Start-Tag `marker` enthält) und `text_of(html: str, marker: str) -> str` (dessen sichtbarer Text, Textknoten mit Leerzeichen verbunden).

- [ ] **Step 1: Failing tests schreiben**

```python
def test_card_lists_packages_with_role_name_and_links():
    html = render_family_cards(FAMILIES)
    assert html.count('data-family="') == 4
    codec = text_of(html, 'data-package="zodb-json-codec"')
    assert "Codec" in codec and "zodb-json-codec" in codec
    assert 'href="https://bluedynamics.github.io/zodb-json-codec/"' in html
    assert 'href="database/"' in html
    assert 'href="../database/"' in render_family_cards(FAMILIES, root="../")
    assert "Works with" in text_of(html, 'data-family="deployment"')

def test_package_list_links_docs_github_and_pypi():
    html = render_package_list(FAMILY["database"])
    main = text_of(html, 'data-package="zodb-pgjsonb"')
    assert "Cloudbrine Database" in main and "zodb-pgjsonb" in main
    for url in ["https://bluedynamics.github.io/zodb-pgjsonb/",
                "https://github.com/bluedynamics/zodb-pgjsonb",
                "https://pypi.org/project/zodb-pgjsonb/"]:
        assert f'href="{url}"' in html, url

def test_package_without_own_docs_links_sibling_docs_and_readme():
    html = render_package_list(FAMILY["database"])
    s3 = text_of(html, 'data-package="zodb-s3blobs"')
    assert "Cloudbrine Database S3 Blobs" in s3 and "zodb-s3blobs" in s3
    assert "how-to/configure-s3-blobs.html" in html
    assert "https://github.com/bluedynamics/zodb-s3blobs#readme" in html

def test_cloud_vinyl_keeps_its_name():
    html = render_package_list(FAMILY["deployment"])
    vinyl = text_of(html, 'data-package="cloud-vinyl"')
    assert "cloud-vinyl" in vinyl and "Cache" in vinyl
    assert "Cloudbrine Deployment Cache" not in html

def test_works_with_is_marked_external():
    html = render_package_list(FAMILY["deployment"])
    assert "Works with" in html
    assert "https://plone.github.io/plone.observability/" in html
    assert "Cloudbrine" not in text_of(html, 'data-package="plone.observability"')

def test_values_are_escaped():
    family = replace(FAMILY["catalog"], tagline="Fast & <small>")
    html = render_family_cards([family])
    assert "Fast &amp; &lt;small&gt;" in html and "<small>" not in html

def test_status_shows_na_for_missing_values():
    status = {"generated": "2026-12-13T12:00:00Z",
              "packages": {"bluedynamics/zodb-pgjsonb": {"version": "1.19.2", "issues": 3, "prs": None}}}
    html = render_status(FAMILIES, status)
    row = text_of(html, 'data-package="zodb-pgjsonb"')
    assert "1.19.2" in row and "3" in row.split() and "n/a" in row
    assert "n/a" in text_of(html, 'data-package="plone.pgcatalog"')
    assert html.count("data-package=") == 12
    assert "2026-12-13" in html
    assert 'href="https://github.com/bluedynamics/zodb-pgjsonb/issues"' in html

def test_status_without_file_renders(tmp_path):
    assert load_status(tmp_path / "missing.json") == {}
    assert "n/a" in render_status(FAMILIES, {})

def test_compact_status_has_versions_only():
    html = render_status(FAMILIES, {}, compact=True)
    assert "Issues" not in html and "Version" in html
```

- [ ] **Step 2: Tests laufen lassen**

Run: `site/.venv/bin/pytest site/tests/test_render.py -v`
Expected: FAIL, `render_family_cards` ist nicht definiert.

- [ ] **Step 3: Renderer und `setup` implementieren**

Alle Werte aus den Daten laufen durch `html.escape`. Aufbau der Karte wie im Mockup neben der Spec: Familienname, `tagline`, je Paket eine Zeile mit Rollenwort (beim Hauptpaket das letzte Wort des Familiennamens), Paketname in Code-Schrift und dem Link "Docs", wenn `docs` gesetzt ist, bei Deployment die Zeile "Works with", unten der Link "About <Familienname>". Paketliste: je Paket `display_name`, Paketname in Code-Schrift, `summary` und die Links Docs, GitHub und PyPI, soweit vorhanden. Pakete ohne `docs` bekommen die Links aus `docs_in` und den Link auf `https://github.com/<repo>#readme`. Statustafel: Spalten Package (Anzeigename und Paketname), Version, Issues, PRs, gruppiert nach Familie, Zähler verlinkt auf `https://github.com/<repo>/issues` und `/pulls`, darunter der Zeitpunkt aus `generated`. Mit `compact=True` bleiben Package und Version. Die Direktive `cloudbrine-packages` bricht bei unbekannter Familien-ID mit einem Sphinx-Fehler ab.

- [ ] **Step 4: Tests laufen lassen**

Run: `site/.venv/bin/pytest site/tests/test_render.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add site/sources/_ext/cloudbrine.py site/tests
git commit -m "feat(site): render family cards, package lists and status board" -m "Assisted-by: <Modellname>"
```

### Task 4: Statusdaten zur Build-Zeit

**Files:**
- Create: `site/scripts/fetch_status.py`
- Test: `site/tests/test_fetch_status.py`

**Interfaces:**
- Consumes: `load_families`, `all_packages` aus Task 2.
- Produces:

```python
Http = Callable[..., Any]   # http(method, url, *, headers=None, body=None) -> geparstes JSON oder None bei jedem Fehler

def collect(families: Sequence[Family], http: Http, token: str | None, now: datetime) -> dict: ...
def default_http(method, url, *, headers=None, body=None): ...
def main(argv: Sequence[str] | None = None) -> int: ...
```

`main` kennt `--data` und `--out` (Vorgaben: `sources/_data/packages.yaml` und `sources/_data/status.json` im Ordner `site/`, ermittelt aus dem Ort des Skripts) und `--strict`. Das Token kommt aus der Umgebungsvariable `GITHUB_TOKEN`. `main` schlägt `default_http` erst beim Aufruf nach, damit die Tests es ersetzen können, und schreibt eine Zeile der Form `versions 12/12, counts 12/12` nach stdout. GraphQL-Alias je Repo: `r0` bis `r11` in der Reihenfolge von `all_packages`.

- [ ] **Step 1: Failing tests schreiben**

`FakeHttp(answers)` ist aufrufbar wie `Http`, merkt sich `(method, url)` in `.calls` und antwortet mit `answers.get(url)`. `graphql_answer(issues, prs, missing=())` baut `{"data": {"r0": {"issues": {"totalCount": issues}, "pullRequests": {"totalCount": prs}}, …}}` für alle zwölf Aliase, die Aliase aus `missing` bekommen `None`. `NOW = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)`.

```python
GRAPHQL = "https://api.github.com/graphql"

def test_versions_from_pypi_and_github_release():
    http = FakeHttp({
        "https://pypi.org/pypi/zodb-pgjsonb/json": {"info": {"version": "1.19.2"}},
        "https://api.github.com/repos/bluedynamics/cloud-vinyl/releases/latest": {"tag_name": "v1.3.0"},
    })
    result = collect(FAMILIES, http, token=None, now=NOW)
    assert result["generated"] == "2026-12-13T12:00:00Z"
    assert result["packages"]["bluedynamics/zodb-pgjsonb"] == {"version": "1.19.2", "issues": None, "prs": None}
    assert result["packages"]["bluedynamics/cloud-vinyl"]["version"] == "1.3.0"
    assert len(result["packages"]) == 12

def test_without_token_graphql_is_not_called():
    http = FakeHttp({})
    collect(FAMILIES, http, token=None, now=NOW)
    assert not any(url == GRAPHQL for _, url in http.calls)

def test_counts_come_from_one_graphql_request():
    http = FakeHttp({GRAPHQL: graphql_answer(issues=3, prs=1)})
    result = collect(FAMILIES, http, token="t", now=NOW)
    assert [url for _, url in http.calls].count(GRAPHQL) == 1
    assert result["packages"]["bluedynamics/zodb-pgjsonb"]["issues"] == 3
    assert result["packages"]["plone/cookiecutter-zope-instance"]["prs"] == 1

def test_unreadable_repo_does_not_spoil_the_others():
    http = FakeHttp({GRAPHQL: graphql_answer(issues=3, prs=1, missing=("r0",))})
    result = collect(FAMILIES, http, token="t", now=NOW)
    assert result["packages"]["bluedynamics/zodb-pgjsonb"]["issues"] is None
    assert result["packages"]["bluedynamics/zodb-json-codec"]["issues"] == 3

def test_failed_requests_become_none():
    result = collect(FAMILIES, FakeHttp({}), token="t", now=NOW)
    assert all(v == {"version": None, "issues": None, "prs": None} for v in result["packages"].values())

def test_strict_fails_when_no_version_at_all(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch_status, "default_http", FakeHttp({}))
    out = tmp_path / "status.json"
    assert fetch_status.main(["--out", str(out), "--strict"]) == 1
    assert not out.exists()

def test_not_strict_writes_partial_data(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(fetch_status, "default_http", FakeHttp({}))
    out = tmp_path / "status.json"
    assert fetch_status.main(["--out", str(out)]) == 0
    assert len(json.loads(out.read_text())["packages"]) == 12
    assert "versions 0/12, counts 0/12" in capsys.readouterr().out
```

- [ ] **Step 2: Tests laufen lassen**

Run: `site/.venv/bin/pytest site/tests/test_fetch_status.py -v`
Expected: FAIL, Modul `fetch_status` fehlt.

- [ ] **Step 3: `collect`, `default_http` und `main` implementieren**

Version: bei gesetztem `pypi` aus `https://pypi.org/pypi/<pypi>/json` das Feld `info.version`, sonst aus `https://api.github.com/repos/<repo>/releases/latest` das Feld `tag_name` ohne führendes `v`. Zähler: eine einzige GraphQL-Anfrage an `https://api.github.com/graphql` mit je einem Alias pro Repo (`issues(states: OPEN) { totalCount }`, `pullRequests(states: OPEN) { totalCount }`), nur mit Token. `default_http` nutzt `urllib.request` mit zehn Sekunden Timeout und gibt bei jedem Fehler `None` zurück. `--strict` gibt 1 zurück und schreibt nichts, wenn keine einzige Version ermittelt wurde.

- [ ] **Step 4: Tests laufen lassen**

Run: `site/.venv/bin/pytest site/tests/test_fetch_status.py -v`
Expected: PASS

- [ ] **Step 5: Einmal gegen die echten Dienste laufen lassen**

Run: `GITHUB_TOKEN=$(gh auth token) site/.venv/bin/python site/scripts/fetch_status.py --strict`
Expected: Exit 0 und die Zeile `versions 12/12, counts 12/12`. `git status --short` zeigt `status.json` nicht.

- [ ] **Step 6: Commit**

```bash
git add site/scripts/fetch_status.py site/tests/test_fetch_status.py
git commit -m "feat(site): fetch status data at build time" -m "Assisted-by: <Modellname>"
```

### Task 5: Sphinx-Gerüst, Theme, Fuß, Bilder

**Files:**
- Create: `site/sources/conf.py`, `site/sources/index.md` (zunächst Überschrift und verstecktes Inhaltsverzeichnis), die sieben Unterseiten `database.md`, `catalog.md`, `imagescaling.md`, `deployment.md`, `status.md`, `get-started.md`, `about.md` (zunächst jede nur mit ihrer Überschrift), `site/sources/_static/cloudbrine.css`, die fünf Bilddateien, `site/sources/_static/fonts/inter-latin-wght-normal.woff2`, `site/sources/_static/fonts/OFL.txt`, `site/sources/_templates/partials/webfonts.html`, `site/sources/_templates/partials/extra-head.html`, `site/sources/_templates/components/foot-copyright.html`
- Modify: `site/tests/conftest.py`, `site/tests/helpers.py`
- Test: `site/tests/test_built_site.py`

**Interfaces:**
- Consumes: `setup` aus Task 3, die Originalbilder aus Task 1.
- Produces (in `conftest.py`): Fixture `built_site` (session-weit, baut mit dem Befehl aus den Global Constraints in ein temporäres Verzeichnis und gibt den `Path` zurück).
- Produces (in `helpers.py`): `pages(built_site) -> list[Path]` (alle `*.html`), `visible_text(html: str) -> str` (ohne `script`, `style` und Attribute), `section(page: Path, id: str) -> str` (äußeres HTML des Elements mit dieser ID), `canonical(page: Path) -> str | None`, `external_resource_hosts(html: str) -> set[str]`. Die Tasks 6 bis 8 hängen ihre Tests an `test_built_site.py` an.
- Konvention für Abschnitts-IDs, am 2026-12-13 mit shibuya geprüft: Ein MyST-Label direkt vor einer Überschrift, zum Beispiel `(ideas)=`, ergibt `<section id="ideas">`. Ein `container` mit `:name: fits-together` ergibt `<div id="fits-together">`. Auf einer Seite umschließt der Abschnitt der H1 alle übrigen Abschnitte.

- [ ] **Step 1: Failing tests schreiben**

`external_resource_hosts` wertet mit `html.parser` aus: `src` und `srcset` von `script`, `img`, `iframe`, `source`, `video`, `audio`; `href` von `link`, wenn `rel` eines von `stylesheet`, `preload`, `modulepreload`, `preconnect`, `dns-prefetch`, `icon`, `apple-touch-icon`, `manifest` enthält; jede `http(s)://`-Adresse im Inhalt von `script`-Elementen; im Inhalt von `style`-Elementen und in `style`-Attributen jede Adresse in `url(…)` und `@import`, auch ohne Schema (`//host/…`) und in Großschreibung. Zurück kommen die Hostnamen außer `cloudbrine.org`.

```python
def test_no_page_loads_third_party_resources(built_site):
    offenders = {p.relative_to(built_site): external_resource_hosts(p.read_text()) for p in pages(built_site)}
    assert {k: v for k, v in offenders.items() if v} == {}

def test_css_references_no_foreign_host_except_the_flag_font(built_site):
    hosts = set()
    for css in built_site.rglob("*.css"):
        hosts |= set(re.findall(r"url\(\s*[\"']?(?:https?:)?//([^/)\"']+)", css.read_text()))
        assert "@import" not in css.read_text(), css
    assert hosts <= {"cdn.jsdelivr.net"}      # nur die Flaggen-Schrift des Themes

def test_inter_is_served_from_the_site(built_site):
    assert (built_site / "_static/fonts/inter-latin-wght-normal.woff2").stat().st_size == 48368
    assert "SIL Open Font License" in (built_site / "_static/fonts/OFL.txt").read_text()
    assert 'url("_static/fonts/inter-latin-wght-normal.woff2")' in (built_site / "index.html").read_text()
    assert 'url("../_static/fonts/inter-latin-wght-normal.woff2")' in (built_site / "about" / "index.html").read_text()

def test_no_flag_emoji_that_would_trigger_the_flag_font(built_site):
    for page in pages(built_site):
        assert not re.search("[\U0001F1E6-\U0001F1FF]", page.read_text()), page

def test_no_markup_that_makes_the_theme_script_call_out(built_site):
    for page in pages(built_site):
        html = page.read_text()
        assert "js-repo-stats" not in html, page      # api.github.com
        assert "<iconify-icon" not in html, page      # api.iconify.design

def test_footer_on_every_page(built_site):
    for page in pages(built_site):
        html = page.read_text()
        assert "Klein &amp; Partner KG" in html, page
        assert 'class="cb-ai-note"' in html, page
        assert "#legal-notice" in html and "#privacy" in html and "#ai" in html, page
        assert 'href="##' not in html, page

def test_bluedynamics_is_not_in_visible_text(built_site):
    for page in pages(built_site):
        assert "BlueDynamics" not in visible_text(page.read_text()), page

def test_canonical_points_to_the_domain(built_site):
    assert canonical(built_site / "index.html") == "https://cloudbrine.org/"
    assert canonical(built_site / "about" / "index.html") == "https://cloudbrine.org/about/"
```

- [ ] **Step 2: Tests laufen lassen**

Run: `site/.venv/bin/pytest site/tests/test_built_site.py -v`
Expected: FAIL, `conf.py` fehlt.

- [ ] **Step 3: Schrift holen und Bilder ableiten**

Die Schrift kommt einmalig aus dem npm-Paket `@fontsource-variable/inter` 5.3.2 (SIL OFL 1.1) und wird committet. Eine Datei genügt: lateinischer Zeichensatz, alle Gewichte, aufrecht. Das Theme lädt von Google Fonts ebenfalls nur aufrechte Schnitte.

```bash
F=site/sources/_static/fonts
mkdir -p $F && T=$(mktemp -d)
curl -sL https://registry.npmjs.org/@fontsource-variable/inter/-/inter-5.3.2.tgz | tar -xz -C $T package/LICENSE package/files/inter-latin-wght-normal.woff2
cp $T/package/files/inter-latin-wght-normal.woff2 $F/ && cp $T/package/LICENSE $F/OFL.txt
sha256sum $F/inter-latin-wght-normal.woff2   # erwartet: 7607354f1c7c3affaa83d5efbc70b35528d5f4a9d2976f5537c21a5ffc9caa90
```

Die Bildbefehle sind am 2026-12-13 gegen die beiden Originale geprüft.

```bash
S=site/sources/_static
magick artwork/cloudbrine.png -resize 1024x -quality 85 $S/hero.webp
magick artwork/cloudbrine-icon.png -trim +repage -resize 160x160 $S/logo.png
magick artwork/cloudbrine-icon.png -trim +repage -define icon:auto-resize=48,32,16 $S/favicon.ico
magick -size 180x180 xc:'#0e1116' \( artwork/cloudbrine-icon.png -trim +repage -resize 160x160 \) -gravity center -composite $S/apple-touch-icon.png
magick -size 1200x630 xc:'#0e1116' \( artwork/cloudbrine.png -resize x600 \) -gravity center -composite -quality 85 $S/og-image.jpg
```

Die fünf Dateien ansehen. Erwartet: `hero.webp` 1024 x 683 und rund 100 KB, `logo.png` 160 x 154 ohne breiten Rand, `og-image.jpg` unter 300 KB.

- [ ] **Step 4: `conf.py` und Templates anlegen**

Werte in `conf.py`: `project = "Cloudbrine"`, `copyright = "2026, Klein & Partner KG"`, `author = "Klein & Partner KG"`, `extensions = ["myst_parser", "sphinx_design", "sphinx_copybutton", "cloudbrine"]` (mit `_ext` auf `sys.path`), `myst_enable_extensions = ["deflist", "colon_fence", "fieldlist"]`, `templates_path = ["_templates"]`, `html_static_path = ["_static"]`, `html_theme = "shibuya"`, `html_baseurl = "https://cloudbrine.org/"`, `html_title = "Cloudbrine"`, `html_logo = "_static/logo.png"`, `html_favicon = "_static/favicon.ico"`, `html_copy_source = False`, `html_show_sourcelink = False`, `exclude_patterns = ["_data"]`, `linkcheck_ignore = [r"http://localhost.*"]`. Theme-Optionen: `logo_target: "/"`, `accent_color: "cyan"`, `color_mode: "dark"`, `dark_code: True`, `show_ai_links: False`, `og_image_url: "https://cloudbrine.org/_static/og-image.jpg"`, `nav_links` mit Database (`database`), Catalog (`catalog`), Imagescaling (`imagescaling`), Deployment (`deployment`), Get started (`get-started`), Status (`status`) und GitHub (`https://github.com/bluedynamics/cloudbrine`). Relative Adressen in `nav_links` löst das Theme je Seite selbst auf.

`_templates/partials/webfonts.html` ersetzt die Einbindung von Google Fonts aus dem Theme. Die beiden Variablen sind dieselben, die das Theme dort setzt:

```html
<style>
@font-face {
  font-family: "Inter";
  font-style: normal;
  font-weight: 100 900;
  font-display: swap;
  src: url("{{ pathto('_static/fonts/inter-latin-wght-normal.woff2', 1) }}") format("woff2");
}
:root {
  --sy-f-text: "Inter", var(--sy-f-sys), var(--sy-f-cjk), sans-serif;
  --sy-f-heading: "Inter", var(--sy-f-sys), var(--sy-f-cjk), sans-serif;
}
</style>
```

`_templates/components/foot-copyright.html` (auf der Seite `about` liefert `pathto('about')` nur `#`, deshalb die Fallunterscheidung):

```html
{% set about = '' if pagename == 'about' else pathto('about') %}
<div class="sy-foot-copyright">
  <p>© 2026 Klein &amp; Partner KG ·
    <a href="{{ about }}#legal-notice">Legal notice</a> ·
    <a href="{{ about }}#privacy">Privacy</a></p>
  <p class="cb-ai-note">Most of this site, its images and the software it describes were created with AI assistance and are reviewed and maintained by people.
    <a href="{{ about }}#ai">Details</a></p>
  <p>Plone and the Plone logo are registered trademarks of the Plone Foundation.</p>
</div>
```

`_templates/partials/extra-head.html` ist der Einhängepunkt des Themes am Ende von `<head>` und enthält eine Zeile: `<link rel="apple-touch-icon" href="{{ pathto('_static/apple-touch-icon.png', 1) }}">`. Ein Test prüft, dass jede Seite den Verweis trägt und er auf die gebaute Datei zeigt.

`cloudbrine.css` setzt `.cb-ai-note` klein und gedämpft. `index.md` bekommt ein verstecktes `toctree` mit allen sieben Unterseiten. Die Seiten existieren von hier an als Gerüst, damit Links auf sie in jedem Task ohne Warnung auflösen. Ihren Inhalt bekommen sie in den Tasks 7 und 8.

- [ ] **Step 5: Tests laufen lassen**

Run: `site/.venv/bin/pytest site/tests/test_built_site.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add site/sources site/tests
git commit -m "feat(site): add Sphinx project, theme overrides and footer" -m "Assisted-by: <Modellname>"
```

### Task 6: Einstiegsseite

**Files:**
- Modify: `site/sources/index.md`, `site/sources/_static/cloudbrine.css`, `site/tests/test_built_site.py`
- Create: `site/CLAIMS.md`

**Interfaces:**
- Consumes: Direktiven `cloudbrine-families` und `cloudbrine-status` aus Task 3, `built_site`, `section`, `visible_text` aus Task 5.

- [ ] **Step 1: Failing tests schreiben**

Verweise auf andere Seiten sind MyST-Links auf die Datei, zum Beispiel `[Get started](get-started.md)`. Unter `dirhtml` wird daraus `href="get-started/"`. Ein Link auf `get-started/` direkt im Markdown löst nicht auf und bricht den Build mit `-W` ab. Nur im Raster aus rohem HTML stehen die Adressen direkt (`href="database/"`).

```python
FAMILY_LINKS = ["database/", "catalog/", "imagescaling/", "deployment/"]

def test_landing_sections_in_the_approved_order(built_site):
    html = (built_site / "index.html").read_text()
    ids = ["hero", "ideas", "families", "fits-together", "try-it", "small-things", "status"]
    positions = [html.index(f'id="{i}"') for i in ids]
    assert positions == sorted(positions)

def test_landing_names_every_package(built_site):
    html = (built_site / "index.html").read_text()
    for name in ALL_PACKAGE_NAMES:
        assert name in visible_text(html), name
    assert html.count('data-family="') == 4

def test_landing_has_three_ideas_linked_to_families(built_site):
    ideas = section(built_site / "index.html", "ideas")
    assert len(re.findall(r'class="[^"]*\bcb-idea\b', ideas)) == 3
    for target in FAMILY_LINKS:
        assert f'href="{target}"' in ideas, target

def test_stack_picture_links_all_four_families(built_site):
    stack = section(built_site / "index.html", "fits-together")
    for target in FAMILY_LINKS:
        assert f'href="{target}"' in stack, target

def test_try_it_does_not_overpromise(built_site):
    try_it = section(built_site / "index.html", "try-it")
    text = visible_text(try_it).lower()
    assert "whole stack" not in text and "full stack" not in text
    assert 'href="get-started/"' in try_it

def test_landing_status_is_the_compact_board(built_site):
    status = section(built_site / "index.html", "status")
    assert "Version" in status and "Issues" not in status
    assert 'href="status/"' in status
```

- [ ] **Step 2: Tests laufen lassen**

Run: `site/.venv/bin/pytest site/tests/test_built_site.py -v -k "landing or stack or try_it"`
Expected: FAIL, die Abschnitte fehlen.

- [ ] **Step 3: `index.md` schreiben**

Frontmatter `layout: landing` (ohne Seitenleisten) und `description:`. Sieben Abschnitte mit den IDs aus dem Test, Aufbau wie im Mockup neben der Spec. Arbeitsfassung der Texte, sie gehen in Task 10 an Jens:

- `hero` (die H1): "Plone on PostgreSQL, at home on Kubernetes". Darunter: "Cloudbrine is a family of open source packages for Plone. They move data, catalog and image scaling out of the pickle jar and into PostgreSQL, S3 and Thumbor." (Die erste Fassung versprach "infrastructure you already run". Das trägt für Thumbor nicht.) Schaltflächen "Get started" (`get-started.md`) und "See how it fits together" (`#fits-together`). Bild `_static/hero.webp` mit Alternativtext.
- `ideas`, drei Karten mit der Klasse `cb-idea`: "Your data, open to SQL" mit Links auf Database und Catalog. "Images without the overhead" mit Links auf Imagescaling und auf Database für `Cloudbrine Database S3 Blobs (zodb-s3blobs)`. "At home on Kubernetes" mit Link auf Deployment.
- `families`: `{cloudbrine-families}`.
- `fits-together`: ein `container` mit einem Raster aus verlinkten Kästen in HTML und CSS, kein Mermaid. Kästen wie im Mockup: Vinyl Cache (cloud-vinyl, führt zu Deployment), Plone (Catalog, Imagescaling, Config), Thumbor (Blob Loader, führt zu Imagescaling), PostgreSQL (führt zu Database und Catalog), S3 (führt zu Database), umrahmt von Kubernetes (führt zu Deployment).
- `try-it`: nennt, was `setups/production-like` startet (PostgreSQL, Tika, Thumbor, nginx und Grafana als Container, Plone als Prozess auf dem Host), und verlinkt `get-started.md`.
- `small-things`: eine kurze Liste, Ausgangspunkt sind die sechs Punkte im Mockup. Jeder Punkt braucht einen Beleg in `CLAIMS.md`, sonst entfällt er.
- `status`: `{cloudbrine-status}` mit `:compact:` und Link auf `status.md`.

- [ ] **Step 4: `site/CLAIMS.md` anlegen**

Eine Tabelle mit drei Spalten: Aussage auf der Site (wörtlich), Seite, Beleg (Adresse der Doku-Seite oder Pfad im Setup). Sie enthält jede Aussage über Fähigkeiten von der Einstiegsseite, auch die Beschriftungen im Raster ("small blobs" in PostgreSQL, "large blobs" in S3). Findet sich kein Beleg, wird die Aussage gestrichen oder abgeschwächt.

- [ ] **Step 5: Tests laufen lassen und Seite ansehen**

Run: `site/.venv/bin/pytest site/tests/test_built_site.py -v`
Expected: PASS.

Danach lokal bauen und ansehen. Mit `dirhtml` funktionieren die Links nur über einen Webserver:

```bash
site/.venv/bin/sphinx-build -W --keep-going -b dirhtml site/sources site/html
python3 -m http.server -d site/html 8000
```

`http://localhost:8000/` in schmaler und breiter Ansicht prüfen. In der Netzwerkansicht des Browsers erscheinen nur Anfragen an `localhost`.

- [ ] **Step 6: Commit**

```bash
git add site/sources/index.md site/sources/_static/cloudbrine.css site/CLAIMS.md site/tests/test_built_site.py
git commit -m "feat(site): add landing page" -m "Assisted-by: <Modellname>"
```

### Task 7: Familienseiten und Statusseite

**Files:**
- Modify: `site/sources/database.md`, `catalog.md`, `imagescaling.md`, `deployment.md`, `status.md`, `site/CLAIMS.md`, `site/tests/test_built_site.py`

**Interfaces:**
- Consumes: Direktiven `cloudbrine-packages` und `cloudbrine-status` aus Task 3, `text_of`, `section` aus den Tasks 3 und 5.

- [ ] **Step 1: Failing tests schreiben**

```python
@pytest.mark.parametrize("family", FAMILIES, ids=lambda f: f.id)
def test_family_page(built_site, family):
    html = (built_site / family.id / "index.html").read_text()
    assert f"<h1>{family.name}" in html
    for package in family.packages:
        item = text_of(html, f'data-package="{package.name}"')
        assert display_name(family, package) in item and package.name in item
    assert section(built_site / family.id / "index.html", "how-the-parts-work-together")

def test_deployment_page_lists_the_plone_packages_as_external(built_site):
    html = (built_site / "deployment" / "index.html").read_text()
    assert "Works with" in html and "plone.github.io/plone.observability" in html

def test_status_page_lists_all_twelve(built_site):
    html = (built_site / "status" / "index.html").read_text()
    assert html.count('data-package="') == 12
    assert "Issues" in html and "PRs" in html
```

- [ ] **Step 2: Tests laufen lassen**

Run: `site/.venv/bin/pytest site/tests/test_built_site.py -v -k "family_page or status_page or deployment_page"`
Expected: FAIL, die Seiten sind noch leer.

- [ ] **Step 3: Seiten schreiben**

Jede Familienseite: Überschrift ist der Familienname, ein Absatz dazu, was die Familie ist und zu welcher Kernidee sie gehört, dann `{cloudbrine-packages} <id>`, dann der Abschnitt mit der Überschrift "How the parts work together". Die Überschrift selbst ergibt die ID `how-the-parts-work-together`. Ein ausdrückliches Label entfällt hier, weil dasselbe Label auf vier Seiten eine Warnung auslöst und den Build abbricht. Die Inhalte stammen aus den Startseiten und Architektur-Seiten der jeweiligen Paket-Dokus unter `sources/<repo>/docs/sources/` im Haupt-Checkout (bei cdk8s-plone unter `documentation/`). Jede Fähigkeitsaussage kommt nach `CLAIMS.md`. `status.md`: Überschrift, ein Satz dazu, dass der Build die Daten regelmäßig holt, dann `{cloudbrine-status}`.

- [ ] **Step 4: Tests laufen lassen**

Run: `site/.venv/bin/pytest site/tests/test_built_site.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add site/sources/*.md site/CLAIMS.md site/tests/test_built_site.py
git commit -m "feat(site): add family pages and status page" -m "Assisted-by: <Modellname>"
```

### Task 8: Get started und About

**Files:**
- Modify: `site/sources/get-started.md`, `site/sources/about.md`, `site/tests/test_built_site.py`

**Interfaces:**
- Consumes: `all_packages` für die Lizenztabelle, der Entwurf `docs/superpowers/specs/2026-12-13-cloudbrine-org-legal-texts-draft.md`, `setups/production-like/README.md`.

- [ ] **Step 1: Failing tests schreiben**

```python
def test_get_started_uses_the_commands_of_the_setup(built_site):
    readme = (REPO / "setups/production-like/README.md").read_text()
    quick_start = re.search(r"## Quick start\s+```bash\n(.*?)```", readme, re.S).group(1)
    commands = [line.split("#")[0].strip() for line in quick_start.splitlines() if line.strip()]
    assert len(commands) >= 4
    text = visible_text((built_site / "get-started" / "index.html").read_text())
    for command in commands:
        assert command in text, command

def test_get_started_says_what_is_not_included(built_site):
    missing = visible_text(section(built_site / "get-started" / "index.html", "not-included"))
    for word in ["Kubernetes", "cloud-vinyl", "S3", "cdk8s-plone"]:
        assert word in missing, word
    text = visible_text((built_site / "get-started" / "index.html").read_text()).lower()
    assert "whole stack" not in text and "full stack" not in text

def test_about_has_publisher_and_legal_sections(built_site):
    page = built_site / "about" / "index.html"
    for anchor in ["legal-notice", "privacy", "licenses", "ai", "trademarks"]:
        assert section(page, anchor), anchor
    text = visible_text(page.read_text())
    for needle in ["Klein & Partner KG", "Kirchgasse 6", "6176 Völs", "FN 252787x", "ATU61269629", "office@kleinundpartner.at"]:
        assert needle in text, needle
    assert "[TODO" not in text and "[verify]" not in text
    assert "Google Fonts" not in text and "jsDelivr" not in text

def test_about_lists_a_license_for_every_package(built_site):
    licenses = visible_text(section(built_site / "about" / "index.html", "licenses"))
    for package in all_packages(FAMILIES):
        assert package.name in licenses and package.license in licenses, package.name
    assert "CC BY-SA 4.0" in licenses and "MIT" in licenses
    assert "Inter" in licenses and "Open Font License" in licenses
```

- [ ] **Step 2: Tests laufen lassen**

Run: `site/.venv/bin/pytest site/tests/test_built_site.py -v -k "get_started or about"`
Expected: FAIL.

- [ ] **Step 3: `get-started.md` schreiben**

Voraussetzungen (Docker, `make`, `uv`, wie im Setup-README genannt), Klonen des Repos über HTTPS und Wechsel nach `setups/production-like`, die Befehle aus dem Abschnitt "Quick start" des Setup-READMEs unverändert, die Tabelle "What runs where" aus demselben README, und ein Abschnitt mit dem Label `not-included`: kein Kubernetes, kein cloud-vinyl (nginx steht an dessen Stelle), kein S3, kein cdk8s-plone, Plone läuft als Prozess auf dem Host. Lokale Adressen stehen in Code-Schrift, nicht als Link.

- [ ] **Step 4: `about.md` schreiben**

Abschnitte mit den Labels aus dem Test. "Legal notice" und "Privacy" kommen wörtlich aus dem Entwurf. Der dort markierte Absatz "Documentation sites" bleibt in diesem Plan weg, weil die Dokus noch nicht unter der Domain liegen. Das Datum unter "Privacy" ist zunächst der Tag der Umsetzung und wird in Task 10 auf den Tag des Livegangs gesetzt. Die mit `[verify]` markierte Aussage zum EU-U.S. Data Privacy Framework wird gegen GitHubs Datenschutzerklärung geprüft und sonst gestrichen. "Licenses": Site-Quelle MIT, Bilder CC BY-SA 4.0 und mit ChatGPT erzeugt, Schrift Inter unter der SIL Open Font License 1.1, gebaut mit Sphinx und dem Theme Shibuya, dazu eine Tabelle Paket und Lizenz, erzeugt aus `packages.yaml`. "AI": Code, Dokumentation und Site entstehen mit KI-Unterstützung und werden von Menschen geprüft und gepflegt, die Bilder sind mit ChatGPT erzeugt. "Trademarks" aus dem Entwurf.

- [ ] **Step 5: Tests laufen lassen**

Run: `site/.venv/bin/pytest site/tests -v`
Expected: PASS, alle Tests.

- [ ] **Step 6: Commit**

```bash
git add site/sources site/tests/test_built_site.py
git commit -m "feat(site): add get started and about pages" -m "Assisted-by: <Modellname>"
```

### Task 9: Workflow, Prosa-Prüfung, Links

**Files:**
- Create: `.github/workflows/site.yaml`, `site/check-prose.sh` (unveränderte Kopie von `sources/zodb-pgjsonb/docs/check-prose.sh` aus dem Haupt-Checkout), `site/tests/test_workflow.py`, `site/tests/test_bootstrap_script.py`
- Modify: `bootstrap-sources.sh`

- [ ] **Step 1: Prosa-Prüfung lokal bestehen**

Run: `bash site/check-prose.sh $(find site/sources -name '*.md' -not -name about.md)`
Expected: Exit 0. Gemeldete Zeilen in den Seiten korrigieren. `about.md` ist ausgenommen, weil Rechtstexte die Satzregeln nicht einhalten.

- [ ] **Step 2: Links prüfen**

Run: `site/.venv/bin/sphinx-build -b linkcheck site/sources site/linkcheck; grep -c broken site/linkcheck/output.txt`
Expected: `0`, sobald das Repo öffentlich ist. Vorher melden Links nach `https://github.com/bluedynamics/cloudbrine` 404, weil das Repo privat ist. Bis dahin gilt die Prüfung als bestanden, wenn nur solche Links als defekt gemeldet sind. Sie stehen im Bericht, und die Prüfung wird in Task 10 nach dem Umschalten wiederholt. Die Prüfung läuft nur lokal, weil sie von der Erreichbarkeit fremder Server abhängt.

Zwei Grenzen der Prüfung: Anker auf GitHub-Seiten (`#readme`) entstehen erst im Browser und lassen sich statisch nicht prüfen. `conf.py` setzt deshalb `linkcheck_anchors_ignore_for_url = [r"https://github\.com/"]`. Und `linkcheck` sieht nur Links aus dem Markdown, nicht die Links, die die Direktiven als HTML ausgeben (Karten, Paketlisten, Statustafel). Diese Adressen werden aus einem frischen Build gesammelt und einmal von Hand abgefragt.

- [ ] **Step 3: Failing tests schreiben**

`site/tests/test_workflow.py`. Die Statusseite sagt "The site is rebuilt every six hours", und das hält nur, solange der Zeitplan des Workflows dazu passt.

```python
WORKFLOW = REPO / ".github/workflows/site.yaml"

def load_workflow():
    workflow = yaml.safe_load(WORKFLOW.read_text())
    return workflow, workflow.get("on", workflow.get(True))   # PyYAML liest den Schlüssel `on` als True

def test_schedule_matches_what_the_status_page_says(built_site):
    _, triggers = load_workflow()
    assert [entry["cron"] for entry in triggers["schedule"]] == ["17 */6 * * *"]
    assert "rebuilt every six hours" in visible_text((built_site / "status" / "index.html").read_text())

ON_MAIN = "github.ref == 'refs/heads/main'"

def test_pull_requests_build_and_only_main_deploys():
    workflow, triggers = load_workflow()
    assert "pull_request" in triggers
    deploy = workflow["jobs"]["deploy"]
    assert deploy["if"] == ON_MAIN and deploy["needs"] == "build"
    upload = [s for s in workflow["jobs"]["build"]["steps"] if "upload-pages-artifact" in s.get("uses", "")]
    assert len(upload) == 1 and upload[0]["if"] == ON_MAIN

def test_only_the_deploy_job_may_write():
    workflow, _ = load_workflow()
    assert workflow["permissions"] == {"contents": "read"}
    assert "permissions" not in workflow["jobs"]["build"]
    assert workflow["jobs"]["deploy"]["permissions"] == {"pages": "write", "id-token": "write"}
```

Die Bedingung `github.ref == 'refs/heads/main'` schließt Pull Requests aus (dort ist `github.ref` `refs/pull/<n>/merge`) und ebenso einen von Hand gestarteten Lauf auf einem anderen Branch. `needs: build` sorgt dafür, dass nach einem gescheiterten Abruf nichts veröffentlicht wird.

`site/tests/test_bootstrap_script.py`. "Get started" lässt Besucher `bootstrap-sources.sh` ausführen. Das Skript endet bisher auch nach einem erfolgreichen Lauf mit 141: Unter `pipefail` stirbt `yes` an SIGPIPE, sobald mxdev nicht mehr liest, und dieser Status wird zum Exit-Status.

```python
def run_bootstrap(tmp_path, stub_exit):
    stub = tmp_path / "uvx"
    stub.write_text(f"#!/bin/sh\nhead -c 2 >/dev/null\nexit {stub_exit}\n")
    stub.chmod(0o755)
    env = {**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"}
    return subprocess.run(["bash", str(REPO / "bootstrap-sources.sh")], env=env, capture_output=True, timeout=30)

def test_bootstrap_exits_zero_when_mxdev_succeeds(tmp_path):
    assert run_bootstrap(tmp_path, 0).returncode == 0

def test_bootstrap_passes_on_the_exit_status_of_mxdev(tmp_path):
    assert run_bootstrap(tmp_path, 3).returncode == 3
```

Run: `site/.venv/bin/pytest site/tests/test_workflow.py site/tests/test_bootstrap_script.py -v`
Expected: FAIL. Die Workflow-Datei fehlt, und der erste Test zum Skript meldet 141.

- [ ] **Step 4: `bootstrap-sources.sh` korrigieren**

Der Exit-Status des Skripts ist der von mxdev. Das Ende von `yes` zählt nicht. Schmutzige Checkouts bekommen weiter die Antwort "n". Eigener Commit:

```bash
git add bootstrap-sources.sh site/tests/test_bootstrap_script.py
git commit -m "fix: report the exit status of mxdev from bootstrap-sources.sh" -m "Assisted-by: <Modellname>"
```

- [ ] **Step 5: `site.yaml` anlegen**

```yaml
---
name: Site

on:
  push:
    branches: [main]
    paths: ["site/**", "artwork/**", "setups/production-like/**", "bootstrap-sources.sh", ".github/workflows/site.yaml"]
  pull_request:
    paths: ["site/**", "artwork/**", "setups/production-like/**", "bootstrap-sources.sh", ".github/workflows/site.yaml"]
  schedule:
    - cron: "17 */6 * * *"
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: site-${{ github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6
      - uses: actions/setup-python@v6
        with:
          python-version: "3.13"
      - uses: astral-sh/setup-uv@v7
      - name: Install dependencies
        run: |
          uv venv site/.venv
          uv pip install --python site/.venv -r site/requirements.txt
      - name: Fetch status data
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
        run: site/.venv/bin/python site/scripts/fetch_status.py --strict
      - name: Check prose
        run: bash site/check-prose.sh $(find site/sources -name '*.md' -not -name about.md)
      - name: Test
        run: site/.venv/bin/pytest site/tests -v
      - name: Build site
        run: site/.venv/bin/sphinx-build -W --keep-going -b dirhtml site/sources site/html
      - if: github.ref == 'refs/heads/main'
        uses: actions/upload-pages-artifact@v4
        with:
          path: site/html

  deploy:
    if: github.ref == 'refs/heads/main'
    needs: build
    runs-on: ubuntu-latest
    permissions:
      pages: write
      id-token: write
    environment:
      name: github-pages
      url: "${{ steps.deployment.outputs.page_url }}"
    steps:
      - name: Deploy to GitHub Pages
        id: deployment
        uses: actions/deploy-pages@v5
```

Scheitert "Fetch status data" in einem geplanten Lauf, bricht der Job vor dem Deploy ab und die zuletzt veröffentlichte Site bleibt stehen. Alle Läufe auf `main` teilen sich eine Gruppe und brechen einander nicht ab, damit kein laufendes Deployment abgebrochen wird. Läufe eines Pull Requests ersetzen einander. Schreibrechte hat nur der Job `deploy`. GitHub schaltet geplante Workflows in einem öffentlichen Repo nach 60 Tagen ohne Aktivität im Repo ab. Das steht als Hinweis beim Beleg in `CLAIMS.md`.

- [ ] **Step 6: Push, PR, Lauf prüfen**

```bash
git add .github/workflows/site.yaml site/check-prose.sh site/sources site/tests/test_workflow.py
git commit -m "ci(site): build, test and deploy the main site" -m "Assisted-by: <Modellname>"
git push -u origin feat/main-site
gh pr create --title "feat: cloudbrine.org main site" --body-file <Datei mit englischem PR-Text>
gh pr checks --watch
```

Expected: Der Job `build` ist grün, und im Log des Schritts "Fetch status data" steht `versions 12/12, counts 12/12`. Der PR wird hier noch nicht gemergt, das geschieht in Task 11. Steht dort `counts 0/12`, darf das Token der Action fremde öffentliche Repos nicht per GraphQL lesen. Dann stellt `collect` die Zähler auf die REST-Suche um (`GET /search/issues?q=repo:<repo>+type:issue+state:open` und `type:pr`, mit Token 30 Anfragen pro Minute), und die Tests aus Task 4 werden angepasst.

### Korrekturen aus der Abschlussprüfung

Die Prüfung über den ganzen Branch hat Lücken gefunden, die erst im Zusammenspiel der Tasks sichtbar wurden. Wo dieser Abschnitt den Tasks 2 bis 9 widerspricht, gilt dieser Abschnitt.

- **Abhängigkeiten sind festgepinnt.** `site/requirements.in` nennt die direkten Abhängigkeiten. `site/requirements.txt` entsteht daraus mit `uv pip compile --universal --python-version 3.13 site/requirements.in -o site/requirements.txt`. Ein geplanter Lauf baut sonst alle sechs Stunden mit dem jeweils neuesten Theme, ohne dass jemand hinsieht.
- **`conf.py`:** `sphinx_design` und die MyST-Erweiterungen `deflist` und `fieldlist` entfallen, weil keine Seite sie nutzt. `html_use_index = False`, weil die Site keine Indexeinträge hat.
- **Pfadfilter des Workflows:** dazu kommt `setups/production-like/**`, weil ein Test das README des Setups liest. Ein Test leitet die Liste aus den Pfaden ab, die die Tests außerhalb von `site/` öffnen.
- **`--strict`:** scheitert auch, wenn ein Token gesetzt ist und kein einziger Zähler ankam. Die zuletzt veröffentlichte Tafel bleibt dann stehen, und der rote Lauf meldet sich. Tests prüfen, dass der Workflow `--strict` nutzt und dass die Reihenfolge Abruf, Prosa, Tests, Build, Upload ist.
- **Wächter gegen fremde Anfragen:** Im gebauten CSS ist genau eine fremde Adresse erlaubt (die Flaggen-Schrift), und ihr ganzer `unicode-range` wird aus dem CSS gelesen und auf jeder Seite ausgeschlossen. Die fremden Hosts im gebauten JavaScript müssen in einer bekannten Liste stehen. Zu jedem steht dort der Auslöser, und ein Test prüft, dass der Auslöser auf keiner Seite vorkommt.
- **Belegregister in beide Richtungen:** Auf den sieben Inhaltsseiten braucht jeder Satz und jeder Listenpunkt des Fließtexts eine Zeile im Register. Ausgenommen sind Überschriften, Tabellen, Code, die Ausgabe der Direktiven und sechs namentlich genannte Navigationssätze.
- **Interne Links:** Ein Test löst jedes `href` und `src` der gebauten Site gegen die gebauten Dateien auf, Anker eingeschlossen.
- **Fehler in den Daten:** `packages.yaml` und `status.json` werden bei `builder-inited` geprüft. Ein Fehler ergibt eine Zeile `ERROR:` mit Datei und Eintrag und beendet den Build mit Status 1. Sphinx 9.2 hängt an jede Ausnahme den Hinweis an, einen Fehler zu melden, deshalb keine Ausnahme. Eine leere Rolle und eine Adresse ohne `https://` sind Fehler.
- **Texte:** Die Seitenbeschreibungen nennen Produktname und Paketname. Die lokale Adresse ist `http://localhost:8080/`. S3 Blobs braucht einen konfigurierten Bucket. Das README des Repos beschreibt `site/`, die Lizenzen der abgeleiteten Bilder, der Schrift und von `check-prose.sh`.

Für Plan 2 vorgemerkt: ein Skript, das jede externe Adresse einer gebauten Site abfragt (die Links aus den Direktiven sieht `linkcheck` nicht), und die Teilung von `cloudbrine.py` entlang seiner vier Abschnitte, sobald die nächste Funktion die Datei berührt.

---

## Teil C: Öffnen und live schalten

### Task 10: Freigaben und Öffnen des Repos

- [ ] **Step 1 (Jens): Inhalte freigeben**

Jens sieht die gebaute Site lokal an (Befehle aus Task 6, Step 5, im Worktree `main-site`) und gibt frei: Überschrift und Texte der Einstiegsseite, die Familienseiten, den Wortlaut des KI-Hinweises, Impressum und Datenschutzhinweis. Er entscheidet außerdem, ob das Plone-Logo im Hero-Bild bleiben kann. Fällt es weg, liefert Jens ein neues `artwork/cloudbrine.png`, und Task 5, Step 3 läuft noch einmal. Änderungen fließen in den PR aus Teil B. Das Datum unter "Privacy" wird auf den geplanten Tag des Livegangs gesetzt.

- [ ] **Step 2: Vor dem Öffnen noch einmal prüfen**

Jens ergänzt die Musterdatei vorher um weitere Namen, die nicht öffentlich werden dürfen.

```bash
cd /home/jensens/ws/cdev/cloudbrine && git pull --ff-only
P=$PWD/plans/public-scan-patterns.txt
git ls-files                                         # 1: Jens sieht die Liste durch
git grep -n -I -i -E -f "$P"                         # 2: erwartet keine Treffer
git grep -n -E '192\.168\.'                          # 3: erwartet keine Treffer
git grep -n -i -E 'password|passwd|secret|api[_-]?key' -- . ':!docs/superpowers'   # 4
while read -r p; do git log --all --oneline --name-only -i -G "$p"; done < "$P"    # 5
git -C sources/cloudbrine-wt/main-site grep -n -I -i -E -f "$P"                       # 6: der offene PR aus Teil B
```

Erwartet bei 4: nur die Dev-Vorgaben in den Setups, Jens sieht die Treffer durch. Erwartet bei 5: Treffer nur für den internen Hostnamen in `CLAUDE.md` (von Jens hingenommen), keine für Kundennamen. Erwartet bei 6: keine Treffer.

- [ ] **Step 3 (Jens): Erledigte Branches und alten Worktree bestätigen**

Alle fünf Remote-Branches sind in `main` gemergt: `chore/pgcatalog-1.0.0`, `chore/production-like-pgcatalog-rc6`, `chore/bump-pgcatalog-1.0.0rc2`, `chore/bump-plone-observability-b13`, `feat/plone-observability`. Dazu kommt `chore/prepare-public` aus Teil A. Nach Jens' Okay:

```bash
git worktree remove sources/cloudbrine-wt/pgcatalog-1.0.0
for b in chore/pgcatalog-1.0.0 chore/production-like-pgcatalog-rc6 chore/bump-pgcatalog-1.0.0rc2 chore/bump-plone-observability-b13 feat/plone-observability chore/prepare-public; do git push origin --delete "$b"; done
```

- [ ] **Step 4 (Jens): Repo öffentlich schalten**

In den Einstellungen des Repos die Sichtbarkeit auf öffentlich stellen. Danach:

```bash
gh repo edit bluedynamics/cloudbrine --description "Cloudbrine: Plone on PostgreSQL, at home on Kubernetes" --homepage https://cloudbrine.org
```

Danach die Links erneut prüfen, im Worktree des PRs aus Teil B: `site/.venv/bin/sphinx-build -b linkcheck site/sources site/linkcheck; grep -c broken site/linkcheck/output.txt`. Erwartet: `0`. Links auf Dateien, die erst mit dem PR aus Teil B nach `main` kommen, melden bis zu dessen Merge 404 und werden in Task 11 Step 7 noch einmal geprüft.

### Task 11: Domain, Pages, Livegang

- [ ] **Step 1 (Jens): Domain in der Org verifizieren**

In den Einstellungen der Org `bluedynamics` unter Pages die Domain `cloudbrine.org` hinzufügen. GitHub nennt den Wert für den TXT-Record `_github-pages-challenge-bluedynamics.cloudbrine.org`. Den Record bei domaindiscount24 anlegen und in GitHub bestätigen.

- [ ] **Step 2 (Jens): DNS-Records anlegen**

| Name | Typ | Wert |
|---|---|---|
| `cloudbrine.org` | A | 185.199.108.153, 185.199.109.153, 185.199.110.153, 185.199.111.153 |
| `cloudbrine.org` | AAAA | 2606:50c0:8000::153, 2606:50c0:8001::153, 2606:50c0:8002::153, 2606:50c0:8003::153 |
| `www` | CNAME | `bluedynamics.github.io` |

Kein Wildcard-Record.

- [ ] **Step 3: DNS prüfen**

Run: `dig +short A cloudbrine.org; dig +short AAAA cloudbrine.org; dig +short CNAME www.cloudbrine.org`
Expected: die vier A-Adressen, die vier AAAA-Adressen, `bluedynamics.github.io.`

- [ ] **Step 4: Pages einschalten und Domain setzen**

Erst jetzt, und vor dem Merge der Site. Sonst scheitert der Deploy-Job des ersten Laufs auf `main`.

```bash
gh api -X POST repos/bluedynamics/cloudbrine/pages -f build_type=workflow
gh api -X PUT repos/bluedynamics/cloudbrine/pages -f cname=cloudbrine.org
gh api repos/bluedynamics/cloudbrine/pages --jq '{build_type, cname}'   # erwartet: workflow, cloudbrine.org
```

- [ ] **Step 5 (Jens): PR aus Teil B mergen**

Der Push auf `main` startet den Workflow `Site` mit Deploy.

Run: `gh run watch -R bluedynamics/cloudbrine $(gh run list -R bluedynamics/cloudbrine -w Site -b main -L 1 --json databaseId --jq '.[0].databaseId')`
Expected: `build` und `deploy` grün.

- [ ] **Step 6: HTTPS erzwingen**

Sobald `gh api repos/bluedynamics/cloudbrine/pages --jq .https_certificate.state` den Wert `approved` zeigt:

```bash
gh api -X PUT repos/bluedynamics/cloudbrine/pages -F https_enforced=true
```

- [ ] **Step 7: Live prüfen**

```bash
curl -sI https://cloudbrine.org/ | head -1                           # erwartet: HTTP/2 200
curl -sI https://www.cloudbrine.org/ | grep -i -E '^(HTTP|location)' # erwartet: 301 nach https://cloudbrine.org/
curl -sI http://cloudbrine.org/ | grep -i -E '^(HTTP|location)'      # erwartet: 301 nach https
for p in database catalog imagescaling deployment status get-started about; do curl -s -o /dev/null -w "%{http_code} $p\n" https://cloudbrine.org/$p/; done   # erwartet: 200 für alle
curl -sI https://cloudbrine.org/database | grep -i -E '^(HTTP|location)'   # erwartet: 301 nach /database/
curl -s https://cloudbrine.org/ | grep -c -E 'fonts\.googleapis|jsdelivr'  # erwartet: 0
curl -s https://cloudbrine.org/status/ | grep -c 'n/a'                     # erwartet: 0
for r in cdk8s-mailu plone-codemod cdk8s-monitoring plone-glossary zodb-pgjsonb; do curl -s -o /dev/null -w "%{http_code} %{url_effective}\n" -L https://bluedynamics.github.io/$r/; done   # erwartet: 200 und weiter unter bluedynamics.github.io
```

Die Seite außerdem im Browser mit offener Netzwerkansicht laden. Erwartet: nur Anfragen an `cloudbrine.org`.

- [ ] **Step 8: Aufräumen**

```bash
cd /home/jensens/ws/cdev/cloudbrine && git pull --ff-only
git worktree remove sources/cloudbrine-wt/main-site
```

Hinweis für den Betrieb: GitHub schaltet geplante Workflows ab, wenn ein öffentliches Repo 60 Tage ohne Aktivität bleibt. Dann aktualisiert sich die Statustafel nicht mehr, bis jemand den Workflow wieder einschaltet.
