import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

from metadata_remover.cli import main
from test_core import make_jpeg


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.photo = self.dir / "photo.jpg"
        self.photo.write_bytes(make_jpeg())

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args: str) -> tuple[int, str, str]:
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_check_reports_metadata_without_writing(self):
        code, out, _ = self.run_cli("--check", str(self.photo))
        self.assertEqual(code, 0)
        self.assertIn("EXIF (APP1)", out)
        self.assertFalse((self.dir / "photo.clean.jpg").exists())

    def test_clean_writes_clean_copy_by_default(self):
        code, _, _ = self.run_cli(str(self.photo))
        self.assertEqual(code, 0)
        cleaned = (self.dir / "photo.clean.jpg").read_bytes()
        self.assertNotIn(b"GPS-SECRET", cleaned)
        self.assertIn(b"GPS-SECRET", self.photo.read_bytes())  # original untouched

    def test_existing_output_is_not_overwritten_without_force(self):
        (self.dir / "photo.clean.jpg").write_bytes(b"keep me")
        code, _, err = self.run_cli(str(self.photo))
        self.assertEqual(code, 1)
        self.assertIn("already exists", err)
        self.assertEqual((self.dir / "photo.clean.jpg").read_bytes(), b"keep me")

    def test_in_place(self):
        code, _, _ = self.run_cli("--in-place", str(self.photo))
        self.assertEqual(code, 0)
        self.assertNotIn(b"GPS-SECRET", self.photo.read_bytes())

    def test_json_output(self):
        code, out, _ = self.run_cli("--check", "--json", str(self.photo))
        self.assertEqual(code, 0)
        [entry] = json.loads(out)
        self.assertEqual(entry["format"], "jpeg")
        self.assertIn("EXIF (APP1)", entry["metadata_found"])


if __name__ == "__main__":
    unittest.main()
