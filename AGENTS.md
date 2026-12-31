# Repository guidance

## Dokumentation aktualisieren

- Deutsch ist die Ausgangsfassung. Erst die deutsche Doku ändern und den Stand
  zur Prüfung vorlegen; die englische Prosa erst nach ausdrücklicher
  Bestätigung übersetzen.
- Aufträge einordnen:
  - **Funktion aktualisieren/erweitern/überarbeiten:** Zuerst die Firmware
    unter `../bsc_firmware` prüfen. Maßgeblich sind Implementierung,
    `params/*.json`, `include/settings/WebSettings.h`, `include/defines.h`
    und bei UI-Texten `lang/en_US.json`.
  - **Nur Formulierung/Formatierung:** Keine Firmware-Prüfung nötig.
  - **Unklar oder gemischt:** Wie einen funktionalen Auftrag behandeln oder
    vorher nachfragen.
- Widersprechen sich Doku und Firmware, gilt die Firmware. Den Widerspruch
  melden und nicht stillschweigend die Doku als Quelle verwenden.
- Bei funktionalen Änderungen prüfen, ob der Snapshot
  `bsc_settings/<version>/params` gegenüber der Firmware veraltet ist. Das
  melden; den Sync nur nach ausdrücklicher Anweisung ausführen.
- In der Phase-1-Zusammenfassung den geprüften Firmware-Stand (Tag/Commit)
  und die relevanten Dateien nennen.
- Keine Commits oder Pushes ohne ausdrückliche Anweisung.

## Zweisprachige Doku

- Zu jeder deutschen Markdown-Datei gehört eine englische Datei daneben:
  `hardware.md` und `hardware.en.md`, auch in Unterordnern.
- Links zu Doku-Seiten ohne Sprachsuffix schreiben, z. B.
  `hardware.md#bsc-display`.
- Bestehende Anker in Übersetzungen mit `{#bisheriger-anker}` erhalten.
- `bsc-settings`-Blöcke und ihre Selektoren exakt übernehmen.
- Neue oder geänderte Seiten benötigen eine englische Gegenstelle, sonst
  bricht der Build ab.
- Weitere Konventionen stehen in `DEVELOPMENT.md`.

## Englischer Settings-Katalog

- Der Katalog `bsc_settings/<version>/locales/en.json` übersetzt die
  Anzeigetexte der gerenderten `bsc-settings`-Blöcke.
- Langfristig ist das Firmware-Sprachfile `../bsc_firmware/lang/en_US.json`
  maßgeblich. Bestehende Abweichungen werden nicht automatisch
  überschrieben, sondern bei Bedarf mit `--firmware-diff` gemeldet und
  später bereinigt.
- Fehlende Einträge werden mit sichtbarem `[TODO]`-Marker ergänzt. Der Agent
  übersetzt bzw. prüft sie und entfernt den Marker.
- Werkzeug:

  ```bash
  # Bericht: fehlende, verwaiste, verdeckte Einträge und offene Marker
  python3 scripts/sync_settings_locales.py --version v010

  # Fehlende Einträge mit [TODO] ergänzen
  python3 scripts/sync_settings_locales.py --version v010 --write

  # Eindeutig verwaiste Einträge entfernen
  python3 scripts/sync_settings_locales.py --version v010 --prune

  # Abweichungen zum Firmware-Sprachfile anzeigen
  python3 scripts/sync_settings_locales.py --version v010 --firmware-diff

  # CI-Prüfung: kein [TODO]-Marker mehr enthalten
  python3 scripts/sync_settings_locales.py --check
  ```

- `--write` und `--prune` sind getrennt und werden nur nach Freigabe
  ausgeführt. `--write` überschreibt keine vorhandenen Einträge.
- Die CI bricht ab, solange ein `[TODO]`-Marker vorhanden ist.

## Prüfungen

```bash
.venv/bin/python -m unittest discover -s tests
.venv/bin/mkdocs build --clean --strict
.venv/bin/python hooks/i18n.py site
```

Die CI führt diese Prüfungen ebenfalls aus.
