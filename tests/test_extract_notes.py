#!/usr/bin/env python3
"""
Unit and integration tests for /api/extract-notes and _compile_extracted_markdown (Issue #26).
Tests pure Python standard library behavior in server.py.
"""

import json
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.request
from http.server import HTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import server
from server import GraphRequestHandler, find_available_port


class TestCompileExtractedMarkdown(unittest.TestCase):
    def _compile(self, items):
        return GraphRequestHandler._compile_extracted_markdown(None, items)

    def test_backtick_fence_preserves_hash_comments(self):
        items = [{
            "title": "Station",
            "depth": 0,
            "anchor": "station",
            "relPath": "station",
            "hasNotes": True,
            "notes": (
                "# Station\n"
                "```python\n"
                "# initialize weights\n"
                "## section comment\n"
                "x = 1\n"
                "```\n"
                "# Real Heading\n"
            ),
        }]
        doc, _ = self._compile(items)
        self.assertIn("```python\n# initialize weights\n## section comment\nx = 1\n```", doc)
        self.assertIn("## Real Heading", doc)

    def test_tilde_fence_and_mismatched_closing_markers(self):
        items = [{
            "title": "Shell",
            "depth": 1,
            "anchor": "shell",
            "relPath": "shell",
            "hasNotes": True,
            "notes": (
                "~~~bash\n"
                "# bash comment\n"
                "```\n"
                "# still inside tilde fence\n"
                "~~~\n"
                "# Heading Outside\n"
            ),
        }]
        doc, _ = self._compile(items)
        self.assertIn("~~~bash\n# bash comment\n```\n# still inside tilde fence\n~~~", doc)
        self.assertIn("### Heading Outside", doc)

    def test_four_char_fence_with_nested_three_char_fence(self):
        items = [{
            "title": "Nested",
            "depth": 0,
            "anchor": "nested",
            "relPath": "nested",
            "hasNotes": True,
            "notes": (
                "````markdown\n"
                "```python\n"
                "# inner comment\n"
                "```\n"
                "# still inside outer fence\n"
                "````\n"
                "# Outside Heading\n"
            ),
        }]
        doc, _ = self._compile(items)
        expected_block = (
            "````markdown\n"
            "```python\n"
            "# inner comment\n"
            "```\n"
            "# still inside outer fence\n"
            "````"
        )
        self.assertIn(expected_block, doc)
        self.assertIn("## Outside Heading", doc)

    def test_backtick_info_string_with_backtick_is_not_fence(self):
        items = [{
            "title": "Inline",
            "depth": 0,
            "anchor": "inline",
            "relPath": "inline",
            "hasNotes": True,
            "notes": (
                "```not`afence\n"
                "# Real Heading\n"
            ),
        }]
        doc, _ = self._compile(items)
        self.assertIn("## Real Heading", doc)

    def test_unclosed_fence_does_not_leak_across_stations(self):
        items = [
            {
                "title": "First",
                "depth": 0,
                "anchor": "first",
                "relPath": "first",
                "hasNotes": True,
                "notes": "```python\n# unclosed comment\n",
            },
            {
                "title": "Second",
                "depth": 0,
                "anchor": "second",
                "relPath": "second",
                "hasNotes": True,
                "notes": "# Second Heading\n",
            },
        ]
        doc, _ = self._compile(items)
        self.assertIn("# unclosed comment", doc)
        self.assertIn("## Second Heading", doc)


class TestExtractNotesEndpoint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.test_dir = tempfile.mkdtemp(prefix="kg_test_extract_")
        cls.test_graph_dir = Path(cls.test_dir) / "graph"
        cls.test_graph_dir.mkdir(parents=True, exist_ok=True)

        cls.orig_graph_dir = server.GRAPH_DIR
        server.GRAPH_DIR = cls.test_graph_dir

        cls.port = find_available_port(9200)
        cls.httpd = HTTPServer(("127.0.0.1", cls.port), GraphRequestHandler)
        cls.server_thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.server_thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        try:
            cls.httpd.shutdown()
            cls.httpd.server_close()
        except Exception:
            pass
        server.GRAPH_DIR = cls.orig_graph_dir
        shutil.rmtree(cls.test_dir, ignore_errors=True)

    def test_extract_notes_api_nested_stations_with_fenced_code(self):
        parent = self.test_graph_dir / "ml"
        child = parent / "pytorch"
        child.mkdir(parents=True, exist_ok=True)

        (parent / "info.md").write_text("# Machine Learning\n", encoding="utf-8")
        (parent / "notes.md").write_text(
            "# Machine Learning\n"
            "## Core Idea\n"
            "```yaml\n"
            "# yaml comment\n"
            "epochs: 10\n"
            "```\n",
            encoding="utf-8",
        )
        (child / "info.md").write_text("# PyTorch\n", encoding="utf-8")
        (child / "notes.md").write_text(
            "# PyTorch\n"
            "## Training Loop\n"
            "   ~~~python\n"
            "# initialize weights\n"
            "loss.backward()\n"
            "   ~~~\n",
            encoding="utf-8",
        )

        with urllib.request.urlopen(f"{self.base_url}/api/extract-notes?path=ml") as resp:
            self.assertEqual(resp.status, 200)
            payload = json.loads(resp.read().decode("utf-8"))

        self.assertTrue(payload["success"])
        self.assertEqual(payload["stationCount"], 2)
        self.assertEqual(payload["notesCount"], 2)

        md = payload["markdown"]
        self.assertIn("# Machine Learning", md)
        self.assertIn("### Core Idea", md)
        self.assertIn("```yaml\n# yaml comment\nepochs: 10\n```", md)
        self.assertIn("## PyTorch", md)
        self.assertIn("#### Training Loop", md)
        self.assertIn("   ~~~python\n# initialize weights\nloss.backward()\n   ~~~", md)


if __name__ == "__main__":
    unittest.main()
