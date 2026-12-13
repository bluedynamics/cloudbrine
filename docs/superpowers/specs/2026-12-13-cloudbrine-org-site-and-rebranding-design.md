# cloudbrine.org: Hauptsite, Produktnamen und Doku-Umzug

**Date:** 2026-12-13
**Status:** Approved (design), freigegeben von Jens am 2026-12-13

In diesem Dokument steht bei jeder Festlegung, von wem sie stammt:
**(Jens)** ist im Gespräch entschieden, **(Vorschlag)** ist von Claude ergänzt
und noch nicht bestätigt.

## Summary

Die Domain `cloudbrine.org` ist gekauft. Die Pakete des Stacks sollen dort als
Ganzes auftreten: eine Hauptsite erklärt, wofür Cloudbrine da ist, und führt zu
den Paketen. Dazu kommt ein Rebranding auf Produktnamen ("Cloudbrine Database",
"Cloudbrine Catalog" ...), bei dem Paket-, Namespace-, PyPI- und Repo-Namen
unverändert bleiben. Die Dokus der bluedynamics-Pakete ziehen auf Subdomains
von `cloudbrine.org`. Alles läuft weiter über GitHub Pages. Das heutige
Ecosystem-Dashboard entfällt und geht in der Hauptsite auf.

## Intent and why

Cloudbrine hat drei Kernideen (Jens):

1. Die Daten lassen sich auch außerhalb von Plone analysieren, mit PostgreSQL
   und JSONB.
2. Weniger Overhead durch Image-Scales in Datenbank und Plone, stattdessen S3
   und Thumbor.
3. Plone lässt sich besser unter Kubernetes betreiben.

Dazu kommen viele Kleinigkeiten drumherum.

Die heutige Ecosystem-Seite transportiert das nicht. Sie ist eine Statustafel:
pro Paket eine Zeile Beschreibung, aktuelle Version, offene Issues und PRs,
Links. Sie sagt nicht, wofür der Stack da ist und wie die Teile zusammenspielen.
Außerdem wird sie doppelt gepflegt (siehe Ausgangslage).

## Ausgangslage (geprüft am 2026-12-13)

- Sechs Doku-Sites unter `bluedynamics.github.io/<repo>/`: zodb-pgjsonb,
  zodb-json-codec, plone-pgcatalog, plone-pgthumbor, cdk8s-plone, cloud-vinyl.
  Alle Sphinx mit dem Theme shibuya. Keine hat eine Custom Domain.
- Fünf davon deployen über GitHub Actions (`deploy-pages`). cdk8s-plone
  deployt über `peaceiris/actions-gh-pages` in den Branch `gh-pages`
  (`.github/workflows/documentation.yml`).
- Vier Pakete haben keine eigene Doku-Site: zodb-s3blobs, zodb-convert,
  zodb-pgjsonb-thumborblobloader, plone-registryfromenviron. Drei davon sind
  in Schwester-Dokus mitbeschrieben: zodb-s3blobs und zodb-convert in der Doku
  von zodb-pgjsonb (`how-to/configure-s3-blobs.md`,
  `how-to/migrate-with-zodbconvert.md`), der Blob Loader in der Doku von
  plone-pgthumbor.
- Nur cdk8s-plone und plone.observability setzen `html_baseurl`. Vier Sites
  tragen ihre Open-Graph-Angaben fest in `docs/sources/_templates/layout.html`.
  cloud-vinyl und cdk8s-plone haben keine `llms.txt`.
- Doku-Adressen stecken auch in ausgeliefertem Code: in
  `plone-pgcatalog/src/plone/pgcatalog/startup.py` (`_DOCS_LOCALE_URL`) und in
  `cloud-vinyl/charts/cloud-vinyl/templates/NOTES.txt`.
- `setups/production-like` zeigt nicht den ganzen Stack. Es enthält
  PostgreSQL, Tika, Thumbor, nginx und das Observability-Backend als Container,
  Plone läuft als Host-Prozess über mxmake. Es fehlen Kubernetes, cloud-vinyl,
  cdk8s-plone, plone.registryfromenviron und S3.
- Die Paket-Dokus laden auf jeder Seite die Schrift Inter von Google Fonts
  (`fonts.googleapis.com`, `fonts.gstatic.com`). Das kommt aus dem Theme
  shibuya (`partials/webfonts.html`), keines der Repos überschreibt es.
- Die Paket-Dokus laden auf Seiten mit Diagrammen außerdem Mermaid und D3 von
  `cdn.jsdelivr.net` (in den lokalen Builds zum Beispiel auf 6 von 40 Seiten
  bei plone-pgcatalog). Das Theme verweist in seinem CSS zusätzlich auf eine
  Flaggen-Schrift bei jsDelivr, die der Browser nur lädt, wenn eine Seite
  Flaggen-Emoji enthält.
- `sources.ini` nennt die Repos mit SSH-Adressen (`git@github.com:...`).
- Das Workspace-Repo hat neben `main` fünf Remote-Branches.
- Zwei Pakete liegen in der GitHub-Org `plone` und haben ihre Doku unter
  `plone.github.io`: plone.observability, cookiecutter-zope-instance.
- Das Ecosystem-Dashboard existiert zweimal, als Sphinx-Erweiterung
  `_ext/ecosystem_dashboard.py` mit `_static/dashboard.{js,css}` und der Seite
  `ecosystem.md`: in `zodb-pgjsonb/docs/sources/` und in
  `plone.observability/docs/sources/`. Die Live-Daten (PyPI-Version, offene
  Issues und PRs) holt der Browser des Besuchers.
- Jede Doku hat in `conf.py` ein Dropdown "Ecosystem" in `nav_links` mit Links
  auf das Dashboard und die Schwester-Dokus. Über alle Repos gibt es rund 200
  hartkodierte `github.io`-Links, davon 93 in zodb-pgjsonb.
- Das Workspace-Repo `bluedynamics/cloudbrine` ist privat. Die Org
  `bluedynamics` ist im Free-Plan, dort gibt es Pages nur für öffentliche Repos.
- Es gibt kein Repo `bluedynamics/bluedynamics.github.io`. Vier weitere
  bluedynamics-Repos außerhalb von Cloudbrine nutzen Pages: cdk8s-mailu,
  plone-codemod, cdk8s-monitoring, plone-glossary.
- DNS von `cloudbrine.org` liegt bei domaindiscount24, es gibt noch keine
  Records.
- Getrackter Inhalt des Workspace-Repos: 49 Dateien, 55 Commits, alle von Jens.
  In der gesamten History kommt kein Kundenname vor, Passwörter sind nur
  Dev-Defaults in den Setups.

## Goals

- `cloudbrine.org` mit Einstiegsseite, vier Familienseiten und Statusseite.
- Produktnamen nach einer festen Regel, sichtbar auf der Hauptsite, im Rahmen
  der Paket-Dokus und durchgehend in deren Fließtext (Jens: "an sich sollte
  das ja konsistent sein").
- Die sechs Dokus der bluedynamics-Pakete unter `<paketname>.cloudbrine.org`.
- Das Workspace-Repo wird öffentlich und trägt die Hauptsite.
- Die Paketliste wird an genau einer Stelle gepflegt.
- Ein kleiner Hinweis weit unten, dass fast alles mit KI erzeugt ist (Jens).

## Non-goals

- Keine Umbenennung von Paketen, Namespaces, PyPI-Namen, Repos, Helm-Chart,
  Images oder CRDs (Jens).
- Was unter `github.com/plone` liegt, zieht nicht auf die Domain. Es wird nur
  vorgestellt und verlinkt (Jens).
- Kein mechanisches Suchen und Ersetzen der Paketnamen. In Code, Befehlen,
  Konfiguration, Dateinamen und Adressen bleibt der Paketname.
- Keine neue GitHub-Org, kein Org-weites Pages-Site, kein zentraler Doku-Build.
- Keine Suche über mehrere Sites hinweg.
- Keine neuen Doku-Sites für die vier Pakete ohne Doku.
- Kein Hosting außerhalb von GitHub Pages (Jens).
- Kein Ausbau von `setups/production-like` um Kubernetes, cloud-vinyl oder S3.
  Eine Kubernetes-Demo wäre ein eigenes späteres Vorhaben.
- Kein Umschreiben der Git-History des Workspace-Repos (Jens).

## Anti-goals

Das Ergebnis wäre verfehlt, auch wenn es technisch läuft, wenn:

- alte `github.io`-Links ins Leere laufen,
- Pages anderer bluedynamics-Repos unter `cloudbrine.org` rutschen,
- beim Öffnen des Workspace-Repos Kundennamen oder interne Notizen öffentlich
  werden,
- eine Seite einen Produktnamen verwendet, ohne ihn mit dem Paketnamen zu
  verbinden, sodass Leser nicht wissen, was sie installieren sollen,
- Hauptsite, Doku-Rahmen und Doku-Text dasselbe Ding unterschiedlich nennen,
- die Site etwas verspricht, das die Pakete oder Setups nicht halten (Jens:
  "Wir versprechen nur, was wir halten können"),
- die Paketliste weiter an mehreren Stellen gepflegt werden muss.

## Constraints

- GitHub Pages: eine Site ist genau ein Repo mit genau einer Custom Domain.
- Wechselt eine Site ihre Custom Domain, leitet GitHub die alte nicht weiter.
  Subdomains müssen deshalb dauerhaft stabile Namen tragen.
- Bekommt eine Projekt-Site eine Custom Domain, leitet GitHub
  `<org>.github.io/<repo>/...` von selbst dorthin um. Das ist beim ersten Umzug
  zu prüfen, bevor die übrigen folgen.
- DNS-Änderungen und die Domain-Verifizierung in der Org macht Jens von Hand.
- Die Hauptsite und alle Dokus sind englisch (Jens).
- Es gelten die Projektregeln: Arbeit nur in Worktrees, Changelog-Eintrag in
  jedem angefassten Paket-Repo, PRs auf Englisch, `Assisted-by:`-Zeile,
  PR-Titel-Linter in cdk8s-plone (`feat`/`fix`/`chore`).
- shibuya ignoriert `myst: html_meta`. Seitenbeschreibungen gehören ins
  Frontmatter-Feld `description:`, `og:url` und Canonical kommen aus
  `html_baseurl`.
- Änderungen in den beiden plone/-Repos beschränken sich auf Links und auf den
  Rückbau der Dashboard-Kopie in plone.observability.
- cdk8s-plone veröffentlicht bei jedem Push auf `main` ein Release nach npm und
  PyPI, außer die Änderung liegt nur in `documentation/**`, `examples/**` oder
  `*.md`. Die Paketbeschreibung steht dort in `.projenrc.ts`.
- cloud-vinyl und cdk8s-plone haben weder `pyproject.toml` noch eine
  Changelog-Datei.

## Naming

### Regel (Jens)

Die Pakete gruppieren sich in Familien. Hat eine Familie ein Hauptpaket, trägt
es den Familiennamen ohne Zusatz, alles drumherum heißt Familie plus Rollenwort.
Hat eine Familie kein Hauptpaket, bekommt jedes Paket ein Rollenwort.

### Zuordnung

| Produktname | Paket | Doku-Site |
|---|---|---|
| Cloudbrine Database | zodb-pgjsonb | ja |
| Cloudbrine Database Codec | zodb-json-codec | ja |
| Cloudbrine Database S3 Blobs | zodb-s3blobs | nein |
| Cloudbrine Database Convert | zodb-convert | nein |
| Cloudbrine Catalog | plone-pgcatalog | ja |
| Cloudbrine Imagescaling | plone-pgthumbor | ja |
| Cloudbrine Imagescaling Blob Loader | zodb-pgjsonb-thumborblobloader | nein |
| Cloudbrine Deployment CDK8s | cdk8s-plone | ja |
| cloud-vinyl (Rolle: Cache), siehe unten | cloud-vinyl | ja |
| Cloudbrine Deployment Config | plone.registryfromenviron | nein |

Nur verlinkt, ohne Cloudbrine-Namen, als "Works with" unter Deployment:
plone.observability und cookiecutter-zope-instance.

Stand der Festlegungen:

- Die vier Familien Database, Catalog, Imagescaling, Deployment und die
  Zuordnung der Pakete (Jens). cloud-vinyl, cdk8s-plone und
  registryfromenviron sind Deployment-Werkzeuge (Jens).
- Die Namen der Database-Familie mit "Codec", "S3 Blobs", "Convert" (Jens),
  mit der Änderung, dass zodb-pgjsonb schlicht "Cloudbrine Database" heißt
  statt "Cloudbrine Database ZODB" (Vorschlag, über die Regel bestätigt).
- Die Rollenwörter "Blob Loader", "CDK8s", "Cache", "Config" sind Arbeitstitel
  (Vorschlag). Jens hat gesagt, dass die genauen Namen noch zu definieren sind.
- Deployment hat kein Hauptpaket (Vorschlag).
- **cloud-vinyl ist die einzige Ausnahme (Jens: "cloud-vinyl bleibt"):** Es
  hat schon einen eigenen Namen, ist ohne Plone nutzbar, und der Name steckt
  in Helm-Chart, Images und CRDs. Es behält "cloud-vinyl" als Anzeigenamen. In
  der Familie steht es unter der Rolle "Cache", seine Doku heißt weiter
  cloud-vinyl.

### Darstellung (Vorschlag)

Produktname und Paketname haben getrennte Aufgaben, so wie bei Beautiful Soup
und `bs4` oder Pillow und `PIL`:

1. **Im Fließtext steht der Produktname**, wo das Ding handelt oder beschrieben
   wird: "Cloudbrine Catalog replaces ZCatalog's BTree storage with PostgreSQL
   queries."
2. **Der Paketname steht überall, wo Leser ihn tippen oder wörtlich sehen**, in
   Code-Schrift und unverändert: Installationsbefehle, Importe, Konfiguration,
   Dateinamen, Tabellennamen, Adressen, und Sätze über das Paket als Artefakt
   ("add `plone.pgcatalog` to your requirements").
3. **Die erste Nennung auf jeder Seite verbindet beide:** "Cloudbrine Catalog
   (`plone.pgcatalog`)". Auf der Hauptsite, in Titeln, README-Zeilen und
   Kurzbeschreibungen stehen immer beide.
4. **Lange Namen dürfen nach der ersten Nennung kurz werden:** "the codec",
   "the blob loader".
5. **cloud-vinyl ist ausgenommen.** Es heißt überall cloud-vinyl.

## Approaches

### Domain-Layout

1. **Produktnamen als Seiten der Hauptsite, Paketnamen als Subdomains.**
   `cloudbrine.org/database/` erklärt die Familie,
   `zodb-pgjsonb.cloudbrine.org` ist die Doku. Jedes Repo deployt weiter
   selbst, alte Links leiten von selbst um, Produktnamen können sich ändern,
   ohne dass eine Doku-Adresse bricht. Preis: Der Markenname steht nicht in der
   Doku-Adresse, die Adressen sind lang.
2. **Produktnamen als Subdomains** (`database.cloudbrine.org`). Kurz und mit
   Marke in jeder Adresse. Preis: Die Hierarchie geht verloren, und jeder Name
   wird zur Daueradresse, obwohl die Namen noch nicht endgültig sind.
3. **Eine Site, zentraler Build, alles als Pfad** (`cloudbrine.org/database/codec/`).
   Schönste Adressen, Suche über alles möglich. Preis: Jede Doku-Änderung hängt
   an einem zentralen Build mit Triggern aus sechs Repos, und alte Links leiten
   nicht mehr von selbst um.

Verworfen, bevor es zur Wahl kam: ein Org-Site `bluedynamics.github.io` mit
Custom Domain (zöge auch die vier fremden Pages-Sites auf die Domain) und eine
eigene GitHub-Org `cloudbrine` (Repos müssten umziehen).

**Gewählt: Weg 1 (Jens).** Die Namen sind noch nicht fest, und nur hier kosten
spätere Namensänderungen nichts. Der Weg ändert am wenigsten an dem, was läuft.

### Aufbau der Einstiegsseite

A. Ideen zuerst, dann die Familien als Antwort darauf.
B. Familien zuerst mit Status, die Ideen nur als kurzer Streifen.
C. Das Stack-Diagramm als Hero.

**Gewählt: A (Jens,** anhand eines Mockups, "muss halt auf englisch sein, aber
sonst cool").

### Tiefe des Rebrandings in den Paket-Dokus

1. Nur ein Hinweis und ein Link.
2. Doppelname im Rahmen: Titel, Kopfzeile, Startseite, README, PyPI-Kurztext.
   Der Fließtext bleibt beim Paketnamen.
3. Produktname durchgehend auch im Fließtext.

**Gewählt: Stufe 3 in zwei Schritten.** Jens hat zuerst Stufe 2 gewählt und
beim Lesen dieses Dokuments ergänzt, dass der Auftritt konsistent sein soll.
Stufe 2 kommt deshalb zuerst und zusammen mit dem Umzug, der Fließtext folgt
als eigener Schritt nach der Regel unter "Darstellung" (Aufteilung und Regel:
Vorschlag). Der Preis von Stufe 3 ist beziffert: rund 340 Nennungen im
Fließtext auf 96 von 136 Seiten.

## Design

### 1. Workspace-Repo öffnen

`bluedynamics/cloudbrine` wird nach einem Aufräumen öffentlich (Jens: "könnte
nach etwas Aufräumen public werden"). Die Hauptsite liegt dann in diesem Repo.

Aufräumliste:

- `.gitignore` um `plans/` und `.superpowers/` ergänzen. `plans/` ist heute
  untracked, aber nicht ignoriert, und enthält Kunden-Handoffs.
- `CLAUDE.md`: Der interne Hostname im Docker-Abschnitt muss aus dem aktuellen
  `main` heraus (Jens). Dass er in einem älteren Commit stehen bleibt, ist
  egal (Jens). Die Datei hat außerdem eine noch nicht committete Änderung
  (Abschnitt "Attribution"), die Jens gehört.
- `docs/ecosystem.md` löschen. README und Hauptsite ersetzen sie.
- `docs/blka-naming-proposal.md` löschen (Jens). Die Datei bleibt über den
  Commit `61aa7da` in der History lesbar. Das wird hingenommen (Jens).
- `README.md` auf Englisch anlegen: was Cloudbrine ist, Link zur Site,
  Bootstrap des Workspace, die beiden Setups.
- Lizenz (Jens): MIT für Setups und Site-Quelle. Die Bilder sind mit ChatGPT
  erzeugt und stehen unter CC BY-SA. Die Version 4.0 ist eine Annahme
  (Vorschlag). Das Repo sagt an einer gut auffindbaren Stelle, welche Lizenz
  für welche Dateien gilt.
- `docs/superpowers/` bleibt (Vorschlag). Es sind interne Design-Dokumente
  ohne heikle Inhalte.
- `sources.ini` auf HTTPS-Adressen zum Klonen umstellen, damit der Workspace
  ohne SSH-Schlüssel funktioniert, mit SSH als Push-Adresse (Vorschlag).
- Erledigte Remote-Branches löschen, nachdem Jens die Liste bestätigt hat
  (Vorschlag).
- Repo-Beschreibung aktualisieren, Homepage auf `https://cloudbrine.org`.

Vor dem Umschalten:

- Den Scan der getrackten Dateien und der History wiederholen (Kundennamen,
  interne Hosts, private Adressen, Zugangsdaten).
- Jens sieht die Liste der getrackten Dateien durch und schaltet die
  Sichtbarkeit selbst um. Das ist der einzige Schritt, den niemand sonst
  auslöst.

Die History wird nicht umgeschrieben (Jens). Die Titel der zwölf vorhandenen
PRs werden mit öffentlich, sie sind unkritisch.

### 2. Hauptsite

**Technik (Vorschlag):** Sphinx mit MyST und shibuya, dunkel, mit denselben
Theme-Optionen wie die Paket-Dokus. Die Quelle liegt im Workspace-Repo. Deploy
über GitHub Actions nach Pages wie in `zodb-pgjsonb/.github/workflows/docs.yaml`.
Custom Domain ist der Apex `cloudbrine.org`, `www.cloudbrine.org` leitet darauf
um.

**Eine Datenquelle (Vorschlag):** Eine Datei in der Site-Quelle beschreibt
Familien und Pakete: Rollenwort, Repo, PyPI-Name, Doku-URL, Icon, einzeilige
Beschreibung, Kennzeichen für die extern verlinkten plone/-Pakete. Aus ihr
entstehen der Familien-Abschnitt der Einstiegsseite, die Paketlisten der
Familienseiten und die Statustafel. Ein Paket hinzuzufügen heißt, diese eine
Datei zu ändern. `sources.ini` bleibt davon getrennt, sie steuert nur, was
mxdev auscheckt.

**Seiten:**

- `/` Einstieg, in dieser Reihenfolge (Jens, per Mockup; ein Bildschirmfoto
  des Mockups liegt als `2026-12-13-cloudbrine-org-landing-mockup.png` neben
  diesem Dokument, die deutschen Etiketten darin sind nur Beschriftung):
  1. Hero: Überschrift, ein bis zwei Sätze, zwei Schaltflächen ("Get started"
     und ein Sprung zum Zusammenspiel), rechts das Bild `artwork/cloudbrine.png`.
  2. Die drei Kernideen als drei gleichrangige Blöcke, jeweils mit den
     Familien, die sie umsetzen: Idee 1 mit Database und Catalog, Idee 2 mit
     Imagescaling und Database S3 Blobs, Idee 3 mit Deployment.
  3. Die vier Familien als Karten: ein Satz, darunter die Pakete mit
     Rollenwort, Paketname und Doku-Link, unten der Link zur Familienseite.
     Bei Deployment zusätzlich die Zeile "Works with" für die plone/-Pakete.
  4. "How it fits together": ein Diagramm des Stacks mit Vinyl Cache, Plone,
     Thumbor, PostgreSQL und S3 im Kubernetes-Rahmen. Die Bereiche führen zu
     den Familienseiten.
  5. Ausprobieren: lokal über `setups/production-like`, beschriftet mit dem,
     was das Setup wirklich zeigt (Database, Catalog, Imagescaling,
     Observability), nicht als "der ganze Stack".
  6. Die vielen Kleinigkeiten als kurze Liste.
  7. Status in klein mit Link auf die volle Tafel.
  Darunter der Fuß.
- `/database/`, `/catalog/`, `/imagescaling/`, `/deployment/` (Vorschlag für
  den Inhalt): was die Familie ist und zu welcher Kernidee sie gehört, die
  Pakete mit Rollenwort, Paketname und Links zu Doku, GitHub und PyPI, wie die
  Teile zusammenspielen. Pakete ohne eigene Doku-Site bekommen hier einen
  kurzen Absatz und Links: auf die Seiten der Schwester-Doku, die sie
  beschreiben, und auf das README.
- `/status/`: die volle Statustafel, gruppiert nach Familie.
- `/get-started/` (Vorschlag): der Schnellstart mit dem production-like-Setup.
  Die Seite sagt, was das Setup enthält und was nicht: kein Kubernetes, kein
  cloud-vinyl, kein S3, Plone als Host-Prozess.
- `/about/` (Vorschlag): Herausgeber, Impressum, kurzer Datenschutzhinweis,
  Lizenz je Paket, der KI-Hinweis im Detail, Markenhinweise.

**Herausgeber (Jens):** Rechtlich und inhaltlich steht nur die Klein & Partner
KG hinter der Site. "BlueDynamics Alliance" kommt auf der Hauptsite nicht vor,
außer als Teil von Repo-Adressen. Der Fuß im Mockup ist in diesem Punkt
überholt. Ein Entwurf für Impressum und Datenschutzhinweis liegt in
`2026-12-13-cloudbrine-org-legal-texts-draft.md` neben diesem Dokument. Das
Impressum folgt dem der Firma unter `https://kleinundpartner.at/impressum`
(Jens), die Firmendaten sind von dort übernommen.

**Texte:** Die drei Kernideen sind inhaltlich gesetzt. Überschrift und alle
Formulierungen entstehen bei der Umsetzung und gehen an Jens zur Durchsicht.
Die Platzhaltertexte aus dem Mockup sind ein Startpunkt, keine Vorgabe. Jede
Aussage über das, was Cloudbrine kann, muss sich an der Doku des jeweiligen
Pakets belegen lassen (Jens: "Wir versprechen nur, was wir halten können").

**Bilder:** Hero ist `artwork/cloudbrine.png` (1536 x 1024, transparenter
Hintergrund) (Jens). Navigationslogo und Favicon entstehen aus
`artwork/cloudbrine-icon.png` (1254 x 1254, transparenter Hintergrund), dem
runden Elefanten-Signet (Jens). Der breite transparente Rand wird beim Ableiten
der Größen beschnitten.

**Statusdaten (Vorschlag):** Die Tafel holt ihre Daten nicht mehr im Browser
des Besuchers. Der Build der Site fragt PyPI und GitHub ab und legt das
Ergebnis als statische Datei ab, ein geplanter Lauf baut regelmäßig neu. Grund:
Die anonyme GitHub-Suche erlaubt zehn Anfragen pro Minute, die Tafel braucht
zwei pro Repo, bei zwölf Repos also mehr als doppelt so viele. Außerdem gehen
so beim Seitenaufruf keine Anfragen der Besucher an Dritte. Die Einstiegsseite
zeigt in Abschnitt 7 nur Versionen aus dieser Datei.

**Keine Anfragen an Dritte (Vorschlag):** Die Hauptsite lädt beim Aufruf nichts
von fremden Servern, also auch keine Schriften und keine Skripte von einem CDN.
Dafür überschreibt die Site die Schrift-Einbindung des Themes und liefert die
Schrift Inter selbst aus, als Datei im Repo, statt sie von Google Fonts zu
laden (Jens: "kann man die nicht einmalig runterladen?"). Inter steht unter
der SIL Open Font License 1.1. Das Diagramm entsteht ohne Mermaid.
Seiten enthalten keine Flaggen-Emoji.

### 3. DNS und GitHub-Einstellungen

Reihenfolge:

1. Jens verifiziert `cloudbrine.org` in den Pages-Einstellungen der Org
   `bluedynamics`. GitHub nennt dafür einen TXT-Record
   `_github-pages-challenge-bluedynamics.cloudbrine.org`. Erst danach kommen
   Subdomains dazu, sonst könnte ein fremdes Repo eine Subdomain übernehmen.
2. DNS-Records bei domaindiscount24:

   | Name | Typ | Wert |
   |---|---|---|
   | `cloudbrine.org` | A | 185.199.108.153, 185.199.109.153, 185.199.110.153, 185.199.111.153 |
   | `cloudbrine.org` | AAAA | 2606:50c0:8000::153, 2606:50c0:8001::153, 2606:50c0:8002::153, 2606:50c0:8003::153 |
   | `www` | CNAME | `bluedynamics.github.io` |
   | je Doku-Subdomain | CNAME | `bluedynamics.github.io` |

   Kein Wildcard-Record.
3. Je Repo die Custom Domain in den Pages-Einstellungen setzen, auf das
   Zertifikat warten, HTTPS erzwingen.

### 4. Doku-Umzug und Stufe 2 je Repo

| Repo | Neue Adresse | Titel im Rahmen | Deploy |
|---|---|---|---|
| zodb-pgjsonb | `zodb-pgjsonb.cloudbrine.org` | Cloudbrine Database · zodb-pgjsonb | Actions |
| zodb-json-codec | `zodb-json-codec.cloudbrine.org` | Cloudbrine Database Codec · zodb-json-codec | Actions |
| plone-pgcatalog | `plone-pgcatalog.cloudbrine.org` | Cloudbrine Catalog · plone.pgcatalog | Actions |
| plone-pgthumbor | `plone-pgthumbor.cloudbrine.org` | Cloudbrine Imagescaling · plone.pgthumbor | Actions |
| cdk8s-plone | `cdk8s-plone.cloudbrine.org` | Cloudbrine Deployment CDK8s · cdk8s-plone | Branch `gh-pages` |
| cloud-vinyl | `cloud-vinyl.cloudbrine.org` | cloud-vinyl (unverändert) | Actions |

Umzug und Stufe 2 sind je Repo zwei getrennte Änderungen, damit jede ohne die
andere ausgeliefert werden kann (Vorschlag). Zeigt der Pilot, dass alte tiefe
Adressen nicht von selbst weiterleiten, stoppt der Umzug. Die Dokus bleiben
dann auf `github.io`, Stufe 2 läuft weiter, und die Frage geht zurück an Jens.

Änderungen je Repo mit Doku-Site:

- Custom Domain. Bei cdk8s-plone muss der Deploy-Schritt die Domain mitgeben,
  weil er den Branch `gh-pages` neu schreibt.
- Adressen anpassen, überall wo die alte Adresse steht: `logo_target` wird
  `/`, `html_baseurl` wird in allen sechs Sites gesetzt, dazu `og_image_url`,
  die fest eingetragenen Open-Graph-Angaben in `_templates/layout.html`,
  `llms.txt` wo vorhanden, absolute Links in der Doku, der Doku-Link in README
  und Paket-Metadaten.
- Doku-Adressen in ausgeliefertem Code (plone-pgcatalog `startup.py`,
  cloud-vinyl `NOTES.txt`) werden mit umgestellt. Das wirkt mit dem nächsten
  regulären Release, bis dahin trägt die Weiterleitung.
- Das Dropdown "Ecosystem" in `nav_links` schrumpft auf einen Link
  "Cloudbrine" zur Hauptsite.
- Der Fuß verlinkt auf Impressum und Datenschutzhinweis unter
  `https://cloudbrine.org/about/` (Vorschlag).
- Jede Doku überschreibt die Schrift-Einbindung des Themes wie die Hauptsite
  und lädt damit nichts mehr von Google Fonts (Vorschlag). Das gehört zum
  Umzug, weil die Dokus ab dann unter einer Domain mit Datenschutzhinweis
  liegen.
- Mermaid und D3 liefert jede Doku selbst aus statt über jsDelivr
  (Vorschlag). Dann lädt auch unter den Subdomains nichts von Dritten, und der
  Absatz "Documentation sites" im Datenschutzhinweis entfällt. Bis dahin bleibt
  er stehen.
- Stufe 2: Seitentitel und Kopfzeile tragen den Doppelnamen aus der Tabelle,
  die Startseite beginnt mit dem Produktnamen und nennt direkt darunter den
  Paketnamen. Der Fließtext folgt in einem eigenen Schritt (Abschnitt 5).
- README: direkt unter der Überschrift eine Zeile mit Produktname und Link zur
  Hauptsite. Die Überschrift bleibt der Paketname.
- PyPI-Kurzbeschreibung in `pyproject.toml`: Produktname vorangestellt, etwa
  "Cloudbrine Database: ZODB storage adapter using PostgreSQL JSONB ...". Auf
  PyPI wird das mit dem nächsten regulären Release sichtbar. Es gibt keine
  Releases nur dafür.
- Changelog-Eintrag, wo das Repo einen Changelog führt.

Zwei Repos weichen ab (Vorschlag):

- **cdk8s-plone:** Doku und README lösen kein Release aus und werden normal
  geändert. Die Paketbeschreibung in `.projenrc.ts` wird nicht allein
  geändert, weil das sofort ein Release nach npm und PyPI auslöst. Sie fährt
  mit der nächsten Änderung mit, die ohnehin ein Release erzeugt.
- **cloud-vinyl:** Titel und Kopfzeile der Doku bleiben "cloud-vinyl". Statt
  des Doppelnamens bekommen Startseite und README eine Zeile "Part of
  Cloudbrine Deployment" mit Link zur Hauptsite. Es gibt keine
  Paketbeschreibung. Das Helm-Chart bleibt bis auf die Adresse in `NOTES.txt`
  unberührt.

Die Copyright-Zeile in den `conf.py` der sechs Paket-Dokus lautet heute
"BlueDynamics Alliance". Sie wird im Zuge von Stufe 2 auf "Klein & Partner KG"
umgestellt (Vorschlag, abgeleitet aus der Herausgeber-Festlegung). Die
LICENSE-Dateien der Pakete bleiben unberührt.

Die vier Pakete ohne Doku-Site bekommen nur die README-Zeile, die
PyPI-Kurzbeschreibung und den Changelog-Eintrag.

Dashboard-Rückbau:

- zodb-pgjsonb: `ecosystem.md`, `_ext/ecosystem_dashboard.py` und
  `_static/dashboard.{js,css}` entfallen. Unter der alten Adresse
  `/ecosystem.html` bleibt eine Weiterleitung auf `https://cloudbrine.org/status/`.
- plone.observability (PR in der Org `plone`): dasselbe, und der
  "Ecosystem"-Eintrag der Navigation zeigt auf die Hauptsite. Titel, Adresse
  und alles andere dort bleiben unverändert.
- cookiecutter-zope-instance: keine Änderung nötig, die Doku hat kein
  Ecosystem-Dropdown.

Der Rückbau kommt erst, wenn `/status/` auf der Hauptsite live ist.

### 5. Produktnamen im Fließtext der Dokus

Die fünf Dokus mit Produktnamen werden nach der Regel unter "Darstellung"
durchgesehen. Die Doku von cloud-vinyl ist ausgenommen, die beiden
plone/-Dokus ebenfalls.

Umfang, gezählt am 2026-12-13 ohne `specs/` und Changelog:

| Doku | Seiten | Seiten mit Nennung im Fließtext | Nennungen im Fließtext | Nennungen in Code, Befehlen, Adressen |
|---|---|---|---|---|
| zodb-pgjsonb | 24 | 17 | 75 | 55 |
| zodb-json-codec | 21 | 10 | 12 | 59 |
| plone-pgcatalog | 40 | 33 | 143 | 67 |
| plone-pgthumbor | 26 | 18 | 45 | 36 |
| cdk8s-plone | 25 | 18 | 68 | 73 |
| Summe | 136 | 96 | 343 | 290 |

Festlegungen (Vorschlag):

- Jede Nennung im Fließtext wird einzeln beurteilt: Handelt dort das Produkt,
  wird es der Produktname. Geht es um das Paket als Artefakt, bleibt der
  Paketname in Code-Schrift. Die rechte Spalte bleibt unberührt.
- Verweise zwischen den Dokus folgen derselben Regel: Aus "the zodb-pgjsonb
  storage backend uses zodb-json-codec" wird "Cloudbrine Database uses its
  codec".
- Das gilt auch für die READMEs der neun Pakete mit Produktnamen.
- Die Prosa-Prüfung der Repos muss die neuen Namen kennen, bevor der Text
  umgestellt wird.
- Dieser Schritt setzt endgültige Rollenwörter voraus. Sie werden dann
  hundertfach in Sätzen gelesen. Der Arbeitstitel "CDK8s" zeigt das Problem:
  "Cloudbrine Deployment CDK8s provides CDK8S constructs".
- Je Repo ein eigener PR, getrennt von Umzug und Stufe 2.

### 6. KI-Hinweis

Im Fuß der Hauptsite steht klein eine Zeile, dass der Großteil von Site,
Bildern und Software mit KI-Unterstützung entstanden ist und von Menschen
geprüft und gepflegt wird, mit Link auf den Abschnitt in `/about/`, der es
genauer aufschlüsselt (Jens: klein und weit unten; Platzierung und
Detailseite: Vorschlag). Dort steht unter anderem, dass die Bilder mit ChatGPT
erzeugt sind (Jens). Die sechs Paket-Dokus unter `cloudbrine.org` bekommen
dieselbe Zeile in den Fuß (Vorschlag). Den Wortlaut gibt Jens frei.

### Reihenfolge

Jeder Schritt ist für sich auslieferbar.

1. Workspace aufräumen, Jens schaltet es öffentlich.
2. Domain verifizieren, DNS für Apex und `www`, Hauptsite live. Die Doku-Links
   in der Datenquelle zeigen zunächst noch auf `github.io`.
3. Ein Pilot-Repo umziehen, samt Stufe 2. Prüfen, dass Zertifikat und die
   Weiterleitung der alten Adressen funktionieren.
4. Die übrigen fünf Dokus umziehen, Datenquelle der Hauptsite nachziehen.
5. Dashboard-Rückbau in zodb-pgjsonb und plone.observability.
6. README und PyPI-Kurzbeschreibung der vier Pakete ohne Doku-Site.
7. Produktnamen im Fließtext der fünf Dokus und der READMEs, je Repo ein PR.

## Offene Punkte für Jens

Keiner dieser Punkte hält den Start der Arbeit auf. Jeder ist bis zu dem
Schritt zu klären, der bei ihm steht.

1. **Rollenwörter** (vor Schritt 3): "Blob Loader", "CDK8s", "Cache", "Config"
   und das Wort "Imagescaling" sind Arbeitstitel. Sie stehen in Titeln,
   README-Zeilen und PyPI-Kurzbeschreibungen, nicht in Adressen. Mit Schritt 7
   stehen sie auch im Fließtext, jeder Name sollte sich deshalb in einem Satz
   gut lesen.
2. **Plone-Logo im Hero-Bild** (vor Schritt 2): `artwork/cloudbrine.png` zeigt
   oben das Plone-Logo. Ob das mit der Markenrichtlinie der Plone Foundation
   für ein eigenes Markenbild vereinbar ist, sollte vor dem Livegang geklärt
   sein.
3. **Impressum und Datenschutzhinweis** (vor Schritt 2): Der Entwurf trägt die
   Firmendaten aus dem Impressum der Firma. Jens liest ihn gegen und
   überarbeitet bei Bedarf.
4. **Texte** (in Schritt 2): Überschrift, Formulierung der drei Ideen,
   Wortlaut des KI-Hinweises.

## Dem Builder überlassen

- Verzeichnislayout der Site im Workspace-Repo und die Sphinx-Details.
- Format der Datenquelle und wie daraus Seiten entstehen (die vorhandene
  Dashboard-Erweiterung ist der Ausgangspunkt).
- Wie und wie oft der Build die Statusdaten holt.
- Bildgrößen, Favicons, Open-Graph-Bild.
- Form des Diagramms "How it fits together".
- Prosa-Prüfung für die Site analog zu `check-prose.sh` der Paket-Dokus.
- Welches Repo der Pilot ist und in welcher Reihenfolge die übrigen folgen.
- Die technische Form der Weiterleitung unter `/ecosystem.html`.

## Verification

- Die Hauptsite baut mit `sphinx-build -W` ohne Warnungen, alle Links lösen auf.
- `https://cloudbrine.org` und `https://www.cloudbrine.org` liefern die
  Einstiegsseite mit gültigem Zertifikat.
- Für jedes umgezogene Repo: eine alte tiefe Adresse unter
  `bluedynamics.github.io/<repo>/...` leitet auf dieselbe Seite unter der neuen
  Subdomain um.
- `bluedynamics.github.io/<repo>/` der vier fremden Pages-Sites ist unverändert
  erreichbar.
- Die alten `/ecosystem.html` in zodb-pgjsonb und plone.observability führen
  zur Statusseite.
- Die Statustafel zeigt für alle zwölf Pakete Werte. Beim Laden der Hauptsite
  stellt der Browser keine Anfragen an fremde Server.
- Jeder Produktname auf Hauptsite und in den Doku-Rahmen steht zusammen mit dem
  Paketnamen.
- Nach Schritt 7: In den fünf Dokus steht der Paketname im Fließtext nur noch
  dort, wo das Paket als Artefakt gemeint ist, und jede Seite verbindet bei
  der ersten Nennung Produktname und Paketname. Die Zählung aus Abschnitt 5
  lässt sich dafür wiederholen.
- `CLAUDE.md` auf `main` enthält den internen Hostnamen nicht mehr.
- Auf der Hauptsite steht als Herausgeber nur die Klein & Partner KG.
- "Get started" nennt nur Komponenten, die `setups/production-like` wirklich
  startet.
