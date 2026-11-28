import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "sync_settings_locales", ROOT / "scripts" / "sync_settings_locales.py")
locales = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = locales
SPEC.loader.exec_module(locales)


def write_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")


class SettingsLocaleTests(unittest.TestCase):
    def make_version(self, root: Path, params, catalog=None, firmware=None):
        version_dir = root / "bsc_settings" / "v010"
        write_json(version_dir / "params" / "system.json", params)
        write_json(version_dir / "locales" / "en.json", catalog or {})
        if firmware is not None:
            write_json(root / "bsc_firmware" / "lang" / "en_US.json", firmware)
        return version_dir

    def test_collects_nested_translatable_fields_and_unescapes_html(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            version_dir = self.make_version(root, {
                "page": [
                    {"lid": 6, "label": "Eintr&#228;ge", "help": "Hilfe", "unit": "h"},
                    {"label": "Ohne Lid"},
                ]
            })

            occurrences = locales.collect_occurrences(version_dir / "params")

            self.assertEqual(
                [(item.field, item.source, item.lid) for item in occurrences],
                [("label", "Einträge", 6), ("help", "Hilfe", 6),
                 ("unit", "h", 6), ("label", "Ohne Lid", None)],
            )

    def test_missing_entries_are_added_with_marker_without_firmware_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            version_dir = self.make_version(
                Path(tmp),
                {"lid": 1, "label": "Neue Einstellung"},
                {},
            )
            occurrences = locales.collect_occurrences(version_dir / "params")
            catalog = {}
            missing = locales.missing_entries(occurrences, catalog)

            added = locales.add_missing(catalog, missing, {})

            self.assertEqual(added, ["Neue Einstellung"])
            self.assertEqual(catalog["Neue Einstellung"],
                             "[TODO] Neue Einstellung")

    def test_missing_entries_prefill_firmware_text_and_keep_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            version_dir = self.make_version(
                Path(tmp),
                {"page": [
                    {"lid": 1, "label": "Begrüßung"},
                    {"lid": 2, "label": "Device Name"},
                ]},
                {},
                {"texts-settings": {
                    "1": {"label": "Greeting"},
                    "2": {"label": "Device Name"},
                }},
            )
            firmware = locales.load_firmware_lang(Path(tmp) / "bsc_firmware")
            occurrences = locales.collect_occurrences(version_dir / "params")
            catalog = {}
            missing = locales.missing_entries(occurrences, catalog)

            locales.add_missing(catalog, missing, firmware)

            self.assertEqual(catalog["Begrüßung"], "[TODO] Greeting")
            self.assertEqual(catalog["Device Name"], "Device Name")

    def test_existing_translation_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            version_dir = self.make_version(
                Path(tmp),
                {"lid": 1, "label": "Neue Einstellung"},
                {"Neue Einstellung": "Existing translation"},
            )
            occurrences = locales.collect_occurrences(version_dir / "params")
            catalog = {"Neue Einstellung": "Existing translation"}
            missing = locales.missing_entries(occurrences, catalog)

            added = locales.add_missing(catalog, missing, {})

            self.assertEqual(added, [])
            self.assertEqual(catalog["Neue Einstellung"], "Existing translation")

    def test_shadowed_general_entry_is_reported_but_not_pruned(self):
        with tempfile.TemporaryDirectory() as tmp:
            version_dir = self.make_version(
                Path(tmp),
                {"page": [
                    {"lid": 1, "label": "Benutzer"},
                    {"lid": 2, "label_entry": "Benutzer"},
                ]},
                {
                    "Benutzer": "Users",
                    "label:Benutzer": "User area",
                    "label_entry:Benutzer": "User",
                },
            )
            occurrences = locales.collect_occurrences(version_dir / "params")
            catalog = locales.load_catalog(version_dir / "locales" / "en.json")

            self.assertEqual(locales.shadowed_keys(catalog, occurrences), ["Benutzer"])
            self.assertEqual(locales.orphan_keys(catalog, occurrences), [])
            self.assertEqual(locales.prune_orphans(catalog, occurrences), [])
            self.assertIn("Benutzer", catalog)

    def test_prune_removes_only_orphans(self):
        with tempfile.TemporaryDirectory() as tmp:
            version_dir = self.make_version(
                Path(tmp),
                {"lid": 1, "label": "Aktuell"},
                {"Aktuell": "Current", "Alt": "Old"},
            )
            occurrences = locales.collect_occurrences(version_dir / "params")
            catalog = locales.load_catalog(version_dir / "locales" / "en.json")

            removed = locales.prune_orphans(catalog, occurrences)

            self.assertEqual(removed, ["Alt"])
            self.assertEqual(catalog, {"Aktuell": "Current"})

    def test_check_fails_on_marker_and_passes_without_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            version_dir = self.make_version(
                root,
                {"lid": 1, "label": "Neu"},
                {"Neu": "[TODO] New", "Fertig": "Done"},
            )

            output = io.StringIO()
            with redirect_stdout(output):
                result = locales.run_check(root, "v010")

            self.assertEqual(result, 1)
            self.assertIn("[TODO] New", output.getvalue())

            write_json(version_dir / "locales" / "en.json",
                       {"Neu": "New", "Fertig": "Done"})
            output = io.StringIO()
            with redirect_stdout(output):
                result = locales.run_check(root, "v010")

            self.assertEqual(result, 0)
            self.assertIn("ohne [TODO]-Marker", output.getvalue())

    def test_firmware_diff_reports_existing_deviation(self):
        with tempfile.TemporaryDirectory() as tmp:
            version_dir = self.make_version(
                Path(tmp),
                {"lid": 1, "label": "WLAN"},
                {"WLAN": "Wi-Fi"},
                {"texts-settings": {"1": {"label": "WIFI"}}},
            )
            firmware = locales.load_firmware_lang(Path(tmp) / "bsc_firmware")
            occurrences = locales.collect_occurrences(version_dir / "params")
            catalog = locales.load_catalog(version_dir / "locales" / "en.json")

            differences = locales.firmware_differences(catalog, occurrences, firmware)

            self.assertEqual(len(differences), 1)
            self.assertEqual(differences[0].lookup, "WLAN")
            self.assertEqual(differences[0].docs, "Wi-Fi")
            self.assertEqual(differences[0].firmware, "WIFI")

    def test_write_catalog_is_sorted_and_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "en.json"
            catalog = {"Zebra": "Zebra", "Überwachung": "Monitoring", "Alpha": "Alpha"}

            locales.write_catalog(path, catalog)
            first = path.read_text(encoding="utf-8")
            locales.write_catalog(path, catalog)

            self.assertEqual(path.read_text(encoding="utf-8"), first)
            self.assertEqual(list(json.loads(first)), ["Alpha", "Zebra", "Überwachung"])
            self.assertIn("Überwachung", first)

    def test_real_catalog_has_no_markers(self):
        catalog = locales.load_catalog(
            ROOT / "bsc_settings" / "v010" / "locales" / "en.json")

        self.assertEqual(locales.marker_entries(catalog), [])

    def test_real_catalog_covers_all_snapshot_texts(self):
        occurrences = locales.collect_occurrences(
            ROOT / "bsc_settings" / "v010" / "params")
        catalog = locales.load_catalog(
            ROOT / "bsc_settings" / "v010" / "locales" / "en.json")

        self.assertEqual(locales.missing_entries(occurrences, catalog), {})


if __name__ == "__main__":
    unittest.main()
