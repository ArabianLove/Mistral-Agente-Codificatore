import unittest

from codificatore.delivery import Delivery, extract_files_from_markdown, parse_llm_delivery


class RenderTest(unittest.TestCase):
    def test_four_sections(self):
        d = Delivery(
            sintesi=["riga uno"],
            codice="print(1)",
            esecuzione=["python main.py"],
            limiti=["nessuno"],
            linguaggio="python",
        )
        r = d.render()
        self.assertIn("## 1. Sintesi", r)
        self.assertIn("## 2. Codice completo", r)
        self.assertIn("## 3. Come eseguirlo", r)
        self.assertIn("## 4. Limiti noti", r)
        self.assertIn("```python", r)
        self.assertIn("print(1)", r)

    def test_pre_fenced_codice_not_double_wrapped(self):
        d = Delivery(codice="### a.py\n```python\nx = 1\n```")
        r = d.render()
        self.assertEqual(r.count("```python"), 1)


class ParseTest(unittest.TestCase):
    def test_parse_sections(self):
        text = (
            "## 1. Sintesi\n- causa radice X\n\n"
            "## 2. Codice completo\n```python\nfix()\n```\n\n"
            "## 3. Come eseguirlo\n- rilancia il test\n\n"
            "## 4. Limiti noti\n- analisi euristica\n"
        )
        d = parse_llm_delivery(text)
        self.assertIn("causa radice X", d.sintesi[0])
        self.assertIn("fix()", d.codice)
        self.assertEqual(d.linguaggio, "python")
        self.assertIn("rilancia", d.esecuzione[0])
        self.assertIn("euristica", d.limiti[0])

    def test_headings_inside_fence_stay_in_code(self):
        text = (
            "## 1. Sintesi\n- ok\n\n## 2. Codice completo\n```python\n# codice\n# limiti\nx = 1\n```\n\n"
            "## 3. Come eseguirlo\n- run\n\n## 4. Limiti noti\n- none\n"
        )
        d = parse_llm_delivery(text)
        self.assertIn("# limiti", d.codice)
        self.assertIn("x = 1", d.codice)
        self.assertEqual(d.esecuzione, ["run"])
        self.assertEqual(d.limiti, ["none"])

    def test_multi_file_markdown_preserved(self):
        text = "## 2. Codice completo\n### main.py\n```python\nprint(1)\n```\n\n### README.md\n```md\n# x\n```\n"
        d = parse_llm_delivery(text)
        files = extract_files_from_markdown(d.codice)
        self.assertEqual(files["main.py"], "print(1)\n")
        self.assertEqual(files["README.md"], "# x\n")

    def test_extract_files(self):
        md = "### main.py\n```python\nprint(1)\n```\n\n### README.md\n```md\n# x\n```"
        files = extract_files_from_markdown(md)
        self.assertEqual(files["main.py"], "print(1)\n")
        self.assertEqual(files["README.md"], "# x\n")


if __name__ == "__main__":
    unittest.main()
