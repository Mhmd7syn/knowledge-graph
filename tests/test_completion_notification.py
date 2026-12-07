#!/usr/bin/env python3
"""
Tests for showing a notification when marking a node completed with no children,
and discarding the notification when children already exist.
"""

import re
import sys
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))


class TestCompletionNotification(unittest.TestCase):
    def setUp(self):
        self.html_content = (BASE_DIR / "web" / "index.html").read_text(encoding="utf-8")
        self.css_content = (BASE_DIR / "web" / "style.css").read_text(encoding="utf-8")
        self.js_content = (BASE_DIR / "web" / "app.js").read_text(encoding="utf-8")

    def test_toast_container_in_html(self):
        """Verify index.html includes the toast notification container."""
        self.assertIn('id="toast-container"', self.html_content)

    def test_toast_styles_in_css(self):
        """Verify style.css defines toast notification styles."""
        self.assertIn(".toast-container", self.css_content)
        self.assertIn(".toast-notification", self.css_content)
        self.assertIn(".toast-notification.is-visible", self.css_content)

    def test_notify_if_no_children_on_complete_logic(self):
        """Verify notifyIfNoChildrenOnComplete checks completed status and children length."""
        match = re.search(
            r"function notifyIfNoChildrenOnComplete\s*\(node,\s*newStatus\)\s*\{.*?\n  \}",
            self.js_content,
            re.DOTALL,
        )
        self.assertIsNotNone(match, "notifyIfNoChildrenOnComplete function must exist in app.js")
        fn_body = match.group(0)
        self.assertIn("newStatus !== 'completed'", fn_body)
        self.assertIn("node.children.length > 0", fn_body)
        self.assertIn("showNotification(", fn_body)

    def test_status_handlers_invoke_completion_notification(self):
        """Verify both setNodeStatus and setChildStatus invoke notifyIfNoChildrenOnComplete."""
        node_match = re.search(
            r"async function setNodeStatus\s*\(newStatus\)\s*\{.*?\n  \}",
            self.js_content,
            re.DOTALL,
        )
        child_match = re.search(
            r"async function setChildStatus\s*\(childRelPath,\s*newStatus\)\s*\{.*?\n  \}",
            self.js_content,
            re.DOTALL,
        )
        self.assertIsNotNone(node_match)
        self.assertIsNotNone(child_match)
        self.assertIn("notifyIfNoChildrenOnComplete(data.node, newStatus);", node_match.group(0))
        self.assertIn("notifyIfNoChildrenOnComplete(data.node, newStatus);", child_match.group(0))


if __name__ == "__main__":
    unittest.main()
