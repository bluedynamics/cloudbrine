"""Sphinx extension of the cloudbrine.org site.

Loads and checks the package data (``_data/packages.yaml``) and the status data
(``_data/status.json``), applies the naming rule, renders family cards, package
lists, the status board and the license table as HTML, and adds them to the
pages through four directives.
"""

import json
from collections.abc import Sequence
from dataclasses import dataclass
from html import escape
from pathlib import Path
from typing import ClassVar
from urllib.parse import urlsplit

import yaml
from docutils import nodes
from docutils.parsers.rst import directives
from sphinx.util import logging
from sphinx.util.docutils import SphinxDirective

logger = logging.getLogger(__name__)

# --- data ---


class DataError(ValueError):
    """A data file is malformed."""


@dataclass(frozen=True)
class Package:
    name: str
    repo: str
    license: str
    summary: str
    role: str | None = None
    own_name: bool = False
    pypi: str | None = None
    npm: str | None = None
    docs: str | None = None
    docs_in: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class Family:
    id: str
    name: str
    tagline: str
    packages: tuple[Package, ...]
    works_with: tuple[Package, ...] = ()


PACKAGE_REQUIRED = ("name", "repo", "license", "summary")
PACKAGE_OPTIONAL = ("role", "own_name", "pypi", "npm", "docs", "docs_in")
FAMILY_REQUIRED = ("id", "name", "tagline", "packages")
FAMILY_OPTIONAL = ("works_with",)


def _require(value: object, kind: type, label: str) -> None:
    if not isinstance(value, kind):
        noun = "mapping" if kind is dict else "list"
        raise DataError(f"{label} must be a {noun}")


def _check_keys(entry: dict, required: tuple, optional: tuple, label: str) -> None:
    for key in entry:
        if key not in required + optional:
            raise DataError(f"{label}: unknown key {key!r}")
    for key in required:
        if key not in entry:
            raise DataError(f"{label}: missing key {key!r}")


def _check_address(value: object, label: str) -> None:
    parts = urlsplit(value) if isinstance(value, str) else None
    if parts is None or parts.scheme != "https" or not parts.netloc:
        raise DataError(f"{label} must be an https:// address")


def _build_docs_in(items: object, label: str) -> tuple[tuple[str, str], ...]:
    _require(items, list, f"{label}: docs_in")
    for item in items:
        _require(item, dict, f"{label}: docs_in item")
        _check_keys(item, ("title", "url"), (), f"{label}: docs_in item")
        _check_address(item["url"], f"{label}: docs_in url")
    return tuple((item["title"], item["url"]) for item in items)


def _check_role(entry: dict, in_works_with: bool, label: str) -> None:
    """The main package of a family has no role key; every other role has text."""
    if "role" not in entry:
        return
    if in_works_with:
        raise DataError(f"{label}: works_with entries have no role")
    role = entry["role"]
    if not isinstance(role, str) or not role.strip():
        raise DataError(
            f"{label}: role must not be empty; the main package has no role key"
        )


def _build_package(
    entry: dict, in_works_with: bool, seen: set[str], owner: str
) -> Package:
    _require(entry, dict, f"{owner}: package entry")
    label = f"package {entry.get('name', '<unnamed>')}"
    _check_keys(entry, PACKAGE_REQUIRED, PACKAGE_OPTIONAL, label)
    name = entry["name"]
    if name in seen:
        raise DataError(f"{label}: duplicate package name")
    seen.add(name)
    repo = entry["repo"]
    if not isinstance(repo, str) or repo.count("/") != 1 or not all(repo.split("/")):
        raise DataError(f"{label}: repo must have the form org/repo")
    _check_role(entry, in_works_with, label)
    if entry.get("pypi") and entry.get("npm"):
        raise DataError(f"{label}: pypi and npm are mutually exclusive, use one")
    if entry.get("own_name") and not entry.get("role"):
        raise DataError(f"{label}: own_name requires a role")
    if "docs" in entry:
        _check_address(entry["docs"], f"{label}: docs")
    docs_in = _build_docs_in(entry.get("docs_in", []), label)
    fields = {k: v for k, v in entry.items() if k != "docs_in"}
    return Package(**fields, docs_in=docs_in)


def _build_family(entry: dict, seen_ids: set[str], seen_names: set[str]) -> Family:
    _require(entry, dict, "families: entry")
    label = f"family {entry.get('id', '<unnamed>')}"
    _check_keys(entry, FAMILY_REQUIRED, FAMILY_OPTIONAL, label)
    if entry["id"] in seen_ids:
        raise DataError(f"{label}: duplicate family id")
    seen_ids.add(entry["id"])
    _require(entry["packages"], list, f"{label}: packages")
    _require(entry.get("works_with", []), list, f"{label}: works_with")
    packages = tuple(
        _build_package(p, False, seen_names, label) for p in entry["packages"]
    )
    works_with = tuple(
        _build_package(p, True, seen_names, label) for p in entry.get("works_with", [])
    )
    if sum(1 for p in packages if p.role is None) > 1:
        raise DataError(f"{label}: more than one package without a role")
    return Family(
        id=entry["id"],
        name=entry["name"],
        tagline=entry["tagline"],
        packages=packages,
        works_with=works_with,
    )


def _build_families(data: object) -> tuple[Family, ...]:
    if not isinstance(data, dict) or "families" not in data:
        raise DataError("missing key 'families'")
    _require(data["families"], list, "families")
    seen_ids: set[str] = set()
    seen_names: set[str] = set()
    return tuple(_build_family(f, seen_ids, seen_names) for f in data["families"])


def load_families(path: Path) -> tuple[Family, ...]:
    """Families of the data file; a DataError names the file and the entry."""
    try:
        return _build_families(yaml.safe_load(path.read_text()))
    except yaml.YAMLError as error:
        raise DataError(f"{path}: invalid YAML: {error}") from None
    except DataError as error:
        raise DataError(f"{path}: {error}") from None


def all_packages(families: Sequence[Family]) -> tuple[Package, ...]:
    return tuple(p for f in families for p in (*f.packages, *f.works_with))


# --- names ---


def display_name(family: Family, package: Package) -> str:
    if package.own_name:
        return package.name
    if package.role is None:
        return family.name
    return f"{family.name} {package.role}"


def paired_name(family: Family, package: Package) -> str:
    if package.own_name:
        return package.name
    return f"{display_name(family, package)} ({package.name})"


# --- status data ---

MISSING = "n/a"


def _check_status_entry(repo: str, entry: object) -> None:
    label = f"package {repo}"
    if not isinstance(entry, dict):
        raise DataError(f"{label} must be an object")
    version = entry.get("version")
    if version is not None and not isinstance(version, str):
        raise DataError(f"{label}: 'version' must be a string or null")
    for key in ("issues", "prs"):
        count = entry.get(key)
        if count is not None and (
            isinstance(count, bool) or not isinstance(count, int)
        ):
            raise DataError(f"{label}: {key!r} must be a whole number or null")


def _check_status(data: object) -> None:
    if not isinstance(data, dict):
        raise DataError("must be a JSON object")
    if not isinstance(data.get("generated", ""), str):
        raise DataError("'generated' must be a string")
    packages = data.get("packages", {})
    if not isinstance(packages, dict):
        raise DataError("'packages' must be an object")
    for repo, entry in packages.items():
        _check_status_entry(repo, entry)


def load_status(path: Path) -> dict:
    """Status data, or {} without a file; a DataError names the file."""
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text())
        _check_status(data)
    except ValueError as error:  # DataError, invalid JSON, invalid UTF-8
        message = (
            str(error) if isinstance(error, DataError) else f"invalid JSON: {error}"
        )
        raise DataError(f"{path}: {message}") from None
    return data


# --- rendering ---


def _e(value: object) -> str:
    return escape(str(value))


def _link(url: str, text: str) -> str:
    return f'<a href="{_e(url)}">{_e(text)}</a>'


def _github(package: Package) -> str:
    return f"https://github.com/{package.repo}"


def _docs_links(package: Package) -> list[str]:
    """Links to the documentation of a package, wherever it lives."""
    if package.docs:
        return [_link(package.docs, "Docs")]
    links = [_link(url, title) for title, url in package.docs_in]
    return [*links, _link(f"{_github(package)}#readme", "README")]


def _package_links(package: Package) -> str:
    links = _docs_links(package)
    links.append(_link(_github(package), "GitHub"))
    if package.pypi:
        links.append(_link(f"https://pypi.org/project/{package.pypi}/", "PyPI"))
    if package.npm:
        links.append(_link(f"https://www.npmjs.com/package/{package.npm}", "npm"))
    return " ".join(links)


def _label(family: Family, package: Package) -> str:
    """Name of a package: its display name, or its plain name outside the family."""
    if package in family.packages:
        return display_name(family, package)
    return package.name


def _name_html(family: Family, package: Package) -> str:
    """The package name as code, preceded by its Cloudbrine product name if any."""
    code = f'<code class="cb-package-name">{_e(package.name)}</code>'
    label = _label(family, package)
    if label == package.name:
        return code
    return f'<span class="cb-product-name">{_e(label)}</span> {code}'


def _card_row(family: Family, package: Package) -> str:
    role = None
    if package.role:
        role = package.role
    elif package in family.packages:
        role = family.name.split()[-1]
    parts = []
    if role:
        parts.append(f'<span class="cb-role">{_e(role)}</span>')
    parts.append(f'<code class="cb-package-name">{_e(package.name)}</code>')
    if package.docs:
        parts.append(_link(package.docs, "Docs"))
    return (
        f'<li class="cb-package" data-package="{_e(package.name)}">'
        f"{' '.join(parts)}</li>"
    )


def _card_list(family: Family) -> str:
    rows = "\n".join(_card_row(family, p) for p in family.packages)
    return f'<ul class="cb-packages">\n{rows}\n</ul>'


def _works_with_link(package: Package) -> str:
    url = package.docs or _github(package)
    return (
        f'<a href="{_e(url)}" data-package="{_e(package.name)}">'
        f'<code class="cb-package-name">{_e(package.name)}</code></a>'
    )


def _works_with_line(family: Family) -> str:
    links = ", ".join(_works_with_link(p) for p in family.works_with)
    return f'<p class="cb-works-with">Works with: {links}</p>'


def _family_card(family: Family, root: str) -> str:
    parts = [
        f'<article class="cb-family" data-family="{_e(family.id)}">',
        f'<h3 class="cb-family-name">{_e(family.name)}</h3>',
        f'<p class="cb-family-tagline">{_e(family.tagline)}</p>',
        _card_list(family),
    ]
    if family.works_with:
        parts.append(_works_with_line(family))
    link = _link(f"{root}{family.id}/", f"About {family.name}")
    parts.append(f'<p class="cb-family-more">{link}</p>')
    parts.append("</article>")
    return "\n".join(parts)


def render_family_cards(families: Sequence[Family], *, root: str = "") -> str:
    cards = "\n".join(_family_card(f, root) for f in families)
    return f'<div class="cb-families">\n{cards}\n</div>'


def _list_entry(family: Family, package: Package) -> str:
    parts = [_name_html(family, package)]
    if package.own_name and package.role:
        parts.append(f'<span class="cb-role">{_e(package.role)}</span>')
    parts.append(f'<span class="cb-package-summary">{_e(package.summary)}</span>')
    parts.append(f'<span class="cb-package-links">{_package_links(package)}</span>')
    return (
        f'<li class="cb-package" data-package="{_e(package.name)}">'
        f"{' '.join(parts)}</li>"
    )


def _entry_list(family: Family, packages: Sequence[Package], extra: str = "") -> str:
    entries = "\n".join(_list_entry(family, p) for p in packages)
    return f'<ul class="cb-packages{extra}">\n{entries}\n</ul>'


def render_package_list(family: Family) -> str:
    parts = ['<div class="cb-package-list">', _entry_list(family, family.packages)]
    if family.works_with:
        parts.append('<p class="cb-works-with-label">Works with</p>')
        parts.append(_entry_list(family, family.works_with, " cb-works-with"))
    parts.append("</div>")
    return "\n".join(parts)


_NA_CELL = f'<td class="cb-na">{MISSING}</td>'


def _count_cell(package: Package, entry: dict, key: str, path: str) -> str:
    value = entry.get(key)
    if value is None:
        return _NA_CELL
    return f"<td>{_link(f'{_github(package)}/{path}', value)}</td>"


def _status_row(family: Family, package: Package, status: dict, compact: bool) -> str:
    entry = status.get("packages", {}).get(package.repo, {})
    version = entry.get("version")
    cells = [
        f'<th scope="row">{_name_html(family, package)}</th>',
        f"<td>{_e(version)}</td>" if version is not None else _NA_CELL,
    ]
    if not compact:
        cells.append(_count_cell(package, entry, "issues", "issues"))
        cells.append(_count_cell(package, entry, "prs", "pulls"))
    return (
        f'<tr class="cb-package" data-package="{_e(package.name)}">'
        f"{''.join(cells)}</tr>"
    )


def _status_body(
    css: str, attr: str, family: Family, title: str, rows: list[str], columns: int
) -> str:
    head = (
        f'<tr class="cb-status-group"><th scope="rowgroup" colspan="{columns}">'
        f"{_e(title)}</th></tr>"
    )
    open_tag = f'<tbody class="{css}" {attr}="{_e(family.id)}">'
    return "\n".join([open_tag, head, *rows, "</tbody>"])


def _status_group(family: Family, status: dict, compact: bool, columns: int) -> str:
    def rows(packages: Sequence[Package]) -> list[str]:
        return [_status_row(family, p, status, compact) for p in packages]

    groups = [
        _status_body(
            "cb-status-family",
            "data-status-family",
            family,
            family.name,
            rows(family.packages),
            columns,
        )
    ]
    if family.works_with:
        groups.append(
            _status_body(
                "cb-status-works-with",
                "data-status-works-with",
                family,
                "Works with",
                rows(family.works_with),
                columns,
            )
        )
    return "\n".join(groups)


def render_status(
    families: Sequence[Family], status: dict, *, compact: bool = False
) -> str:
    titles = (
        ["Package", "Version"] if compact else ["Package", "Version", "Issues", "PRs"]
    )
    variant = "compact" if compact else "full"
    head = "".join(f'<th scope="col">{title}</th>' for title in titles)
    groups = "\n".join(_status_group(f, status, compact, len(titles)) for f in families)
    parts = [
        f'<table class="cb-status cb-status-{variant}">',
        f"<thead><tr>{head}</tr></thead>",
        groups,
        "</table>",
    ]
    generated = status.get("generated")
    if generated:
        parts.append(
            f'<p class="cb-status-updated">Updated '
            f'<time datetime="{_e(generated)}">{_e(generated[:10])}</time></p>'
        )
    return "\n".join(parts)


def _license_row(package: Package) -> str:
    code = f'<code class="cb-package-name">{_e(package.name)}</code>'
    return (
        f'<tr class="cb-package" data-package="{_e(package.name)}">'
        f'<th scope="row"><a href="{_e(_github(package))}">{code}</a></th>'
        f"<td>{_e(package.license)}</td></tr>"
    )


def render_licenses(families: Sequence[Family]) -> str:
    rows = "\n".join(_license_row(p) for p in all_packages(families))
    head = '<th scope="col">Package</th><th scope="col">License</th>'
    return (
        f'<table class="cb-licenses">\n<thead><tr>{head}</tr></thead>\n{rows}\n</table>'
    )


# --- Sphinx ---

DATA_DIR = "_data"


def site_root(docname: str) -> str:
    """Relative path from the page of a document to the site root (dirhtml)."""
    parts = docname.split("/")
    if parts[-1] == "index":
        parts = parts[:-1]
    return "../" * len(parts)


class _CloudbrineDirective(SphinxDirective):
    """Base: load data files, track them as dependencies, return raw HTML."""

    def _families(self) -> tuple[Family, ...]:
        path = Path(self.env.srcdir) / DATA_DIR / "packages.yaml"
        self.env.note_dependency(str(path))
        return load_families(path)

    def _status(self) -> dict:
        path = Path(self.env.srcdir) / DATA_DIR / "status.json"
        self.env.note_dependency(str(path))
        return load_status(path)

    def _raw(self, html: str) -> list[nodes.Node]:
        return [nodes.raw("", html, format="html")]


class FamiliesDirective(_CloudbrineDirective):
    def run(self) -> list[nodes.Node]:
        families = self._families()
        root = site_root(self.env.docname)
        return self._raw(render_family_cards(families, root=root))


class PackagesDirective(_CloudbrineDirective):
    required_arguments = 1

    def run(self) -> list[nodes.Node]:
        families = self._families()
        by_id = {f.id: f for f in families}
        family_id = self.arguments[0]
        if family_id not in by_id:
            raise self.error(
                f"unknown family {family_id!r}; valid ids: {', '.join(by_id)}"
            )
        return self._raw(render_package_list(by_id[family_id]))


class StatusDirective(_CloudbrineDirective):
    option_spec: ClassVar = {"compact": directives.flag}

    def run(self) -> list[nodes.Node]:
        families, status = self._families(), self._status()
        return self._raw(
            render_status(families, status, compact="compact" in self.options)
        )


class LicensesDirective(_CloudbrineDirective):
    def run(self) -> list[nodes.Node]:
        return self._raw(render_licenses(self._families()))


def check_data(app) -> None:
    """Stop the build with one message, naming file and entry, on malformed data.

    Any exception would end in Sphinx's crash report, so the error is logged and
    the build ends with SystemExit, which Sphinx does not catch. The check runs
    once, in the main process, before any page is read.
    """
    folder = Path(app.srcdir) / DATA_DIR
    try:
        load_families(folder / "packages.yaml")
        load_status(folder / "status.json")
    except DataError as error:
        logger.error("%s", error)
        raise SystemExit(1) from None


def setup(app) -> dict:
    app.connect("builder-inited", check_data)
    app.add_directive("cloudbrine-families", FamiliesDirective)
    app.add_directive("cloudbrine-packages", PackagesDirective)
    app.add_directive("cloudbrine-status", StatusDirective)
    app.add_directive("cloudbrine-licenses", LicensesDirective)
    app.add_css_file("cloudbrine.css")
    return {"version": "1", "parallel_read_safe": True, "parallel_write_safe": True}
