#!/usr/bin/env python3
"""
Unit and integration tests for Station Management API (Issue #11).
Tests pure Python standard library HTTP endpoints in server.py.
"""

import os
import sys
import json
import re
import shutil
import tempfile
import threading
import unittest
import urllib.request
import urllib.error
from pathlib import Path
from http.server import HTTPServer

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import server
from server import GraphRequestHandler, find_available_port


class TestStationManagement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Create isolated temporary directory for test graph
        cls.test_dir = tempfile.mkdtemp(prefix="kg_test_graph_")
        cls.test_graph_dir = Path(cls.test_dir) / "graph"
        cls.test_graph_dir.mkdir(parents=True, exist_ok=True)

        # Redirect server.GRAPH_DIR to our test folder
        cls.orig_graph_dir = server.GRAPH_DIR
        server.GRAPH_DIR = cls.test_graph_dir

        # Start background HTTP server
        cls.port = find_available_port(9100)
        cls.httpd = HTTPServer(("127.0.0.1", cls.port), GraphRequestHandler)
        cls.server_thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.server_thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        # Shutdown HTTP server
        try:
            cls.httpd.shutdown()
            cls.httpd.server_close()
        except Exception:
            pass
        # Restore GRAPH_DIR and remove temp folder
        server.GRAPH_DIR = cls.orig_graph_dir
        shutil.rmtree(cls.test_dir, ignore_errors=True)

    def setUp(self):
        # Reset test graph contents before each test
        for p in self.test_graph_dir.iterdir():
            if p.is_dir():
                shutil.rmtree(p)
            else:
                p.unlink()

        # Seed initial graph hierarchy:
        # root
        #   ├── tech
        #   │     ├── info.md
        #   │     ├── notes.md
        #   │     └── swe
        #   │           ├── info.md
        #   │           └── notes.md
        #   └── business
        #         ├── info.md
        #         ├── notes.md
        #         └── swe-link (shortcut -> tech/swe)
        #               └── shortcut.json

        tech = self.test_graph_dir / "tech"
        tech.mkdir()
        (tech / "info.md").write_text("# Tech Hub\n\n**Status:** in-progress", encoding="utf-8")
        (tech / "notes.md").write_text("# Tech Hub Notes", encoding="utf-8")

        swe = tech / "swe"
        swe.mkdir()
        (swe / "info.md").write_text("# Software Engineering\n\n**Status:** todo", encoding="utf-8")
        (swe / "notes.md").write_text("# Software Engineering Notes", encoding="utf-8")

        biz = self.test_graph_dir / "business"
        biz.mkdir()
        (biz / "info.md").write_text("# Business Hub\n\n**Status:** todo", encoding="utf-8")
        (biz / "notes.md").write_text("# Business Hub Notes", encoding="utf-8")

        swe_link = biz / "swe-link"
        swe_link.mkdir()
        (swe_link / "shortcut.json").write_text(json.dumps({"target": "tech/swe"}, indent=2), encoding="utf-8")

    def _post_json(self, endpoint: str, payload: dict) -> tuple[int, dict]:
        url = f"{self.base_url}{endpoint}"
        req_data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=req_data,
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST"
        )
        try:
            with urllib.request.urlopen(req) as resp:
                status = resp.getcode()
                body = json.loads(resp.read().decode("utf-8"))
                return status, body
        except urllib.error.HTTPError as e:
            status = e.code
            try:
                body = json.loads(e.read().decode("utf-8"))
            except Exception:
                body = {"raw": str(e)}
            return status, body

    def _get_json(self, endpoint: str) -> tuple[int, dict]:
        url = f"{self.base_url}{endpoint}"
        req = urllib.request.Request(url, method="GET")
        try:
            with urllib.request.urlopen(req) as resp:
                status = resp.getcode()
                body = json.loads(resp.read().decode("utf-8"))
                return status, body
        except urllib.error.HTTPError as e:
            status = e.code
            try:
                body = json.loads(e.read().decode("utf-8"))
            except Exception:
                body = {"raw": str(e)}
            return status, body

    # -------------------------------------------------------------------------
    # 1. Station Renaming Tests
    # -------------------------------------------------------------------------
    def test_rename_canonical_station_syncs_headers_and_shortcuts(self):
        status, res = self._post_json("/api/rename-node", {
            "path": "tech/swe",
            "newTitle": "Applied Software Engineering",
            "newSlug": "applied-swe"
        })
        self.assertEqual(status, 200)
        self.assertTrue(res.get("success"))
        self.assertEqual(res.get("oldPath"), "tech/swe")
        self.assertEqual(res.get("newPath"), "tech/applied-swe")
        self.assertFalse(res.get("isShortcut"))
        self.assertIn("business/swe-link", res.get("affectedShortcuts", []))

        # Check directory renamed on disk
        self.assertFalse((self.test_graph_dir / "tech" / "swe").exists())
        new_swe = self.test_graph_dir / "tech" / "applied-swe"
        self.assertTrue(new_swe.exists())

        # Check H1 headers updated in info.md and notes.md
        info_text = (new_swe / "info.md").read_text(encoding="utf-8")
        notes_text = (new_swe / "notes.md").read_text(encoding="utf-8")
        self.assertTrue(info_text.startswith("# Applied Software Engineering"))
        self.assertTrue(notes_text.startswith("# Applied Software Engineering"))

        # Check shortcut cascaded
        sc_data = json.loads((self.test_graph_dir / "business" / "swe-link" / "shortcut.json").read_text(encoding="utf-8"))
        self.assertEqual(sc_data.get("target"), "tech/applied-swe")

    def test_rename_shortcut_pointer_only_renames_shortcut_dir(self):
        status, res = self._post_json("/api/rename-node", {
            "path": "business/swe-link",
            "newTitle": "Ignored Title for Pointer",
            "newSlug": "coding-shortcut"
        })
        self.assertEqual(status, 200)
        self.assertTrue(res.get("isShortcut"))
        self.assertEqual(res.get("newPath"), "business/coding-shortcut")

        # Shortcut directory renamed, target remains tech/swe
        self.assertFalse((self.test_graph_dir / "business" / "swe-link").exists())
        new_sc = self.test_graph_dir / "business" / "coding-shortcut"
        self.assertTrue(new_sc.exists())
        sc_data = json.loads((new_sc / "shortcut.json").read_text(encoding="utf-8"))
        self.assertEqual(sc_data.get("target"), "tech/swe")

        # Canonical station untouched
        self.assertTrue((self.test_graph_dir / "tech" / "swe").exists())

    def test_rename_root_rejected(self):
        status, res = self._post_json("/api/rename-node", {
            "path": "",
            "newTitle": "New Root"
        })
        self.assertEqual(status, 400)
        self.assertIn("Root station cannot be renamed", res.get("error", ""))

    def test_rename_collision_rejected(self):
        # Create dummy directory 'tech/dev'
        (self.test_graph_dir / "tech" / "dev").mkdir()
        status, res = self._post_json("/api/rename-node", {
            "path": "tech/swe",
            "newSlug": "dev"
        })
        self.assertEqual(status, 400)
        self.assertIn("already exists", res.get("error", ""))

    # -------------------------------------------------------------------------
    # 2. Station Moving Tests
    # -------------------------------------------------------------------------
    def test_move_station_cascades_shortcuts(self):
        status, res = self._post_json("/api/move-node", {
            "sourcePath": "tech/swe",
            "newParentPath": "business"
        })
        self.assertEqual(status, 200)
        self.assertTrue(res.get("success"))
        self.assertEqual(res.get("newPath"), "business/swe")
        self.assertFalse((self.test_graph_dir / "tech" / "swe").exists())
        self.assertTrue((self.test_graph_dir / "business" / "swe").exists())

        # Shortcut pointing to tech/swe should now point to business/swe
        sc_data = json.loads((self.test_graph_dir / "business" / "swe-link" / "shortcut.json").read_text(encoding="utf-8"))
        self.assertEqual(sc_data.get("target"), "business/swe")

    def test_move_cycle_and_descendant_protection(self):
        # Cannot move parent 'tech' into its child 'tech/swe'
        status, res = self._post_json("/api/move-node", {
            "sourcePath": "tech",
            "newParentPath": "tech/swe"
        })
        self.assertEqual(status, 400)
        self.assertIn("cycle detected", res.get("error", ""))

        # Cannot move node into itself
        status, res = self._post_json("/api/move-node", {
            "sourcePath": "tech",
            "newParentPath": "tech"
        })
        self.assertEqual(status, 400)
        self.assertIn("into itself", res.get("error", ""))

        # Cannot move node into its current parent
        status, res = self._post_json("/api/move-node", {
            "sourcePath": "tech/swe",
            "newParentPath": "tech"
        })
        self.assertEqual(status, 400)
        self.assertIn("already located in this parent hub", res.get("error", ""))

    # -------------------------------------------------------------------------
    # 3. Share Node (Shortcut Creation) Tests
    # -------------------------------------------------------------------------
    def test_share_node_creates_shortcut(self):
        status, res = self._post_json("/api/share-node", {
            "targetPath": "tech/swe",
            "parentPath": "business",
            "name": "Swe Cross Reference"
        })
        self.assertEqual(status, 200)
        self.assertTrue(res.get("success"))
        self.assertEqual(res.get("shortcutPath"), "business/swe-cross-reference")

        # Verify shortcut.json on disk
        sc_file = self.test_graph_dir / "business" / "swe-cross-reference" / "shortcut.json"
        self.assertTrue(sc_file.exists())
        sc_data = json.loads(sc_file.read_text(encoding="utf-8"))
        self.assertEqual(sc_data.get("target"), "tech/swe")

    def test_share_node_to_self_or_root_rejected(self):
        status, res = self._post_json("/api/share-node", {
            "targetPath": "tech",
            "parentPath": "tech"
        })
        self.assertEqual(status, 400)
        self.assertIn("Cannot create shortcut pointing to the parent station itself", res.get("error", ""))

    # -------------------------------------------------------------------------
    # 5. Add Child Shortcut Tests (Issue #27)
    # -------------------------------------------------------------------------
    def test_add_child_shortcut_root_target_rejected(self):
        """_handle_add_child with isShortcut=True and targetPath='.' should reject root target."""
        status, res = self._post_json("/api/add-child", {
            "parentPath": "tech",
            "isShortcut": True,
            "targetPath": "."
        })
        self.assertEqual(status, 400)
        self.assertIn("Cannot create shortcut pointing to root", res.get("error", ""))

    def test_add_child_shortcut_ancestor_cycle_rejected(self):
        """_handle_add_child with isShortcut=True should reject ancestor-descendant cycles."""
        # Try to create shortcut under tech/swe pointing to tech (ancestor)
        status, res = self._post_json("/api/add-child", {
            "parentPath": "tech/swe",
            "isShortcut": True,
            "targetPath": "tech"
        })
        self.assertEqual(status, 400)
        self.assertIn("cycle detected", res.get("error", ""))

    def test_share_node_ancestor_cycle_rejected(self):
        """_handle_share_node should reject ancestor-descendant shortcut cycles."""
        # Try to create shortcut under tech/swe pointing to tech (ancestor)
        status, res = self._post_json("/api/share-node", {
            "targetPath": "tech",
            "parentPath": "tech/swe"
        })
        self.assertEqual(status, 400)
        self.assertIn("cycle detected", res.get("error", ""))

    # -------------------------------------------------------------------------
    # 4. Station Deletion Tests
    # -------------------------------------------------------------------------
    def test_delete_shortcut_keeps_canonical_safe(self):
        status, res = self._post_json("/api/delete-node", {
            "path": "business/swe-link"
        })
        self.assertEqual(status, 200)
        self.assertTrue(res.get("isShortcut"))
        self.assertFalse((self.test_graph_dir / "business" / "swe-link").exists())
        # Canonical target is untouched
        self.assertTrue((self.test_graph_dir / "tech" / "swe").exists())
        self.assertTrue((self.test_graph_dir / "tech" / "swe" / "info.md").exists())

    def test_delete_canonical_requires_force_when_has_shortcuts_or_files(self):
        # 'tech/swe' has shortcut pointing to it ('business/swe-link')
        status, res = self._post_json("/api/delete-node", {
            "path": "tech/swe",
            "force": False
        })
        self.assertEqual(status, 409)
        self.assertTrue(res.get("requiresForce"))
        self.assertIn("business/swe-link", res.get("referencingShortcuts", []))
        self.assertTrue((self.test_graph_dir / "tech" / "swe").exists())

        # Deleting with force=True removes canonical and cleans up dangling shortcuts
        status, res = self._post_json("/api/delete-node", {
            "path": "tech/swe",
            "force": True
        })
        self.assertEqual(status, 200)
        self.assertFalse((self.test_graph_dir / "tech" / "swe").exists())
        self.assertFalse((self.test_graph_dir / "business" / "swe-link").exists())

    def test_delete_root_rejected(self):
        status, res = self._post_json("/api/delete-node", {
            "path": "",
            "force": True
        })
        self.assertEqual(status, 400)
        self.assertIn("Root station cannot be deleted", res.get("error", ""))

    def test_progress_stats_includes_root_and_canonical_stations(self):
        # Initial: root info.md does not exist yet; tech has status in-progress, swe todo, biz todo.
        # swe-link is a shortcut to tech/swe so it shouldn't be counted twice.
        status, res = self._get_json("/api/stats")
        self.assertEqual(status, 200)
        self.assertEqual(res["total"], 3)  # tech, swe, biz
        self.assertEqual(res["completed"], 0)
        self.assertEqual(res["percent"], 0)

        # Mark root as completed
        (self.test_graph_dir / "info.md").write_text("# Knowledge Graph\n\n**Status:** completed", encoding="utf-8")
        status, res = self._get_json("/api/stats")
        self.assertEqual(status, 200)
        self.assertEqual(res["total"], 4)  # root, tech, swe, biz
        self.assertEqual(res["completed"], 1)
        self.assertEqual(res["percent"], 25)

        # Mark swe as completed via save-status API
        status, save_res = self._post_json("/api/save-status", {"path": "tech/swe", "status": "completed"})
        self.assertEqual(status, 200)
        status, res = self._get_json("/api/stats")
        self.assertEqual(status, 200)
        self.assertEqual(res["completed"], 2)
        self.assertEqual(res["percent"], 50)

    def test_get_stations_filters_shortcuts_and_folders_without_info(self):
        # Create folder without info.md
        (self.test_graph_dir / "tech" / "empty_folder").mkdir()

        status, res = self._get_json("/api/stations")
        self.assertEqual(status, 200)
        station_paths = [s["relPath"] for s in res["stations"]]
        # tech, tech/swe, and business have info.md
        self.assertIn("tech", station_paths)
        self.assertIn("tech/swe", station_paths)
        self.assertIn("business", station_paths)
        # swe-link is a shortcut, empty_folder has no info.md
        self.assertNotIn("business/swe-link", station_paths)
        self.assertNotIn("tech/empty_folder", station_paths)

    # -------------------------------------------------------------------------
    # 6. Metadata Parsing Tests (Issue #34)
    # -------------------------------------------------------------------------
    def test_parse_info_md_ignores_status_priority_in_prose_and_code_blocks(self):
        """_parse_info_md should only parse metadata from header, not body prose or code blocks."""
        test_dir = self.test_graph_dir / "parse_test"
        test_dir.mkdir()
        info_file = test_dir / "info.md"
        info_file.write_text(
            "# HTTP Basics\n\n"
            "**Status:** completed\n"
            "**Priority:** high\n\n"
            "## Overview\n"
            "Check response `status: 200` and `priority: low`.\n\n"
            "```python\n"
            "response = requests.get(url)\n"
            "print(f'status: {response.status_code}')\n"
            "```\n",
            encoding="utf-8",
        )

        # Use internal handler to parse
        handler = GraphRequestHandler.__new__(GraphRequestHandler)
        title, badge, status, priority = handler._parse_info_md(info_file, "Fallback")
        self.assertEqual(title, "HTTP Basics")
        self.assertEqual(status, "completed")  # Not "200"
        self.assertEqual(priority, "high")     # Not "low"

    def test_parse_info_md_validates_status_values(self):
        """_parse_info_md should only accept known status values."""
        test_dir = self.test_graph_dir / "status_val_test"
        test_dir.mkdir()
        info_file = test_dir / "info.md"
        info_file.write_text(
            "# Test\n\n"
            "**Status:** invalid_status_value\n"
            "**Priority:** normal\n",
            encoding="utf-8",
        )

        handler = GraphRequestHandler.__new__(GraphRequestHandler)
        title, badge, status, priority = handler._parse_info_md(info_file, "Fallback")
        self.assertEqual(status, "todo")  # Default when invalid

    def test_update_status_in_info_md_only_updates_metadata_line(self):
        """_update_status_in_info_md should only update the canonical metadata line."""
        test_dir = self.test_graph_dir / "update_test"
        test_dir.mkdir()
        info_file = test_dir / "info.md"
        info_file.write_text(
            "# Test\n\n"
            "**Status:** todo\n"
            "**Priority:** normal\n\n"
            "## Body\n"
            "Some text with status: 200 and status: pending\n"
            "```\nstatus: 200\n```\n",
            encoding="utf-8",
        )

        handler = GraphRequestHandler.__new__(GraphRequestHandler)
        handler._update_status_in_info_md(info_file, "completed")

        content = info_file.read_text(encoding="utf-8")
        # Should update the metadata line
        self.assertIn("**Status:** completed", content)
        # Should NOT update body prose
        self.assertIn("status: 200", content)
        # Should NOT update code block
        self.assertIn("status: 200", content)

    def test_update_priority_in_info_md_only_updates_metadata_line(self):
        """_update_priority_in_info_md should only update the canonical metadata line."""
        test_dir = self.test_graph_dir / "update_prio_test"
        test_dir.mkdir()
        info_file = test_dir / "info.md"
        info_file.write_text(
            "# Test\n\n"
            "**Status:** todo\n"
            "**Priority:** normal\n\n"
            "## Body\n"
            "Config: priority: low\n"
            "```\npriority: high\n```\n",
            encoding="utf-8",
        )

        handler = GraphRequestHandler.__new__(GraphRequestHandler)
        handler._update_priority_in_info_md(info_file, "high")

        content = info_file.read_text(encoding="utf-8")
        # Should update the metadata line
        self.assertIn("**Priority:** high", content)
        # Should NOT update body prose
        self.assertIn("priority: low", content)
        # Should NOT update code block
        self.assertIn("priority: high", content)

    def test_handle_save_info_priority_only_updates_metadata(self):
        """_handle_save_info should only update priority in metadata header."""
        test_dir = self.test_graph_dir / "save_test"
        test_dir.mkdir()
        info_file = test_dir / "info.md"
        info_file.write_text(
            "# Test\n\n"
            "**Status:** todo\n"
            "**Priority:** normal\n\n"
            "## Body\n"
            "Default priority: low\n",
            encoding="utf-8",
        )

        # Call _handle_save_info through the HTTP API
        payload = {"path": "save_test", "content": info_file.read_text(encoding="utf-8"), "priority": "high"}
        status, res = self._post_json("/api/save-info", payload)
        self.assertEqual(status, 200)
        self.assertTrue(res.get("success"))

        # Verify the file was updated correctly
        content = info_file.read_text(encoding="utf-8")
        self.assertIn("**Priority:** high", content)
        self.assertIn("priority: low", content)  # Body unchanged


if __name__ == "__main__":
    unittest.main()
