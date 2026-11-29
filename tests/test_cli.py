import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout

from codificatore.cli import main


def run_cli(argv):
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = main(argv)
    return rc, buf.getvalue()


class CliTest(unittest.TestCase):
    def test_backend_command(self):
        rc, out = run_cli(["--backend", "offline", "backend"])
        self.assertEqual(rc, 0)
        self.assertIn("offline", out)

    def test_review_exit_code_on_high_severity(self):
        with tempfile.TemporaryDirectory() as td:
            bad = os.path.join(td, "bad.py")
            with open(bad, "w", encoding="utf-8") as fh:
                fh.write('API_KEY = "sk-1234567890abcdefghijklmnop"\ntry:\n    pass\nexcept:\n    pass\n')
            rc, out = run_cli(["--backend", "offline", "review", bad])
            self.assertEqual(rc, 1)
            self.assertIn("## 1. Sintesi", out)
            self.assertIn("secret-hardcoded", out)
            self.assertIn("bare-except", out)

    def test_review_clean_file_exit_zero(self):
        with tempfile.TemporaryDirectory() as td:
            good = os.path.join(td, "good.py")
            with open(good, "w", encoding="utf-8") as fh:
                fh.write("def f():\n    return 1\n")
            rc, out = run_cli(["--backend", "offline", "review", good])
            self.assertEqual(rc, 0)
            self.assertIn("Nessuna segnalazione", out)

    def test_create_writes_output_files(self):
        with tempfile.TemporaryDirectory() as td:
            rc, out = run_cli(["--backend", "offline", "create", "script python demo", "-o", td])
            self.assertEqual(rc, 0)
            self.assertTrue(os.path.exists(os.path.join(td, "main.py")))
            self.assertIn("## 2. Codice completo", out)

    def test_debug_from_args(self):
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "buggy.py")
            with open(src, "w", encoding="utf-8") as fh:
                fh.write('dati = {}\nvalore = dati["nome"]\n')
            tb = (
                "Traceback (most recent call last):\n"
                f'  File "{src}", line 2, in <module>\n'
                "    valore = dati[\"nome\"]\n"
                "KeyError: 'nome'\n"
            )
            rc, out = run_cli(["--backend", "offline", "debug", tb, "-f", src])
            self.assertEqual(rc, 0)
            self.assertIn("KeyError", out)
            self.assertIn("get(", out)


if __name__ == "__main__":
    unittest.main()
