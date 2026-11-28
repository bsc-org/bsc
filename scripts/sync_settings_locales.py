#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pflege des englischen Settings-Textkatalogs der BSC-Doku.

Der Katalog `bsc_settings/<version>/locales/en.json` enthält die englischen
Anzeigetexte für die gerenderten ```bsc-settings```-Blöcke. Die deutschen
Ausgangstexte stammen aus dem Parametersnapshot
`bsc_settings/<version>/params`.

Das Script:
- ermittelt die tatsächlich benötigten Katalogeinträge,
- meldet fehlende, verwaiste und verdeckte Einträge,
- ergänzt fehlende Einträge mit sichtbarem [TODO]-Marker,
- entfernt auf Wunsch eindeutig verwaiste Einträge,
- prüft, ob noch [TODO]-Marker vorhanden sind,
- vergleicht vorhandene Übersetzungen mit dem Firmware-Sprachfile.

Nur Python-Stdlib, kein Netzwerkzugriff.

Aufruf:
    python3 scripts/sync_settings_locales.py --version v010
    python3 scripts/sync_settings_locales.py --version v010 --write
    python3 scripts/sync_settings_locales.py --version v010 --prune
    python3 scripts/sync_settings_locales.py --check
    python3 scripts/sync_settings_locales.py --version v010 --firmware-diff
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

# Repo-Root der Doku (components/bsc) – Ort dieses Scripts ist scripts/
REPO_ROOT = Path(__file__).resolve().parent.parent

# Felder, die der Renderer in den Settings-Blöcken übersetzt.
TRANSLATABLE_KEYS = {"label", "label_entry", "help", "l", "unit", "placeholder"}

# Sichtbarer Marker für noch nicht übersetzte bzw. noch nicht geprüfte Texte.
TODO_MARKER = "[TODO]"

DEFAULT_FIRMWARE_PATH = REPO_ROOT.parent / "bsc_firmware"
VERSION_RE = re.compile(r"^[A-Za-z0-9._-]+$")
# Reine Zahlen-/Einheiten-Texte brauchen keine Übersetzung und erhalten
# deshalb auch ohne Firmware-Quelle keinen TODO-Marker.
TECHNICAL_RE = re.compile(r"^[\d\s.,%°+\-–/()]+$")


def log(msg):
    print(msg)


def warn(msg):
    print(f"WARNUNG: {msg}")


@dataclass(frozen=True)
class Occurrence:
    """Ein übersetzbares Textvorkommen im Parametersnapshot."""

    field: str
    source: str
    lid: int | None
    location: str


@dataclass(frozen=True)
class FirmwareDifference:
    """Abweichung zwischen Doku-Katalog und Firmware-Sprachfile."""

    lookup: str
    docs: str
    firmware: str
    location: str


@dataclass
class VersionResult:
    """Gesammelte Ergebnisse für eine Doku-Version."""

    version: str
    catalog_path: Path
    catalog_count: int = 0
    occurrence_count: int = 0
    missing: dict[str, list[Occurrence]] = field(default_factory=dict)
    orphans: list[str] = field(default_factory=list)
    shadowed: list[str] = field(default_factory=list)
    added: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    firmware_differences: list[FirmwareDifference] = field(default_factory=list)


def load_catalog(path: Path) -> dict[str, str]:
    """Lädt einen Locale-Katalog und prüft das erwartete JSON-Format."""
    if not path.is_file():
        warn(f"Locale-Katalog fehlt und wird als leer behandelt: {path}")
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not all(
            isinstance(key, str) and isinstance(value, str)
            for key, value in data.items()):
        raise ValueError(f"Ungültiger Locale-Katalog: {path}")
    return data


def write_catalog(path: Path, catalog: dict[str, str]):
    """Schreibt den Katalog deterministisch (sortiert, UTF-8, 2 Leerzeichen)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(catalog, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    path.write_text(text, encoding="utf-8")


def load_firmware_lang(firmware_path: Path) -> dict:
    """Lädt das englische Firmware-Sprachfile, falls vorhanden."""
    path = firmware_path / "lang" / "en_US.json"
    if not path.is_file():
        warn(f"Firmware-Sprachfile nicht gefunden: {path}")
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        warn(f"Firmware-Sprachfile hat unerwartetes Format: {path}")
        return {}
    return data


def iter_params(params_dir: Path):
    """Liefert alle Parameter-JSONs unterhalb des Snapshots."""
    for path in sorted(params_dir.rglob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            warn(f"Parameterdatei kann nicht gelesen werden: {path}: {exc}")
            continue
        yield path, data


def collect_occurrences(params_dir: Path) -> list[Occurrence]:
    """Sammelt alle übersetzbaren Textvorkommen aus dem Parametersnapshot."""
    occurrences: list[Occurrence] = []

    def walk(node, location: str):
        if isinstance(node, list):
            for index, value in enumerate(node):
                walk(value, f"{location}[{index}]")
            return
        if not isinstance(node, dict):
            return

        lid = node.get("lid")
        if not isinstance(lid, int):
            lid = None

        for key, value in node.items():
            if key in TRANSLATABLE_KEYS and isinstance(value, str) and value.strip():
                occurrences.append(Occurrence(
                    field=key,
                    source=html.unescape(value),
                    lid=lid,
                    location=f"{location}.{key}" if location else key,
                ))
            else:
                walk(value, f"{location}.{key}" if location else key)

    for path, data in iter_params(params_dir):
        walk(data, path.name)
    return occurrences


def lookup_for(occurrence: Occurrence, catalog: dict[str, str]) -> str:
    """Ermittelt den Katalogeintrag, den der Renderer für dieses Vorkommen nutzt."""
    override = f"{occurrence.field}:{occurrence.source}"
    return override if override in catalog else occurrence.source


def missing_entries(occurrences: list[Occurrence],
                    catalog: dict[str, str]) -> dict[str, list[Occurrence]]:
    """Gruppiert Vorkommen, für die weder Quelltext noch Override existiert."""
    missing: dict[str, list[Occurrence]] = {}
    for occurrence in occurrences:
        override = f"{occurrence.field}:{occurrence.source}"
        if override in catalog or occurrence.source in catalog:
            continue
        missing.setdefault(occurrence.source, []).append(occurrence)
    return missing


def orphan_keys(catalog: dict[str, str], occurrences: list[Occurrence]) -> list[str]:
    """Liefert Katalogeinträge, die in keinem Parameter mehr vorkommen."""
    sources = {occurrence.source for occurrence in occurrences}
    overrides = {
        f"{occurrence.field}:{occurrence.source}"
        for occurrence in occurrences
    }
    return sorted(
        key for key in catalog
        if key not in sources and key not in overrides
    )


def shadowed_keys(catalog: dict[str, str], occurrences: list[Occurrence]) -> list[str]:
    """Liefert allgemeine Einträge, die nur durch Overrides verdeckt werden."""
    selected = {lookup_for(occurrence, catalog) for occurrence in occurrences}
    sources = {occurrence.source for occurrence in occurrences}
    return sorted(
        key for key in catalog
        if key in sources and key not in selected
    )


def firmware_value(lang: dict, lid: int | None, key: str) -> str | None:
    """Sucht den englischen Firmware-Text zu lid und Feld."""
    if not isinstance(lid, int) or not lang:
        return None

    candidates = [key]
    if key == "label_entry":
        candidates.append("label")
    elif key == "l":
        candidates.extend(["l", "label"])

    for section in ("texts-settings", "texts-menu"):
        entry = lang.get(section, {}).get(str(lid))
        if not isinstance(entry, dict):
            continue
        for candidate in candidates:
            value = entry.get(candidate)
            if isinstance(value, str) and value.strip():
                return value
    return None


def firmware_for_occurrences(occurrences: list[Occurrence],
                             lang: dict) -> tuple[str | None, list[str]]:
    """Ermittelt den passenden Firmware-Text für eine Gruppe von Vorkommen."""
    values: list[str] = []
    for occurrence in occurrences:
        value = firmware_value(lang, occurrence.lid, occurrence.field)
        if value is not None:
            values.append(value)
    if not values:
        return None, []
    unique = sorted(set(values))
    return unique[0], unique


def add_missing(catalog: dict[str, str],
                missing: dict[str, list[Occurrence]],
                lang: dict) -> list[str]:
    """Ergänzt fehlende Einträge, ohne vorhandene Übersetzungen zu ändern."""
    added: list[str] = []
    for source in sorted(missing):
        occurrences = missing[source]
        firmware_text, values = firmware_for_occurrences(occurrences, lang)
        if len(values) > 1:
            warn(f"Mehrere Firmware-Texte für {source!r}: {values!r}; "
                 f"verwendet wird {firmware_text!r}")

        if firmware_text is None:
            value = source if TECHNICAL_RE.fullmatch(source) else f"{TODO_MARKER} {source}"
        elif firmware_text == source:
            value = source
        else:
            value = f"{TODO_MARKER} {firmware_text}"

        catalog[source] = value
        added.append(source)
    return added


def prune_orphans(catalog: dict[str, str],
                  occurrences: list[Occurrence]) -> list[str]:
    """Entfernt eindeutig verwaiste Einträge; verdeckte Einträge bleiben."""
    removed = orphan_keys(catalog, occurrences)
    for key in removed:
        del catalog[key]
    return removed


def strip_marker(value: str) -> str:
    """Entfernt einen führenden TODO-Marker für Vergleichszwecke."""
    if value.startswith(TODO_MARKER):
        return value[len(TODO_MARKER):].lstrip()
    return value


def marker_entries(catalog: dict[str, str]) -> list[tuple[str, str]]:
    """Liefert alle Einträge, deren Wert mit dem TODO-Marker beginnt."""
    return sorted(
        (key, value)
        for key, value in catalog.items()
        if value.startswith(TODO_MARKER)
    )


def firmware_differences(catalog: dict[str, str],
                         occurrences: list[Occurrence],
                         lang: dict) -> list[FirmwareDifference]:
    """Vergleicht vorhandene Doku-Texte mit dem Firmware-Sprachfile."""
    differences: dict[str, FirmwareDifference] = {}
    for occurrence in occurrences:
        firmware_text = firmware_value(lang, occurrence.lid, occurrence.field)
        if firmware_text is None:
            continue
        lookup = lookup_for(occurrence, catalog)
        docs_value = catalog.get(lookup)
        if docs_value is None:
            continue
        docs_value = strip_marker(docs_value)
        if docs_value == firmware_text:
            continue
        differences.setdefault(
            lookup,
            FirmwareDifference(
                lookup=lookup,
                docs=docs_value,
                firmware=firmware_text,
                location=occurrence.location,
            ),
        )
    return sorted(differences.values(), key=lambda difference: difference.lookup)


def find_versions(root: Path, version: str | None) -> list[Path]:
    """Liefert die zu bearbeitenden Versionsverzeichnisse."""
    base = root / "bsc_settings"
    if version:
        if not VERSION_RE.fullmatch(version):
            raise ValueError(f"Ungültiger Versionsname: {version!r}")
        path = base / version
        if not path.is_dir():
            raise FileNotFoundError(f"Versionsverzeichnis nicht gefunden: {path}")
        return [path]
    if not base.is_dir():
        return []
    return sorted(
        path for path in base.iterdir()
        if path.is_dir() and (path / "params").is_dir()
    )


def process_version(version_dir: Path,
                    firmware_lang: dict,
                    write: bool,
                    prune: bool,
                    show_firmware_diff: bool) -> VersionResult:
    """Führt Bericht und optionale Schreiboperationen für eine Version aus."""
    version = version_dir.name
    catalog_path = version_dir / "locales" / "en.json"
    result = VersionResult(version=version, catalog_path=catalog_path)

    catalog = load_catalog(catalog_path)
    occurrences = collect_occurrences(version_dir / "params")

    result.catalog_count = len(catalog)
    result.occurrence_count = len(occurrences)
    result.missing = missing_entries(occurrences, catalog)
    result.orphans = orphan_keys(catalog, occurrences)
    result.shadowed = shadowed_keys(catalog, occurrences)

    log(f"=== {version} ===")
    log(f"Katalog: {result.catalog_count} Einträge | "
        f"Textvorkommen: {result.occurrence_count}")
    log(f"Fehlend: {len(result.missing)} | "
        f"Verwaist: {len(result.orphans)} | "
        f"Verdeckt: {len(result.shadowed)} | "
        f"Marker: {len(marker_entries(catalog))}")

    for source in sorted(result.missing):
        log(f"  FEHLT: {source!r}")
    for key in result.orphans:
        log(f"  VERWAIST: {key!r}")
    for key in result.shadowed:
        log(f"  VERDECKT: {key!r}")

    if write and result.missing:
        result.added = add_missing(catalog, result.missing, firmware_lang)
        log(f"Ergänzt: {len(result.added)}")
        for source in result.added:
            log(f"  ERGÄNZT: {source!r}")

    if prune and result.orphans:
        result.removed = prune_orphans(catalog, occurrences)
        log(f"Entfernt: {len(result.removed)}")
        for key in result.removed:
            log(f"  ENTFERNT: {key!r}")

    if result.added or result.removed:
        write_catalog(catalog_path, catalog)

    markers = marker_entries(catalog)
    if markers:
        log(f"Offene Marker: {len(markers)}")
        for key, value in markers:
            log(f"  TODO: {key!r} -> {value!r}")

    if show_firmware_diff:
        result.firmware_differences = firmware_differences(
            catalog, occurrences, firmware_lang)
        log(f"Firmware-Abweichungen: {len(result.firmware_differences)}")
        for difference in result.firmware_differences:
            log(f"  {difference.lookup!r}")
            log(f"    Doku:     {difference.docs!r}")
            log(f"    Firmware: {difference.firmware!r}")
            log(f"    Stelle:   {difference.location}")

    return result


def run_check(root: Path, version: str | None) -> int:
    """Prüft alle Locale-Kataloge auf verbliebene TODO-Marker."""
    versions = find_versions(root, version)
    if not versions:
        print("FEHLER: Keine Versionsverzeichnisse gefunden.")
        return 1

    problems: list[tuple[Path, str, str]] = []
    checked = 0
    for version_dir in versions:
        locale_dir = version_dir / "locales"
        for path in sorted(locale_dir.glob("*.json")):
            checked += 1
            catalog = load_catalog(path)
            for key, value in marker_entries(catalog):
                problems.append((path, key, value))

    if problems:
        for path, key, value in problems:
            print(f"FEHLER: {path}: {key!r} -> {value!r}")
        print(f"{len(problems)} Eintrag/Einträge enthalten noch {TODO_MARKER}.")
        return 1

    print(f"OK: {checked} Locale-Katalog(e) ohne {TODO_MARKER}-Marker.")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Pflege des englischen Settings-Textkatalogs der BSC-Doku")
    parser.add_argument("--version", help="Doku-Version, z.B. v010 (leer = alle)")
    parser.add_argument("--firmware-path", type=Path, default=DEFAULT_FIRMWARE_PATH,
                        help=f"Pfad zur Firmware (Default: {DEFAULT_FIRMWARE_PATH})")
    parser.add_argument("--write", action="store_true",
                        help="Fehlende Einträge mit TODO-Marker ergänzen")
    parser.add_argument("--prune", action="store_true",
                        help="Eindeutig verwaiste Einträge entfernen")
    parser.add_argument("--check", action="store_true",
                        help="Nur prüfen, ob noch TODO-Marker vorhanden sind")
    parser.add_argument("--firmware-diff", action="store_true",
                        help="Abweichungen zum Firmware-Sprachfile anzeigen")
    args = parser.parse_args(argv)

    if args.check:
        if args.write or args.prune or args.firmware_diff:
            parser.error("--check kann nicht mit --write, --prune oder "
                         "--firmware-diff kombiniert werden.")
        return run_check(REPO_ROOT, args.version)

    versions = find_versions(REPO_ROOT, args.version)
    if not versions:
        print("FEHLER: Keine Versionsverzeichnisse gefunden.")
        return 1

    firmware_lang = load_firmware_lang(args.firmware_path)
    for version_dir in versions:
        process_version(
            version_dir=version_dir,
            firmware_lang=firmware_lang,
            write=args.write,
            prune=args.prune,
            show_firmware_diff=args.firmware_diff,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
