#!/usr/bin/env python3
"""
Regression tests for case-insensitive extra file upload protection (Issue #18).
"""

import base64
import json
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import HTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import server
from server import GraphRequestHandler, find_available_port


class TestUploadExtraFile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.test_dir = tempfile.mkdtemp(prefix="kg_test_upload_")
        cls.test_graph_dir = Path(cls.test_dir) / "graph"
        cls.station_dir = cls.test_graph_dir / "sample"
        cls.station_dir.mkdir(parents=True, exist_ok=True)
        (cls.station_dir / "info.md").write_text("# Sample\nStatus: todo\n", encoding="utf-8")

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
        finally:
            server.GRAPH_DIR = cls.orig_graph_dir
            shutil.rmtree(cls.test_dir, ignore_errors=True)

    def _post_upload(self, filename: str, content_bytes: bytes = b"test-payload"):
        b64 = base64.b64encode(content_bytes).decode("ascii")
        body = json.dumps({
            "path": "sample",
            "filename": filename,
            "content": b64,
        }).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/api/upload-extra-file",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode("utf-8"))

    def test_exact_protected_filenames_rejected(self):
        for name in ("info.md", "notes.md", "shortcut.json"):
            with self.subTest(filename=name):
                status, data = self._post_upload(name)
                self.assertEqual(status, 400)
                self.assertEqual(data.get("error"), "Invalid filename or cannot overwrite core node files")

    def test_case_variant_protected_filenames_rejected(self):
        for name in ("INFO.MD", "Notes.md", "shortcut.JSON", "AGENTS.MD", ".ds_store"):
            with self.subTest(filename=name):
                status, data = self._post_upload(name)
                self.assertEqual(status, 400)
                self.assertEqual(data.get("error"), "Invalid filename or cannot overwrite core node files")

    def test_valid_extra_files_succeed(self):
        for name in ("cheatsheet.pdf", "diagram.png"):
            with self.subTest(filename=name):
                status, data = self._post_upload(name, b"valid-content")
                self.assertEqual(status, 200)
                self.assertTrue(data.get("success"))
                self.assertTrue((self.station_dir / name).is_file())

    def test_case_insensitive_existing_file_collision_rejected(self):
        status, data = self._post_upload("unique_doc.pdf", b"original")
        self.assertEqual(status, 200)

        status2, data2 = self._post_upload("Unique_Doc.PDF", b"overwrite")
        self.assertEqual(status2, 400)
        self.assertIn("already exists", data2.get("error", ""))
        self.assertEqual((self.station_dir / "unique_doc.pdf").read_bytes(), b"original")


if __name__ == "__main__":
    unittest.main()
