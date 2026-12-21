import contextlib
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from analyze_db import analyze, main


class DatabaseAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "sample #1.db"
        with sqlite3.connect(self.path) as conn:
            conn.execute('CREATE TABLE "sample ""table" (id INTEGER PRIMARY KEY, label TEXT)')
            conn.execute('INSERT INTO "sample ""table" VALUES (1, ?)', ("PRIVATE_FIXTURE",))
        self.original = self.path.read_bytes()

    def test_summary_does_not_expose_rows(self):
        report = analyze(self.path)
        self.assertEqual(report["table_count"], 1)
        self.assertEqual(report["tables"][0]["row_count"], 1)
        self.assertEqual(report["tables"][0]["name"], 'sample "table')
        self.assertNotIn("PRIVATE_FIXTURE", json.dumps(report))
        self.assertEqual(self.original, self.path.read_bytes())

    def test_json_output(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main([str(self.path), "--json"]), 0)
        self.assertEqual(json.loads(output.getvalue())["table_count"], 1)

    def test_missing_database_is_not_created(self):
        missing = Path(self.temp.name) / "missing.db"
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main([str(missing)]), 1)
        self.assertFalse(missing.exists())

    def test_invalid_database(self):
        invalid = Path(self.temp.name) / "bad.db"
        invalid.write_text("not a database")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main([str(invalid)]), 1)


if __name__ == "__main__":
    unittest.main()
