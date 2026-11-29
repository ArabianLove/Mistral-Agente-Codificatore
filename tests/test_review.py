import unittest

from codificatore.capabilities.review import ReviewCapability, apply_safe_fixes, review_source
from codificatore.llm import OfflineBackend

BAD = '''import subprocess

API_KEY = "sk-1234567890abcdefghijklmnop"


def f(items=[]):
    try:
        x = open("dati.txt").read()
        subprocess.Popen("ls -la", shell=True)
    except:
        pass
    print(x)
    return items
# TODO: rifare
'''


class ReviewSourceTest(unittest.TestCase):
    def test_all_checks_fire(self):
        checks = {f.check for f in review_source("bad.py", BAD)}
        for expected in ("secret-hardcoded", "secret-pattern", "mutable-default", "bare-except",
                         "shell-true", "open-encoding", "print", "todo"):
            self.assertIn(expected, checks)

    def test_syntax_error_reported(self):
        findings = review_source("broken.py", "def f(:\n")
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].check, "syntax")
        self.assertEqual(findings[0].severity, "alta")

    def test_clean_file_has_no_findings(self):
        clean = 'def f(items=None):\n    if items is None:\n        items = []\n    return items\n'
        self.assertEqual(review_source("ok.py", clean), [])


class SafeFixesTest(unittest.TestCase):
    def test_bare_except_and_encoding_fixed(self):
        fixed, notes = apply_safe_fixes(BAD)
        self.assertIn("except Exception:", fixed)
        self.assertIn('open("dati.txt", encoding="utf-8")', fixed)
        self.assertEqual(len(notes), 2)

    def test_idempotent_on_clean_code(self):
        clean = 'with open("a.txt", encoding="utf-8") as fh:\n    fh.read()\n'
        fixed, notes = apply_safe_fixes(clean)
        self.assertEqual(fixed, clean)
        self.assertEqual(notes, [])


class CapabilityTest(unittest.TestCase):
    def test_delivery_and_meta(self):
        d = ReviewCapability().run("", {"bad.py": BAD}, OfflineBackend())
        self.assertGreater(d.meta["alta"], 0)
        self.assertEqual(d.meta["totale"], len(review_source("bad.py", BAD)))
        self.assertTrue(d.sintesi)
        self.assertIn("bad.py", d.codice)
        self.assertTrue(d.limiti)

    def test_clean_file_meta_zero(self):
        d = ReviewCapability().run("", {"ok.py": "def f():\n    return 1\n"}, OfflineBackend())
        self.assertEqual(d.meta["alta"], 0)
        self.assertEqual(d.meta["totale"], 0)


if __name__ == "__main__":
    unittest.main()
