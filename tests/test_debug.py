import os
import tempfile
import unittest

from codificatore.capabilities.debug import DebugCapability, parse_traceback
from codificatore.llm import OfflineBackend

TB = """Traceback (most recent call last):
  File "{path}", line 3, in <module>
    valore = dati["nome"]
KeyError: 'nome'
"""


class ParseTest(unittest.TestCase):
    def test_fields_with_existing_file(self):
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "buggy.py")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write('a = 1\nb = 2\nvalore = dati["nome"]\n')
            info = parse_traceback(TB.format(path=p))
            self.assertEqual(info.exception_type, "KeyError")
            self.assertEqual(info.message, "'nome'")
            self.assertEqual(info.file, p)
            self.assertEqual(info.line, 3)
            self.assertEqual(info.source_line, 'valore = dati["nome"]')
            self.assertEqual(info.frames, [(p, 3)])

    def test_no_frames(self):
        info = parse_traceback("Traceback (most recent call last):\nZeroDivisionError: division by zero")
        self.assertEqual(info.exception_type, "ZeroDivisionError")
        self.assertEqual(info.message, "division by zero")
        self.assertIsNone(info.file)
        self.assertIsNone(info.line)

    def test_bare_exception_line(self):
        info = parse_traceback("Traceback...\nStopIteration")
        self.assertEqual(info.exception_type, "StopIteration")

    def test_traceback_pointing_to_directory_does_not_crash(self):
        with tempfile.TemporaryDirectory() as td:
            info = parse_traceback(f'Traceback\n  File "{td}", line 1, in <module>\nKeyError: \'x\'')
            self.assertIsNone(info.source_line)
            self.assertEqual(info.exception_type, "KeyError")


class CapabilityTest(unittest.TestCase):
    def test_offline_delivery(self):
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "buggy.py")
            src = 'dati = {}\nvalore = dati["nome"]\n'
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(src)
            d = DebugCapability().run(TB.format(path=p), {p: src}, OfflineBackend())
            self.assertTrue(any("KeyError" in s for s in d.sintesi))
            self.assertTrue(any("get(" in s for s in d.sintesi) or "get(" in d.codice)
            self.assertIn(p, d.codice)
            self.assertEqual(d.linguaggio, "python")
            self.assertEqual(len(d.esecuzione), 3)

    def test_unknown_exception_fallback(self):
        d = DebugCapability().run("Traceback\nCustomWeirdError: boom", {}, OfflineBackend())
        self.assertTrue(any("non mappata" in s for s in d.sintesi))


if __name__ == "__main__":
    unittest.main()
