# Issue-Labels im cloudbrine-Ökosystem

Ein gemeinsames Label-Schema für alle cloudbrine-Repos, angelehnt an das der
Plone-Organisation (Products.CMFPlone, Volto). Die GitHub-Standardlabels
(`bug`, `wontfix`, `good first issue`, …) ersetzt es vollständig.

**Stand:** eingeführt in cloud-vinyl am 2026-11-03 und in plone-pgcatalog am
2026-12-02. Die übrigen Repos folgen schrittweise, jeweils dann, wenn dort
ohnehin Issue-Pflege ansteht.

## Idee

Labels sind in nummerierte Gruppen geteilt. Die Nummer vorne sorgt dafür, dass
GitHub die Gruppen im Label-Menü zusammen und in fester Reihenfolge anzeigt; die
Farbe macht die Gruppe in der Issue-Liste auf einen Blick erkennbar.

| Gruppe | Frage, die sie beantwortet | Pro Issue |
|---|---|---|
| `0x type` | Was für eine Art Arbeit ist das? | genau eins |
| `1x prio` | Wie dringend? | genau eins |
| `2x status` | Wo steht es? | optional, auch mehrere |
| `3x needs` | Was fehlt, damit es weitergeht? | optional, auch mehrere |
| `6x area` | Welcher Teil des Pakets? | eins oder mehrere |

Gruppen 0x bis 3x sind in allen Repos **identisch** (Name, Farbe, Beschreibung).
Nur die `6x area`-Gruppe ist pro Repo eigen.

Die Nummern folgen Plone, damit sich wer Plone kennt sofort zurechtfindet. Lücken
(etwa `23`, `24`, `32`) sind Plone-Labels, die wir bewusst weglassen; sie bleiben
frei, damit ein späteres Label dieselbe Nummer wie bei Plone bekommen kann.

## Gemeinsame Labels (0x bis 3x)

Diese Tabelle ist die Quelle der Wahrheit. Name, Farbe und Beschreibung genau so
übernehmen.

| Label | Farbe | Beschreibung |
|---|---|---|
| `01 type: bug` | `fa0000` | Something does not work as documented |
| `02 type: regression` | `ff9900` | Worked in an earlier release, broken now |
| `03 type: feature` | `0000fa` | New capability |
| `04 type: enhancement` | `00fa00` | Improvement of existing behaviour |
| `05 type: question` | `fa00fa` | Question, not a defect or request |
| `06 type: chore` | `aaaaaa` | CI, tooling, dependencies, refactoring |
| `07 type: docs` | `50f7b9` | Documentation only |
| `11 prio: blocker` | `990000` | Blocks a release or production use |
| `12 prio: high` | `cc0000` | Next in line |
| `13 prio: normal` | `e06666` | Default priority |
| `14 prio: low` | `f4cccc` | Nice to have |
| `21 status: confirmed` | `fafa00` | Verified against current code |
| `22 status: in-progress` | `fafa00` | Someone is working on it |
| `25 status: deferred` | `fafa00` | Valid, consciously postponed |
| `26 status: blocked` | `fafa00` | Waiting on something outside this issue |
| `30 needs: triage` | `00fafa` | New, not yet verified |
| `31 needs: help` | `00fafa` | Contributions welcome |
| `33 needs: docs` | `00fafa` | Documentation missing or to update |
| `34 needs: tests` | `00fafa` | Test coverage missing |
| `38 needs: decision` | `00fafa` | A maintainer decision is needed before work starts |

Labeltexte sind englisch, wie Issues und PRs.

## Area-Labels (6x, pro Repo)

- Farbe immer `c5def5`, damit die Gruppe in jedem Repo gleich aussieht.
- Benannt nach den Teilen, in die jemand das Paket beim Lesen des Codes zerlegen
  würde, nicht nach Verzeichnissen. Faustregel: fünf bis acht Areas; ein Area,
  das nie vergeben würde, weglassen.
- Ein Issue darf mehrere Areas tragen, wenn es wirklich mehrere Teile ändert.
- Kleine Pakete mit nur einem Teil brauchen keine Area-Gruppe.

Beispiel cloud-vinyl:

| Label | Beschreibung |
|---|---|
| `61 area: operator` | Controller, reconcile loop, StatefulSet, operator flags |
| `62 area: webhook` | Admission validation and defaulting |
| `63 area: vcl` | VCL generator and templates |
| `64 area: agent` | vinyl-agent sidecar |
| `65 area: chart` | Helm chart and CRD packaging |
| `66 area: monitoring` | Metrics, exporter, PrometheusRules |
| `67 area: tracer` | OpenTelemetry tracer sidecar |
| `68 area: ci` | CI workflows, E2E suite, release pipeline |

## Bewusst weggelassen

- **Plones `4x lvl` und `5x target`.** Schwierigkeitsgrade vergibt bei uns
  niemand, und das Release-Ziel steht im Milestone (Milestones nur für Minor- und
  Major-Releases).
- **Plones `99 tag`.** Freie Themen-Tags verwildern; die Area-Gruppe deckt den
  Bedarf ab.
- **`status: testing`, `status: ready`, `status: stale`, `needs: review`,
  `needs: rebase`, `needs: release`.** Das zeigen PRs und Milestones bereits.
- **`needs: cla`, PLIP-Labels.** Plone-spezifische Prozesse.
- **`duplicate`, `invalid`, `wontfix`.** GitHubs Schließgründe („duplicate",
  „not planned") decken das ab.
- **`good first issue`.** Wird nicht gepflegt; `31 needs: help` reicht.

## Neues Repo umstellen

1. **Bestand prüfen.** Welche Labels gibt es, und an wie vielen Issues und PRs
   (auch geschlossenen) hängen sie?

   ```bash
   gh label list --limit 100
   gh issue list --state all --label "<label>" --limit 500 --json number --jq length
   gh pr list --state all --label "<label>" --limit 500 --json number --jq length
   ```

2. **Maschinen-Labels erkennen und behalten.** Labels, die Workflows oder Bots
   lesen, bleiben unverändert: `grep -rn "<label>" .github/` vorher prüfen.
   Beispiele: `e2e-full` in cloud-vinyl (startet die volle E2E-Suite),
   `dependencies` und `github_actions`, die Dependabot in plone.observability
   anlegt und an seine PRs hängt.

3. **Umbenennen statt neu anlegen**, wo es eine Entsprechung gibt. `gh label edit`
   behält die Zuordnung zu bestehenden Issues; Löschen und Neuanlegen verliert sie.

   | Alt | Neu |
   |---|---|
   | `bug` | `01 type: bug` |
   | `enhancement` | `04 type: enhancement` |
   | `question` | `05 type: question` |
   | `documentation` | `07 type: docs` |
   | `help wanted` | `31 needs: help` |

   ```bash
   gh label edit bug --name "01 type: bug" --color fa0000 \
     --description "Something does not work as documented"
   ```

4. **Rest der gemeinsamen Labels und die Area-Labels anlegen.** `--force`
   aktualisiert bestehende Labels statt abzubrechen, der Lauf ist also
   wiederholbar:

   ```bash
   while IFS='|' read -r name color desc; do
     gh label create "$name" --color "$color" --description "$desc" --force
   done <<'EOF'
   02 type: regression|ff9900|Worked in an earlier release, broken now
   ...
   EOF
   ```

5. **Unbenutzte Standardlabels löschen** (`duplicate`, `invalid`, `wontfix`,
   `good first issue`), nachdem Schritt 1 gezeigt hat, dass sie unbenutzt sind.

6. **Offene Issues labeln.** Jedes offene Issue bekommt einen Type, eine Prio und
   mindestens ein Area. `21 status: confirmed` nur, wenn das Issue gegen den
   aktuellen Code geprüft ist; sonst `30 needs: triage`. Geschlossene Issues
   bleiben, wie sie sind.

## Sonderfälle

- **cdk8s-plone** hat schon einen Teil des Plone-Schemas (Stand 2026-11-03), mit
  Abweichungen: `01 type: bug/fix` statt `01 type: bug`, dazu `32 needs: review`
  und `35 needs: rebase`, die wir sonst weglassen. Beim Umstellen erst prüfen, ob
  ein Workflow sie liest (cdk8s-plone hat einen PR-Titel-Linter), dann umbenennen
  bzw. nach Schritt 1 entscheiden.
- **Repos in der Plone-Organisation** (plone.observability,
  cookiecutter-zope-instance) bekommen **nicht** unser Schema, sondern 1:1 das
  Plone-Kernset, wie es in Products.CMFPlone steht: Gruppen `01–05`, `11–14`,
  `21–25`, `31–37`, `41–43`, `51–53`, mit Plones Namen und Farben (also z. B.
  `03 type: feature (plip)`, keine `06`/`07`/`38`, keine Area-Gruppe). Die
  `99 tag:`-Labels sind auch bei Plone pro Repo und werden nur angelegt, wenn
  sie gebraucht werden. Einige neuere Plone-Repos haben `24 status: deferred`
  statt `25`; maßgeblich ist CMFPlone. Umgestellt am 2026-11-03; dabei wurde
  `documentation` in cookiecutter-zope-instance zu `99 tag: documentation`
  (7 Issues), Dependabots `dependencies` und `github_actions` bleiben.

  Kopieren direkt aus der Quelle, ohne die repo-eigenen `99 tag:`-Labels:

  ```bash
  gh label list -R plone/Products.CMFPlone --limit 200 \
    --json name,color,description \
    --jq '.[] | select(.name|test("^[0-5][0-9] ")) | "\(.name)|\(.color)|\(.description)"' |
  while IFS='|' read -r name color desc; do
    gh label create "$name" -R plone/<repo> --color "$color" --description "$desc" --force
  done
  ```

  Vorher die Standardlabels wie in Schritt 3 umbenennen, damit Zuordnungen
  erhalten bleiben.

## Später

Sobald mehr als zwei Repos umgestellt sind, lohnt sich eine Label-Definition als
Datei in diesem Repo plus ein Skript, das sie auf ein Repo anwendet. Bis dahin ist
die Tabelle oben die Quelle der Wahrheit.
