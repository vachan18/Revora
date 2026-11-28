"""Sample pull request used by the onboarding demo review (Issue #145).

The diff is fixed sample content, not a customer's code. The findings it produces come from the real
deterministic static engine; only ``SAMPLE_FIX`` is curated, and the API marks the result ``is_sample``.
"""

SAMPLE_FILENAME = "app/users.py"

SAMPLE_DIFF = """diff --git a/app/users.py b/app/users.py
--- a/app/users.py
+++ b/app/users.py
@@ -1,1 +1,6 @@
 import sqlite3
+
+
+def find_user(conn: sqlite3.Connection, username: str):
+    query = "SELECT id, email FROM users WHERE username = '%s'" % username
+    return conn.execute(query).fetchone()
"""

SAMPLE_FIX = """def find_user(conn: sqlite3.Connection, username: str):
    query = "SELECT id, email FROM users WHERE username = ?"
    return conn.execute(query, (username,)).fetchone()
"""
