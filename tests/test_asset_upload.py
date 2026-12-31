#!/usr/bin/env python3
"""
Unit tests for image asset upload endpoint (Issue #37).
Tests /api/upload-asset for image uploads to <node>/assets/ directory.
"""

import os
import sys
import json
import base64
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


class TestAssetUpload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.test_dir = tempfile.mkdtemp(prefix="kg_test_asset_")
        cls.test_graph_dir = Path(cls.test_dir) / "graph"
        cls.test_graph_dir.mkdir(parents=True, exist_ok=True)

        cls.orig_graph_dir = server.GRAPH_DIR
        server.GRAPH_DIR = cls.test_graph_dir

        cls.port = find_available_port(9400)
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

        # Create sample station
        self.station_dir = self.test_graph_dir / "ml"
        self.station_dir.mkdir()
        (self.station_dir / "info.md").write_text(
            "# ML Station\n\n**Status:** todo\n\n**Priority:** normal\n\n## Overview\nFoundational ML concepts.",
            encoding="utf-8"
        )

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

    def _encode_image(self) -> str:
        """Create a minimal valid PNG base64 for testing."""
        # 1x1 transparent PNG
        png_bytes = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8/5+hHgAGggJ/PchI7wAAAABJRU5ErkJggg=="
        )
        return base64.b64encode(png_bytes).decode("ascii")

    def test_upload_asset_basic_png(self):
        """Uploading a PNG image succeeds and returns markdown path."""
        png_b64 = self._encode_image()
        status, res = self._post_json("/api/upload-asset", {
            "path": "ml",
            "filename": "diagram.png",
            "content": f"data:image/png;base64,{png_b64}"
        })
        self.assertEqual(status, 200)
        self.assertTrue(res.get("success"))
        self.assertEqual(res.get("markdownPath"), "assets/diagram.png")
        self.assertIn("url", res)
        self.assertIn("graph/ml/assets/diagram.png", res["url"])

        # Verify file exists on disk
        target = self.station_dir / "assets" / "diagram.png"
        self.assertTrue(target.exists())

    def test_upload_asset_handles_collision(self):
        """Uploading same filename twice appends counter suffix."""
        png_b64 = self._encode_image()

        # First upload
        status, res = self._post_json("/api/upload-asset", {
            "path": "ml",
            "filename": "chart.png",
            "content": f"data:image/png;base64,{png_b64}"
        })
        self.assertEqual(status, 200)
        self.assertEqual(res.get("markdownPath"), "assets/chart.png")

        # Second upload with same name
        status, res = self._post_json("/api/upload-asset", {
            "path": "ml",
            "filename": "chart.png",
            "content": f"data:image/png;base64,{png_b64}"
        })
        self.assertEqual(status, 200)
        self.assertEqual(res.get("markdownPath"), "assets/chart-1.png")

        # Third upload
        status, res = self._post_json("/api/upload-asset", {
            "path": "ml",
            "filename": "chart.png",
            "content": f"data:image/png;base64,{png_b64}"
        })
        self.assertEqual(status, 200)
        self.assertEqual(res.get("markdownPath"), "assets/chart-2.png")

    def test_upload_asset_rejects_non_image(self):
        """Uploading non-image file types is rejected."""
        # Try to upload a PDF
        pdf_b64 = base64.b64encode(b"%PDF-1.4 fake pdf").decode("ascii")
        status, res = self._post_json("/api/upload-asset", {
            "path": "ml",
            "filename": "document.pdf",
            "content": f"data:application/pdf;base64,{pdf_b64}"
        })
        self.assertEqual(status, 400)
        self.assertIn("not allowed", res.get("error", ""))

    def test_upload_asset_rejects_svg(self):
        """Uploading SVG is rejected (XSS risk)."""
        svg_b64 = base64.b64encode(b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>').decode("ascii")
        status, res = self._post_json("/api/upload-asset", {
            "path": "ml",
            "filename": "malicious.svg",
            "content": f"data:image/svg+xml;base64,{svg_b64}"
        })
        self.assertEqual(status, 400)
        self.assertIn("not allowed", res.get("error", ""))

    def test_upload_asset_rejects_invalid_filename(self):
        """Uploading invalid filename is rejected."""
        png_b64 = self._encode_image()
        status, res = self._post_json("/api/upload-asset", {
            "path": "ml",
            "filename": "",
            "content": f"data:image/png;base64,{png_b64}"
        })
        self.assertEqual(status, 400)
        self.assertIn("filename is required", res.get("error", ""))

    def test_upload_asset_via_shortcut(self):
        """Uploading through a shortcut station resolves to canonical."""
        # Create shortcut
        shortcut_dir = self.test_graph_dir / "ml-link"
        shortcut_dir.mkdir()
        import json
        (shortcut_dir / "shortcut.json").write_text(json.dumps({"target": "ml"}), encoding="utf-8")

        png_b64 = self._encode_image()
        status, res = self._post_json("/api/upload-asset", {
            "path": "ml-link",
            "filename": "shortcut-img.png",
            "content": f"data:image/png;base64,{png_b64}"
        })
        self.assertEqual(status, 200)
        self.assertTrue(res.get("success"))

        # Verify file is in canonical station's assets
        target = self.station_dir / "assets" / "shortcut-img.png"
        self.assertTrue(target.exists())

    def test_assets_dir_excluded_from_stations(self):
        """assets/ directory should not appear as a station node."""
        # Create assets dir with an image
        assets_dir = self.station_dir / "assets"
        assets_dir.mkdir()
        png_b64 = self._encode_image()
        png_bytes = base64.b64decode(png_b64)
        (assets_dir / "test.png").write_bytes(png_bytes)

        # Request stations list
        url = f"{self.base_url}/api/stations"
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req) as resp:
            status = resp.getcode()
            body = json.loads(resp.read().decode("utf-8"))

        self.assertEqual(status, 200)
        # Should not have a station with relPath "ml/assets"
        for station in body.get("stations", []):
            self.assertNotEqual(station.get("relPath"), "ml/assets")
            self.assertNotIn("assets", station.get("relPath", ""))


if __name__ == "__main__":
    unittest.main()