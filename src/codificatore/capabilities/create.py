"""Capability create: scaffold deterministico offline oppure generazione via LLM."""

from __future__ import annotations

import html
import json
import re

from ..delivery import Delivery, extract_files_from_markdown, parse_llm_delivery
from ..prompts import CREATE_TASK, PERSONA

HINTS = [
    ("html", [r"\bhtml\b", r"\bpagina\b", r"\bfrontend\b", r"\blanding\b", r"\bsito\b"]),
    ("javascript", [r"\bjavascript\b", r"\bnodejs\b", r"\bnode\b", r"\bvanilla js\b"]),
    ("python", [r"\bpython\b", r"\bscript\b", r"\bcli\b", r"\bapi\b", r"\bfastapi\b", r"\bflask\b", r"\bdjango\b", r"\bbot\b", r"\bautomazione\b", r"\bcsv\b", r"\bjson\b"]),
]
API_HINT = re.compile(r"(?i)\b(api|fastapi|flask|rest)\b")

EXT_LANG = {".py": "python", ".html": "html", ".js": "javascript", ".md": "markdown", ".txt": "text"}


def detect_language(request: str) -> str:
    r = request.lower()
    for lang, patterns in HINTS:
        if any(re.search(p, r) for p in patterns):
            return lang
    return "python"


def _title(description: str, limit: int = 60) -> str:
    first = description.strip().splitlines()[0] if description.strip() else ""
    return (first[:limit] or "programma di esempio").strip()


def scaffold_python(description: str) -> dict[str, str]:
    title = _title(description, 100)
    main_py = f'''#!/usr/bin/env python3
{title!r}

import argparse
import logging
import sys

logger = logging.getLogger(__name__)

TITLE = {title!r}


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=TITLE)
    parser.add_argument("--verbose", "-v", action="store_true", help="log dettagliato")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )
    try:
        logger.info("avvio: %s", TITLE)
        return 0
    except Exception:
        logger.exception("errore non gestito")
        return 1


if __name__ == "__main__":
    sys.exit(main())
'''
    return {"main.py": main_py}


def scaffold_python_api(description: str) -> dict[str, str]:
    title = _title(description, 80)
    main_py = f'''"""API di esempio."""

from fastapi import FastAPI

TITLE = {title!r}

app = FastAPI(title=TITLE)


@app.get("/health")
def health():
    return {{"status": "ok"}}


@app.get("/")
def root():
    return {{"message": TITLE}}
'''
    return {"main.py": main_py, "requirements.txt": "fastapi\nuvicorn[standard]\n"}


def scaffold_html(description: str) -> dict[str, str]:
    title = html.escape(_title(description))
    return {
        "index.html": f"""<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
</head>
<body>
<h1>{title}</h1>
</body>
</html>
"""
    }


def scaffold_javascript(description: str) -> dict[str, str]:
    return {"index.js": '"use strict";\n\nfunction main() {\n  console.log(' + json.dumps(_title(description)) + ');\n}\n\nmain();\n'}


def _lang_for(name: str) -> str:
    for ext, lang in EXT_LANG.items():
        if name.endswith(ext):
            return lang
    return ""


class CreateCapability:
    name = "create"

    def run(self, request: str, files: dict[str, str], backend, linguaggio: str | None = None, **kwargs) -> Delivery:
        if getattr(backend, "supports_llm", False):
            raw = backend.complete(PERSONA + "\n" + CREATE_TASK, request)
            d = parse_llm_delivery(raw, linguaggio or detect_language(request))
            d.meta["files"] = extract_files_from_markdown(d.codice) if d.codice else {}
            return d

        language = linguaggio or detect_language(request)
        desc = request.strip() or "programma di esempio"
        low = request.lower()
        if language == "html":
            generated = scaffold_html(desc)
        elif language == "javascript":
            generated = scaffold_javascript(desc)
        elif API_HINT.search(low):
            generated = scaffold_python_api(desc)
        else:
            generated = scaffold_python(desc)

        codice_parts = [
            f"### {name}\n```{_lang_for(name)}\n{content.rstrip()}\n```" for name, content in generated.items()
        ]
        sintesi = [
            f"Creato scaffold {language} per: {desc[:80]}",
            f"File generati: {', '.join(generated)}",
        ]
        esecuzione = []
        if "requirements.txt" in generated:
            esecuzione += ["pip install -r requirements.txt", "uvicorn main:app --reload"]
        elif language == "python":
            esecuzione.append("python main.py --help")
        elif language == "html":
            esecuzione.append("apri index.html nel browser")
        else:
            esecuzione.append("node index.js")
        return Delivery(
            sintesi=sintesi,
            codice="\n\n".join(codice_parts),
            linguaggio=language,
            esecuzione=esecuzione,
            limiti=[
                "in modalità offline lo scaffold è deterministico e generico: per codice specifico configura un backend LLM (CODIFICATORE_API_KEY)",
                "lo scaffold non implementa la logica di business: usalo come punto di partenza pulito",
            ],
            meta={"files": generated},
        )
