import ast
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


class EdgeCasesTest(unittest.TestCase):
    def test_non_ascii_columns(self):
        src = 'x = open("café.txt").read()\n'
        fixed, notes = apply_safe_fixes(src)
        self.assertEqual(fixed, 'x = open("café.txt", encoding="utf-8").read()\n')
        ast.parse(fixed)
        self.assertEqual(len(notes), 1)

    def test_except_with_space_before_colon(self):
        src = "try:\n    pass\nexcept :\n    pass\n"
        fixed, _ = apply_safe_fixes(src)
        ast.parse(fixed)
        self.assertIn("except Exception", fixed)

    def test_binary_mode_keyword_untouched(self):
        src = 'f = open("out.bin", mode="wb")\n'
        self.assertEqual(review_source("m.py", src), [])
        fixed, notes = apply_safe_fixes(src)
        self.assertEqual((fixed, notes), (src, []))

    def test_positional_encoding_not_duplicated(self):
        src = 'f = open("a.txt", "r", -1, "utf-8")\n'
        self.assertEqual(review_source("m.py", src), [])
        fixed, notes = apply_safe_fixes(src)
        self.assertEqual((fixed, notes), (src, []))

    def test_trailing_comma_no_double_comma(self):
        src = 'f = open("data.txt",)\n'
        fixed, _ = apply_safe_fixes(src)
        ast.parse(fixed)
        self.assertEqual(fixed, 'f = open("data.txt",encoding="utf-8")\n')

    def test_starred_args_skipped(self):
        src = 'paths = ["a.txt"]\nf = open(*paths)\n'
        self.assertEqual([f for f in review_source("m.py", src) if f.check == "open-encoding"], [])
        fixed, notes = apply_safe_fixes(src)
        self.assertEqual((fixed, notes), (src, []))


class FakeLLM:
    name = "fake"
    supports_llm = True

    def complete(self, system, user):
        return ("## 1. Sintesi\n- tutto ok\n\n## 2. Codice completo\n```python\nx = 1\n```\n\n"
                "## 3. Come eseguirlo\n- lancia\n\n## 4. Limiti noti\n- nessuno\n")


class LlmPathTest(unittest.TestCase):
    def test_review_llm_path_keeps_severity_meta(self):
        d = ReviewCapability().run("", {"bad.py": BAD}, FakeLLM())
        self.assertGreater(d.meta["alta"], 0)
        self.assertIn("x = 1", d.codice)


if __name__ == "__main__":
    unittest.main()
