"""Unit-тесты для llm_git_utils.git.diff_format."""

import unittest

from llm_git_utils.git.diff_format import (
    FileStatusEntry,
    enrich_statuses,
    format_file_change,
    get_format_labels,
    parse_diff,
)


class TestParseDiff(unittest.TestCase):
    def test_simple_modification(self):
        diff = """diff --git a/foo.py b/foo.py
--- a/foo.py
+++ b/foo.py
@@ -1,3 +1,3 @@
 def a():
-    old
+    new
     pass
"""
        files = parse_diff(diff, max_lines_per_file=1000)
        self.assertEqual(len(files), 1)
        fc = files[0]
        self.assertEqual(fc.path, "foo.py")
        self.assertEqual(fc.status, "MODIFIED")
        self.assertEqual(fc.lines_added, 1)
        self.assertEqual(fc.lines_removed, 1)
        self.assertEqual(len(fc.hunks), 1)
        types = [ln.type for ln in fc.hunks[0].lines]
        self.assertEqual(types, ["context", "removed", "added", "context"])

    def test_new_file(self):
        diff = """diff --git a/new.txt b/new.txt
new file mode 100644
--- /dev/null
+++ b/new.txt
@@ -0,0 +1,2 @@
+line1
+line2
"""
        files = parse_diff(diff, max_lines_per_file=1000)
        self.assertEqual(files[0].status, "ADDED")
        added_lines = [ln for ln in files[0].hunks[0].lines if ln.type == "added"]
        self.assertEqual(len(added_lines), 2)

    def test_rename(self):
        diff = """diff --git a/old_name.kt b/new_name.kt
rename from old_name.kt
rename to new_name.kt
"""
        files = parse_diff(diff, max_lines_per_file=1000)
        self.assertEqual(files[0].status, "RENAMED")
        self.assertIn("old_name.kt", (files[0].old_path or ""))


class TestEnrichStatuses(unittest.TestCase):
    def test_enrich_added(self):
        diff = """diff --git a/x.py b/x.py
--- a/x.py
+++ b/x.py
@@ -0,0 +1 @@
+a
"""
        files = parse_diff(diff, max_lines_per_file=1000)
        enrich_statuses(files, [FileStatusEntry("ADDED", "x.py", None)])
        self.assertEqual(files[0].status, "ADDED")


class TestFormatFileChange(unittest.TestCase):
    def test_labels_ru(self):
        diff = """diff --git a/foo.py b/foo.py
--- a/foo.py
+++ b/foo.py
@@ -1,1 +1,1 @@
-old
+new
"""
        files = parse_diff(diff, max_lines_per_file=1000)
        labels = get_format_labels("ru")
        text = format_file_change(files[0], labels)
        self.assertIn("ДОБАВЛЕНО", text)
        self.assertIn("УДАЛЕНО", text)
        self.assertIn("`foo.py`", text)

if __name__ == "__main__":
    unittest.main()
