import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from main import MARKER, ROOT, find_registry, run
from metadata import SLOTS, load_profile
from planner import choose_mapping


class EnablementTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.out = self.work / "out"
        self.fixture = ROOT / "examples/micron.json"
        self.doc = json.loads(self.fixture.read_text())

    def save_input(self):
        path = self.work / "input.json"
        path.write_text(json.dumps(self.doc))
        return path

    def test_patch_applies_to_baseline_and_readback_passes(self):
        result = run(self.fixture, self.out)
        trace = json.loads((result / "trace.json").read_text())
        self.assertEqual(trace["verified"], [{"model": "SIM-A", "checked_fields": 8},
                                             {"model": "SIM-B", "checked_fields": 8}])
        self.assertEqual(trace["sources"]["timing.tWP"][0]["page"], 2)
        self.assertEqual(trace["location"]["file"], "firmware/registry.cpp")
        diff = (result / "enablement.patch").read_text()
        self.assertIn('{"min", 20.0, "demo-mode-B"}', diff)
        subprocess.run(["git", "apply", "--check", result / "enablement.patch"], cwd=ROOT, check=True)

    def test_uses_input_commands_even_when_they_change(self):
        self.doc["fields"]["command.read"] = {
            "value": ["0xFE"], "sources": [{"page": 4, "quote": "command.read = 0xFE"}]}
        result = run(self.save_input(), self.out)
        self.assertIn("{0xFE}", (result / "enablement.patch").read_text())

    def test_missing_evidence(self):
        self.doc["fields"]["command.erase"]["sources"] = []
        with self.assertRaisesRegex(ValueError, "command.erase: missing page evidence"):
            run(self.save_input(), self.out)
        self.assertFalse(self.out.exists())

    def test_invalid_metadata(self):
        for key, value in [("command.read", ["0x100"]), ("timing.tWP", {"bound": "min", "ns": -1}),
                           ("vendor", "line1\nline2")]:
            with self.subTest(key=key):
                entry = self.doc["fields"][key]
                original = entry["value"]
                entry["value"] = value
                with self.assertRaises(ValueError):
                    load_profile(self.save_input())
                entry["value"] = original

    def test_duplicate_model(self):
        with self.assertRaisesRegex(ValueError, "already present"):
            run(ROOT / "examples/samsung.json", self.out)
        self.assertFalse(self.out.exists())

    def test_missing_and_ambiguous_insertion_points(self):
        for count in (0, 2):
            with self.subTest(count=count):
                (self.work / "registry.cpp").write_text(MARKER * count)
                with self.assertRaisesRegex(ValueError, "insertion point"):
                    find_registry(self.work)

    def test_compiled_readback_detects_incorrect_generated_value(self):
        from main import render_entry
        correct = render_entry(SLOTS, load_profile(self.fixture)[0])
        with patch("main.render_entry", return_value=correct.replace('"min", 20.0', '"min", 21.0')):
            with self.assertRaisesRegex(ValueError, r"timing.tWP"):
                run(self.fixture, self.out)
        self.assertFalse(self.out.exists())

    def test_local_model_tool_call_contract(self):
        for field in ("command.read", "command.erase"):
            with self.subTest(field=field):
                mapping = dict(SLOTS, read=field)
                reply = {"message": {"tool_calls": [{"function": {
                    "name": "map_profile_fields", "arguments": mapping}}]}}
                with patch("planner.urllib.request.urlopen",
                           return_value=io.BytesIO(json.dumps(reply).encode())) as server:
                    if field == "command.read":
                        self.assertEqual(choose_mapping("test-model", "struct Profile;", self.doc["fields"]), SLOTS)
                    else:
                        with self.assertRaisesRegex(ValueError, "mapping"):
                            choose_mapping("test-model", "struct Profile;", self.doc["fields"])
                    payload = json.loads(server.call_args.args[0].data)
                    self.assertEqual(payload["tools"][0]["function"]["name"], "map_profile_fields")


if __name__ == "__main__":
    unittest.main()
