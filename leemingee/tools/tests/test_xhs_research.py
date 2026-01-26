import os
import sys
import unittest

TEST_DIR = os.path.dirname(__file__)
TOOLS_DIR = os.path.dirname(TEST_DIR)
sys.path.insert(0, TOOLS_DIR)

from xhs_research import dedupe_feed_items, determine_status


class TestXhsResearch(unittest.TestCase):
    def test_dedupe_feed_items(self):
        items = [
            {"id": "a", "modelType": "note"},
            {"id": "b", "modelType": "note"},
            {"id": "a", "modelType": "note"},
        ]
        unique, duplicates = dedupe_feed_items(items)
        self.assertEqual([i["id"] for i in unique], ["a", "b"])
        self.assertEqual(duplicates, ["a"])

    def test_determine_status(self):
        self.assertEqual(determine_status(0, 0, True), "VALID")
        self.assertEqual(determine_status(2, 1, True), "VALID")
        self.assertEqual(determine_status(2, 0, True), "PARTIAL")
        self.assertEqual(determine_status(2, 0, False), "INVALID")


if __name__ == "__main__":
    unittest.main()
