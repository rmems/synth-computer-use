import json
import unittest
from pathlib import Path

from verify_mock_observation import verify


def load_fixture():
    path = Path(__file__).with_name("mock_observation.json")
    return json.loads(path.read_text(encoding="utf-8"))


class MalformedFixtureTests(unittest.TestCase):
    def test_missing_or_invalid_asset_maps(self):
        for key in ("images", "accessibility"):
            with self.subTest(key=key):
                fixture = load_fixture()
                del fixture[key]
                self.assertEqual(verify(fixture), "MISSING_MOCK_ASSET")
                fixture[key] = []
                self.assertEqual(verify(fixture), "MISSING_MOCK_ASSET")

    def test_empty_accessibility_nodes(self):
        fixture = load_fixture()
        fixture["accessibility"]["board-before.ax"] = []
        self.assertEqual(verify(fixture), "INVALID_ACCESSIBILITY_NODE")

    def test_missing_or_invalid_proposal(self):
        fixture = load_fixture()
        del fixture["steps"][0]["proposal"]
        self.assertEqual(verify(fixture), "INVALID_PROPOSAL")
        fixture["steps"][0]["proposal"] = None
        self.assertEqual(verify(fixture), "INVALID_PROPOSAL")

    def test_missing_or_invalid_expected_state(self):
        fixture = load_fixture()
        del fixture["expected_state"]
        self.assertEqual(verify(fixture), "INVALID_EXPECTED_STATE")
        fixture["expected_state"] = None
        self.assertEqual(verify(fixture), "INVALID_EXPECTED_STATE")

    def test_expected_state_validation_does_not_score_the_action(self):
        fixture = load_fixture()
        fixture["expected_state"]["board_finished"] = False
        self.assertEqual(verify(fixture), "PASS")
