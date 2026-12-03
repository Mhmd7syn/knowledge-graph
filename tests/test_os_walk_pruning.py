#!/usr/bin/env python3
"""
Unit tests verifying os.walk pruning for hidden ('.*') and internal ('__*')
directories across search, stats, and stations endpoints (Issue #24).
"""

import json
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.parse
import urllib.request
from http.server import HTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import server
from server import GraphRequestHandler, find_available_port


class TestOsWalkPruning(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.test_dir = tempfile.mkdtemp(prefix="kg_test_prune_")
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

    def setUp(self):
        for p in self.test_graph_dir.iterdir():
            if p.is_dir():
                shutil.rmtree(p)
            else:
                p.unlink()

        # Valid station
        valid = self.test_graph_dir / "valid-station"
        valid.mkdir()
        (valid / "info.md").write_text("# Valid Station\n\n**Status:** todo\n\nSearchableMarker", encoding="utf-8")

        # Nested hidden directory at root: .git/hooks
        git_hooks = self.test_graph_dir / ".git" / "hooks"
        git_hooks.mkdir(parents=True)
        (git_hooks / "info.md").write_text("# Git Hooks\n\n**Status:** completed\n\nSearchableMarker", encoding="utf-8")

        # Nested __ directory at root: __internal/sub
        internal_sub = self.test_graph_dir / "__internal" / "sub"
        internal_sub.mkdir(parents=True)
        (internal_sub / "info.md").write_text("# Internal Sub\n\n**Status:** needs-review\n\nSearchableMarker", encoding="utf-8")

        # Nested hidden and __ directories under a valid station
        nested_hidden = valid / ".obsidian" / "plugins"
        nested_hidden.mkdir(parents=True)
        (nested_hidden / "info.md").write_text("# Obsidian Plugins\n\n**Status:** completed\n\nSearchableMarker", encoding="utf-8")

        nested_dunder = valid / "__pycache__" / "sub"
        nested_dunder.mkdir(parents=True)
        (nested_dunder / "info.md").write_text("# Pycache Sub\n\n**Status:** needs-review\n\nSearchableMarker", encoding="utf-8")

    def _get_json(self, endpoint: str) -> tuple[int, dict]:
        url = f"{self.base_url}{endpoint}"
        with urllib.request.urlopen(url) as resp:
            return resp.getcode(), json.loads(resp.read().decode("utf-8"))

    def test_search_prunes_nested_hidden_and_dunder_dirs(self):
        status, data = self._get_json("/api/search?q=SearchableMarker")
        self.assertEqual(status, 200)
        rel_paths = [r["relPath"] for r in data["results"]]
        self.assertEqual(rel_paths, ["valid-station"])

        # Direct query targeting nested directory name must also return nothing
        status_hooks, data_hooks = self._get_json("/api/search?q=hooks")
        self.assertEqual(status_hooks, 200)
        self.assertEqual(data_hooks["results"], [])

    def test_stats_ignores_nested_hidden_and_dunder_dirs(self):
        status, data = self._get_json("/api/stats")
        self.assertEqual(status, 200)
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["completed"], 0)
        self.assertEqual(data["needsReview"], 0)
        self.assertEqual(data["percent"], 0)

    def test_stations_ignores_nested_hidden_and_dunder_dirs(self):
        status, data = self._get_json("/api/stations")
        self.assertEqual(status, 200)
        rel_paths = [s["relPath"] for s in data["stations"]]
        self.assertEqual(rel_paths, ["valid-station"])


if __name__ == "__main__":
    unittest.main()
