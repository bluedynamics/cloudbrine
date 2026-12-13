"""Package data and naming rule for the cloudbrine.org site."""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import yaml


class DataError(ValueError):
    """The package data file is malformed."""


@dataclass(frozen=True)
class Package:
    name: str
    repo: str
    license: str
    summary: str
    role: str | None = None
    own_name: bool = False
    pypi: str | None = None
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
PACKAGE_OPTIONAL = ("role", "own_name", "pypi", "docs", "docs_in")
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


def _build_docs_in(items: object, label: str) -> tuple[tuple[str, str], ...]:
    _require(items, list, f"{label}: docs_in")
    for item in items:
        _require(item, dict, f"{label}: docs_in item")
        _check_keys(item, ("title", "url"), (), f"{label}: docs_in item")
    return tuple((item["title"], item["url"]) for item in items)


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
    if in_works_with and entry.get("role"):
        raise DataError(f"{label}: works_with entries have no role")
    if entry.get("own_name") and not entry.get("role"):
        raise DataError(f"{label}: own_name requires a role")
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


def load_families(path: Path) -> tuple[Family, ...]:
    data = yaml.safe_load(path.read_text())
    if not isinstance(data, dict) or "families" not in data:
        raise DataError(f"{path}: missing key 'families'")
    _require(data["families"], list, f"{path}: families")
    seen_ids: set[str] = set()
    seen_names: set[str] = set()
    return tuple(_build_family(f, seen_ids, seen_names) for f in data["families"])


def all_packages(families: Sequence[Family]) -> tuple[Package, ...]:
    return tuple(p for f in families for p in (*f.packages, *f.works_with))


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
