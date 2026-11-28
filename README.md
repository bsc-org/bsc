# Battery Safety Controller

[Hier](https://bsc-org.github.io/bsc) gehts zur Dokumentation des Battery Safety Controllers.

## Lokal bauen und prüfen

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests
.venv/bin/mkdocs build --strict
.venv/bin/python hooks/i18n.py site
./serve.sh
```

Nach Änderungen an den Abhängigkeiten `pip install -r requirements.txt` auch in einer vorhandenen virtuellen Umgebung erneut ausführen.

## Deutsche und englische Dokumentation

Deutsch bleibt unter den bisherigen URLs; Englisch liegt unter `/en/`. Der Sprachschalter führt zur entsprechenden Seite. Es gibt keine automatische Weiterleitung anhand der Browsersprache.

- Zu jeder deutschen Markdown-Datei gehört eine englische Datei daneben: `hardware.md` und `hardware.en.md`, auch in Unterordnern.
- Links zu Dokumentationsseiten weiterhin ohne Sprachsuffix schreiben, z. B. `hardware.md#bsc-display`. Das i18n-Plugin wählt die richtige Fassung.
- Bestehende Anker in Übersetzungen mit `{#bisheriger-anker}` erhalten. Bei neuen Querverweisen immer beide Sprachfassungen prüfen.
- Gemeinsame Bilder, Downloads und Demo bleiben unverändert. Sprachabhängige Grafiken können ein `.en`-Suffix erhalten; der Markdown-Link bleibt ohne Sprachsuffix.
- `bsc-settings`-Blöcke und ihre Selektoren exakt übernehmen. Der Renderer übersetzt Anzeigetexte erst nach der Auswahl anhand der Seitensprache. Der vollständige englische Textkatalog liegt versioniert unter `bsc_settings/v010/locales/en.json`; Zahlen und technische Namen sind dort bewusst unverändert erfasst. Fehlende Einträge verhindern den Build. Parameter-IDs, Defaults und Optionswerte werden nicht übersetzt. Original-Screenshots und die eingebettete Demo bleiben eigenständige Oberflächen.
- Feldspezifische Katalogeinträge wie `label_entry:Benutzer` haben Vorrang vor der allgemeinen Übersetzung von `Benutzer`, z. B. für „Users“ als Bereich und „User 1“ als einzelne Instanz.
- Erst den englischen Text gegen das Original prüfen, dann technische Werte, Schutz-/Warnhinweise und Beispiele gegenlesen und schließlich den Strict-Build sowie die Linkprüfung ausführen. Die CI führt beide technischen Prüfungen ebenfalls aus.

Der Build erlaubt gemeinsame Assets über den i18n-Fallback. Der zusätzliche Hook bricht dennoch ab, sobald eine englische Markdown-Datei fehlt oder Settings-Selektoren abweichen. Die Linkprüfung kontrolliert alle 64 Doku-Ausgabeseiten, lokale Ziele, Sprungmarken und seitengleiche Sprachwechsel. Neue, noch nicht committete Seiten erhalten vom Datumsplugin vorübergehend das Build-Datum; nach dem Commit wird ihre Git-Historie verwendet.

## Dokumentation aktualisieren

- **Funktionale Änderungen** (Funktion aktualisieren, erweitern oder überarbeiten): Zuerst die Firmware unter `../bsc_firmware` prüfen. Maßgeblich sind Implementierung, `params/*.json`, `include/settings/WebSettings.h`, `include/defines.h` und bei UI-Texten `lang/en_US.json`. Widersprechen sich Doku und Firmware, gilt die Firmware; den Widerspruch melden und nicht stillschweigend die alte Doku fortschreiben.
- **Reine Formulierungs- oder Formatierungsänderungen**: Die Firmware muss nicht geprüft werden. Wenn dabei eine technische Aussage (Default, Grenzwert, Verhalten) geändert würde, ist es kein reiner Formulierungsauftrag mehr.
- **Zweisprachiger Ablauf**: Zuerst die deutsche Fassung ändern und zur Prüfung vorlegen. Die englische Prosa erst nach ausdrücklicher Bestätigung übersetzen.
- **Phase 1 (Deutsch)**: Nur deutsche `*.md` inhaltlich ändern. Technisch notwendige Anpassungen an der englischen Seite sind erlaubt: identische `bsc-settings`-Blöcke, eine englische Gegenstelle für neue Seiten und fehlende Einträge in `bsc_settings/<version>/locales/en.json` mit `[TODO]`-Marker. Danach `.venv/bin/mkdocs build --strict` ausführen; der Marker-Check bleibt in dieser Phase bewusst offen.
- **Phase 2 (Englisch)**: Übersetzen, Anker `{#...}` erhalten, Links ohne Sprachsuffix schreiben, `bsc-settings`-Blöcke exakt übernehmen und alle `[TODO]`-Marker abarbeiten. Danach die Prüfungen aus „Lokal bauen und prüfen“ ausführen.

Bei funktionalen Änderungen prüfen, ob der Snapshot `bsc_settings/<version>/params` gegenüber der Firmware veraltet ist. Das melden; den Sync nur nach ausdrücklicher Anweisung ausführen.

### Englischer Settings-Katalog

Der Katalog `bsc_settings/<version>/locales/en.json` übersetzt die Anzeigetexte der gerenderten `bsc-settings`-Blöcke. Er wird mit `scripts/sync_settings_locales.py` gepflegt:

```bash
# Bericht: fehlende, verwaiste, verdeckte Einträge und offene Marker
python3 scripts/sync_settings_locales.py --version v010

# Fehlende Einträge mit [TODO] ergänzen; vorhandene Übersetzungen bleiben unverändert
python3 scripts/sync_settings_locales.py --version v010 --write

# Eindeutig verwaiste Einträge entfernen
python3 scripts/sync_settings_locales.py --version v010 --prune

# Abweichungen zum Firmware-Sprachfile anzeigen
python3 scripts/sync_settings_locales.py --version v010 --firmware-diff

# Prüfen, ob noch [TODO]-Marker vorhanden sind
python3 scripts/sync_settings_locales.py --check
```

`--write` und `--prune` sind getrennt und werden nur nach Freigabe ausgeführt. `--write` überschreibt keine vorhandenen Einträge und bevorzugt englische Firmware-Texte aus `../bsc_firmware/lang/en_US.json`. `--prune` löscht nur Einträge, die in keinem Parameter mehr vorkommen; verdeckte Einträge bleiben erhalten. Die CI bricht ab, solange ein `[TODO]`-Marker enthalten ist.

Langfristig ist das Firmware-Sprachfile die maßgebliche Quelle für englische UI-Begriffe. Bestehende Abweichungen werden nicht automatisch überschrieben, sondern mit `--firmware-diff` gemeldet und später bereinigt.

### Settings-Sync

Der Sync der Firmware-Parameter, Typ-Zuordnung, Gruppengrößen und des WebApp-CSS erfolgt nur auf ausdrückliche Anweisung:

```bash
python3 scripts/sync_bsc_settings.py --version v010
```

Das Script nutzt standardmäßig `../bsc_fw_insider` und `../bsc_fw_insider_webapp` und fällt auf `../bsc_firmware` bzw. `../bsc_firmware_webapp` zurück, wenn die Insider-Repos nicht vorhanden sind. Nach dem Sync den Locale-Bericht ausführen und `--write`/`--prune` getrennt und erst nach Bestätigung anwenden.

Die Veröffentlichungsadresse ist `https://bsc-org.github.io/bsc/`. Bei abweichendem Deployment die `site_url` in `mkdocs.yml` und den Prüfparameter `--base-path` entsprechend anpassen.

