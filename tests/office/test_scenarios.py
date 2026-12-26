"""Check that the reviewed scenario guards remain in the skill documents."""
import json
from pathlib import Path
import re
import unittest

HERE = Path(__file__).parent
ROOT = HERE.parents[1]


class ScenarioTests(unittest.TestCase):
    def test_entries(self):
        cases = json.loads((HERE / "scenarios.json").read_text(encoding="utf8"))
        for path, case in cases.items():
            with self.subTest(skill=path, scenario=case["input"]):
                body = (ROOT / path).read_text(encoding="utf8").split("\n---\n", 1)[1]
                for phrase in case["markers"]:
                    self.assertIn(phrase, body, case["expected"])

    def test_durations(self):
        check = (ROOT / "huashu-video-check/SKILL.md").read_text(encoding="utf8")
        rows = re.findall(r"\| (\d+) \| (\d+) \| (\d+) \| (\d+) \|", check)
        self.assertEqual([int(r[0]) for r in rows], [180, 300, 360, 600])
        for row in rows:
            total, start, body, end = map(int, row)
            self.assertEqual(start + body + end, total)
            self.assertEqual([start, end], [total // 10, total // 5])
        outline = (ROOT / "huashu-video-outline/SKILL.md").read_text(encoding="utf8")
        self.assertEqual(sum(map(int, re.findall(r"(\d+) 秒", outline))), 300)
