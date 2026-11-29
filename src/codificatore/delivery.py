"""Consegna standard dell'agente: 4 sezioni + parser tolerante per le risposte LLM."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_SECTION_RE = re.compile(r"(?i)\b(sintesi|codice|eseguirlo|limiti)\b")
_FENCE_RE = re.compile(r"```(?P<lang>\w*)\n(?P<body>.*?)```", re.DOTALL)
_HEADER_RE = re.compile(r"^###\s+(?P<path>\S+)\s*$", re.MULTILINE)


@dataclass
class Delivery:
    sintesi: list[str] = field(default_factory=list)
    codice: str = ""
    esecuzione: list[str] = field(default_factory=list)
    limiti: list[str] = field(default_factory=list)
    linguaggio: str = ""
    meta: dict = field(default_factory=dict)

    def render(self) -> str:
        out = ["## 1. Sintesi", ""]
        out += [f"- {s}" for s in self.sintesi] or ["- (nessuna sintesi)"]
        out += ["", "## 2. Codice completo", ""]
        if self.codice.strip():
            if "```" in self.codice:
                out.append(self.codice.rstrip())
            else:
                out.append(f"```{self.linguaggio}")
                out.append(self.codice.rstrip())
                out.append("```")
        else:
            out.append("(nessun codice prodotto)")
        out += ["", "## 3. Come eseguirlo", ""]
        out += [f"- {e}" for e in self.esecuzione] or ["- (nessuna istruzione)"]
        out += ["", "## 4. Limiti noti e sviluppi futuri", ""]
        out += [f"- {l}" for l in self.limiti] or ["- (nessuno)"]
        return "\n".join(out) + "\n"


def _bullets(lines: list[str]) -> list[str]:
    out = []
    for line in lines:
        s = line.strip()
        if not s or s.startswith("```"):
            continue
        out.append(s.lstrip("- ").strip())
    return [b for b in out if b]


def parse_llm_delivery(text: str, linguaggio: str = "") -> Delivery:
    sections: dict[str, list[str]] = {"sintesi": [], "codice": [], "esecuzione": [], "limiti": []}
    mapping = {"sintesi": "sintesi", "codice": "codice", "eseguirlo": "esecuzione", "limiti": "limiti"}
    current = "sintesi"
    in_fence = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            sections[current].append(line)
            continue
        if not in_fence and stripped.startswith("#"):
            m = _SECTION_RE.search(line)
            if m:
                current = mapping[m.group(1).lower()]
                continue
        sections[current].append(line)
    codice = "\n".join(sections["codice"]).strip()
    if not linguaggio:
        fence = _FENCE_RE.search(codice)
        if fence:
            linguaggio = fence.group("lang")
    return Delivery(
        sintesi=_bullets(sections["sintesi"]),
        codice=codice,
        esecuzione=_bullets(sections["esecuzione"]),
        limiti=_bullets(sections["limiti"]),
        linguaggio=linguaggio,
    )


def extract_files_from_markdown(text: str) -> dict[str, str]:
    headers = list(_HEADER_RE.finditer(text))
    files: dict[str, str] = {}
    for i, h in enumerate(headers):
        start = h.end()
        end = headers[i + 1].start() if i + 1 < len(headers) else len(text)
        m = _FENCE_RE.search(text[start:end])
        if m:
            files[h.group("path")] = m.group("body").strip() + "\n"
    if not files:
        m = _FENCE_RE.search(text)
        if m:
            files["output.txt"] = m.group("body").strip() + "\n"
    return files
