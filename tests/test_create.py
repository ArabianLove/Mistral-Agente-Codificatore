import json
import unittest

from codificatore.capabilities.create import CreateCapability, detect_language, scaffold_html, scaffold_javascript, scaffold_python
from codificatore.llm import OfflineBackend


class DetectTest(unittest.TestCase):
    def test_languages(self):
        self.assertEqual(detect_language("crea una pagina html"), "html")
        self.assertEqual(detect_language("script python per file csv"), "python")
        self.assertEqual(detect_language("crea una web api rest"), "python")
        self.assertEqual(detect_language("qualcosa di indefinito"), "python")


class ScaffoldTest(unittest.TestCase):
    def test_python_scaffold(self):
        files = scaffold_python("demo di prova")
        self.assertIn("main.py", files)
        self.assertIn("def main(", files["main.py"])
        self.assertIn('if __name__ == "__main__":', files["main.py"])
        self.assertIn("argparse", files["main.py"])

    def test_api_scaffold(self):
        d = CreateCapability().run("crea una api fastapi di demo", {}, OfflineBackend())
        self.assertIn("requirements.txt", d.meta["files"])
        self.assertIn("FastAPI", d.meta["files"]["main.py"])
        self.assertTrue(any("uvicorn" in e for e in d.esecuzione))


class DeliveryTest(unittest.TestCase):
    def test_offline_delivery(self):
        d = CreateCapability().run("script python di demo", {}, OfflineBackend())
        self.assertIn("files", d.meta)
        self.assertIn("main.py", d.meta["files"])
        self.assertTrue(d.sintesi)
        self.assertTrue(d.esecuzione)
        self.assertTrue(d.limiti)
        self.assertIn("```python", d.codice)


class EscapingTest(unittest.TestCase):
    def test_python_scaffold_with_quotes_compiles(self):
        files = scaffold_python('script python "demo" con \\ backslash')
        compile(files["main.py"], "main.py", "exec")

    def test_html_escapes_markup(self):
        page = scaffold_html("<script>alert(1)</script>")["index.html"]
        self.assertNotIn("<script>", page)
        self.assertIn("&lt;script&gt;", page)

    def test_js_escapes_quotes(self):
        js = scaffold_javascript('demo "con virgolette"')["index.js"]
        self.assertIn(json.dumps('demo "con virgolette"'), js)

    def test_api_hint_requires_word_boundary(self):
        d = CreateCapability().run("script python rapido", {}, OfflineBackend())
        self.assertIn("main.py", d.meta["files"])
        self.assertNotIn("requirements.txt", d.meta["files"])


if __name__ == "__main__":
    unittest.main()
