import json
import unittest
from pathlib import Path
from studio.gemini_intake import compile_request

ROOT = Path(__file__).resolve().parents[1]

class GeminiIntakeTests(unittest.TestCase):
    def illustration(self):
        return dict(schema=1, request_id="fixture-1", mode="illustration",
                    model="obsession-illustrious-xl-v-pred-v1-1", prompt="original geometric emblem",
                    negative_prompt="", width=832, height=1216, seed=42)

    def test_single_private_draft(self):
        job = compile_request(self.illustration())
        self.assertFalse(job["publish"])
        self.assertEqual(job["limits"]["candidates_per_round"], 1)
        self.assertEqual(job["stages"][0]["op"], "txt2img")
        self.assertEqual(job["defaults"]["model"], "obsession-illustrious-xl-v-pred-v1-1")
        self.assertEqual(job["defaults"]["prediction_type"], "v_prediction")
        from studio.allowlist import Allowlist
        from studio.jobspec import normalize, validate_against_allowlist
        result = validate_against_allowlist(normalize(job), Allowlist.load())
        self.assertIn(job["defaults"]["model"], result["models"])

    def test_forbidden_input(self):
        for changes in ({"model":"auto"}, {"model":"https://example.org/model"}, {"width":2048},
                        {"request_id":"../queue"}, {"operations":[]}, {"publish":True}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                compile_request({**self.illustration(), **changes})

    def test_fixed_photocraft_template(self):
        template = json.loads((ROOT/"jobs/artcraft/photocraft.json").read_text())
        plan = dict(schema=1, request_id="fixture-2", mode="photocraft_fixture",
                    color="#5ae09d", rect=[16,12,32,24])
        job = compile_request(plan, template)
        self.assertTrue(job["public_test_fixture"])
        self.assertNotIn("quality_goal", job)
        commands = {op["arguments"]["id"]:op["arguments"]["params"] for op in job["operations"] if op["name"]=="command_run"}
        self.assertEqual(commands["edit.fill"], {"color":"#5ae09d"})
        self.assertTrue(commands["select.rect"]["ellipse"])
        self.assertIn("quality_goal", template)
        self.assertIn("reopened.png", job["expected"])

    def test_no_arbitrary_commands_or_paths(self):
        template = json.loads((ROOT/"jobs/artcraft/photocraft.json").read_text())
        plan = dict(schema=1, request_id="fixture-3", mode="photocraft_fixture",
                    color="#123456", rect=[0,0,64,48])
        for changes in ({"rect":[63,0,2,1]}, {"color":"file:///tmp/input"}, {"operations":[]},
                        {"path":"private.png"}, {"public_test_fixture":False}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                compile_request({**plan, **changes}, template)

if __name__ == "__main__":
    unittest.main()
