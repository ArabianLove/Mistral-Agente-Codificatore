"""Capability review: analisi statica via AST + regex, con fix sicuri automatici."""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass

from ..delivery import Delivery, parse_llm_delivery
from ..prompts import PERSONA, REVIEW_TASK

SECRET_NAME = re.compile(r"(?i)(api[_-]?key|secret|token|password|passwd|private[_-]?key|credential)")
SECRET_VALUE = re.compile(
    r"(?i)(sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|ghp_[A-Za-z0-9]{30,}|xox[baprs]-[A-Za-z0-9-]{10,})"
)
TODO_RE = re.compile(r"(?i)\b(TODO|FIXME|HACK|XXX)\b")
MAX_LINE = 100


@dataclass
class Finding:
    file: str
    line: int
    severity: str
    check: str
    message: str
    suggestion: str


def _func_name(func) -> str:
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return ""


def _open_mode_and_encoding(node: ast.Call):
    """Restituisce (mode, has_encoding); mode None se non determinabile in sicurezza."""
    args = node.args
    if any(isinstance(a, ast.Starred) for a in args):
        return None, False
    if any(kw.arg is None for kw in node.keywords):
        return None, False
    mode = None
    if len(args) >= 2:
        m = args[1]
        if isinstance(m, ast.Constant) and isinstance(m.value, str):
            mode = m.value
        else:
            return None, False
    elif len(args) == 1:
        mode = "r"
    for kw in node.keywords:
        if kw.arg == "mode":
            v = kw.value
            if isinstance(v, ast.Constant) and isinstance(v.value, str):
                mode = v.value
            else:
                return None, False
    has_encoding = any(kw.arg == "encoding" for kw in node.keywords)
    if not has_encoding and len(args) >= 4:
        if isinstance(args[3], ast.Constant):
            has_encoding = True
        else:
            return None, False
    return mode, has_encoding


def review_source(path: str, source: str) -> list[Finding]:
    findings: list[Finding] = []
    try:
        tree = ast.parse(source, filename=path)
    except SyntaxError as exc:
        return [
            Finding(path, exc.lineno or 0, "alta", "syntax",
                    f"SyntaxError riga {exc.lineno}: {exc.msg}",
                    "correggi la sintassi e rilancia il controllo")
        ]
    for lineno, line in enumerate(source.splitlines(), start=1):
        if len(line) > MAX_LINE:
            findings.append(Finding(path, lineno, "bassa", "line-length",
                                    f"riga di {len(line)} caratteri (max {MAX_LINE})",
                                    "spezza la riga in più istruzioni"))
        m = TODO_RE.search(line)
        if m:
            findings.append(Finding(path, lineno, "bassa", "todo",
                                    f"marker {m.group(1)} lasciato nel codice",
                                    "risolvi il marker o traccialo in un issue"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            findings.append(Finding(path, node.lineno, "media", "bare-except",
                                    "`except:` nudo intercetta anche KeyboardInterrupt e SystemExit",
                                    "usa `except Exception:` e lascia propagare le eccezioni di sistema"))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            defaults = list(node.args.defaults) + [d for d in node.args.kw_defaults if d is not None]
            for default in defaults:
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    findings.append(Finding(path, node.lineno, "alta", "mutable-default",
                                            f"default mutabile nella firma di `{node.name}`",
                                            "usa `None` come default e crea l'oggetto dentro la funzione"))
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) \
                and isinstance(node.value.value, str) and len(node.value.value) >= 8:
            for target in node.targets:
                name = target.id if isinstance(target, ast.Name) else (target.attr if isinstance(target, ast.Attribute) else "")
                if name and SECRET_NAME.search(name):
                    findings.append(Finding(path, node.lineno, "alta", "secret-hardcoded",
                                            f"possible segreto in chiaro nella variabile `{name}`",
                                            "carica il valore da variabile d'ambiente o da un secret manager"))
        if isinstance(node, ast.Call):
            fname = _func_name(node.func)
            if fname == "open":
                mode, has_encoding = _open_mode_and_encoding(node)
                if mode is not None and not has_encoding and "b" not in mode:
                    findings.append(Finding(path, node.lineno, "media", "open-encoding",
                                            "open() senza encoding esplicito",
                                            'aggiungi `encoding="utf-8"`'))
            elif fname == "print":
                findings.append(Finding(path, node.lineno, "bassa", "print",
                                        "print() in codice di produzione",
                                        "usa il modulo `logging`"))
            elif fname in ("system", "Popen", "run", "call") and isinstance(node.func, ast.Attribute) \
                    and isinstance(node.func.value, ast.Name) and node.func.value.id == "subprocess":
                if any(kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True for kw in node.keywords):
                    findings.append(Finding(path, node.lineno, "alta", "shell-true",
                                            "subprocess con shell=True: rischio command injection",
                                            "passa la lista degli argomenti con shell=False e valida l'input"))
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and SECRET_VALUE.search(node.value):
            findings.append(Finding(path, getattr(node, "lineno", 0), "alta", "secret-pattern",
                                    "stringa che sembra una credenziale in chiaro",
                                    "sposta il segreto fuori dal codice"))
    return findings


def apply_safe_fixes(source: str) -> tuple[str, list[str]]:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return source, []
    lines = source.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))

    def pos(lineno: int, col: int) -> int:
        byte_line = lines[lineno - 1].encode("utf-8")
        char_col = len(byte_line[:col].decode("utf-8", errors="ignore"))
        return offsets[lineno - 1] + char_col

    edits: list[tuple[int, int, str]] = []
    notes: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            start = pos(node.lineno, node.col_offset) + len("except")
            edits.append((start, start, " Exception"))
            notes.append(f"riga {node.lineno}: `except:` -> `except Exception:`")
        if isinstance(node, ast.Call) and _func_name(node.func) == "open" \
                and node.end_lineno is not None and node.end_col_offset is not None:
            mode, has_encoding = _open_mode_and_encoding(node)
            if mode is not None and not has_encoding and "b" not in mode:
                insert_at = pos(node.end_lineno, node.end_col_offset) - 1
                j = insert_at - 1
                while j >= 0 and source[j] in " \t\r\n":
                    j -= 1
                sep = "" if j >= 0 and source[j] == "," else ", "
                edits.append((insert_at, insert_at, sep + 'encoding="utf-8"'))
                notes.append(f'riga {node.lineno}: aggiunto `encoding="utf-8"` a open()')
    if not edits:
        return source, []
    out = source
    for start, end, text in sorted(edits, key=lambda e: e[0], reverse=True):
        out = out[:start] + text + out[end:]
    try:
        ast.parse(out)
    except SyntaxError:
        return source, []
    return out, notes


class ReviewCapability:
    name = "review"

    def run(self, request: str, files: dict[str, str], backend, **kwargs) -> Delivery:
        findings: list[Finding] = []
        for path, source in files.items():
            findings.extend(review_source(path, source))
        counts: dict[str, int] = {}
        for f in findings:
            counts[f.severity] = counts.get(f.severity, 0) + 1
        if getattr(backend, "supports_llm", False):
            user = "File da revisionare:\n\n"
            user += "\n\n".join(f"### {p}\n```python\n{s}\n```" for p, s in files.items())
            if request.strip():
                user += f"\n\nNote dell'utente: {request}"
            d = parse_llm_delivery(backend.complete(PERSONA + "\n" + REVIEW_TASK, user), "python")
            d.meta["alta"] = counts.get("alta", 0)
            d.meta["totale"] = len(findings)
            return d

        fixed: dict[str, tuple[str, list[str]]] = {}
        for path, source in files.items():
            new_source, notes = apply_safe_fixes(source)
            if notes:
                fixed[path] = (new_source, notes)
        order = {"alta": 0, "media": 1, "bassa": 2}
        findings.sort(key=lambda f: (order.get(f.severity, 3), f.file, f.line))
        sintesi = [
            f"Revisione di {len(files)} file: {len(findings)} segnalazioni "
            f"({counts.get('alta', 0)} alta, {counts.get('media', 0)} media, {counts.get('bassa', 0)} bassa)."
        ]
        for f in findings[:5]:
            sintesi.append(f"[{f.severity}] {f.file}:{f.line} `{f.check}` — {f.message}")
        codice_parts = []
        for path, (src, notes) in fixed.items():
            codice_parts.append(f"### {path} (fix automatici: {'; '.join(notes)})\n```python\n{src.rstrip()}\n```")
        if findings:
            codice_parts.append("**Segnalazioni complete:**")
            for f in findings:
                codice_parts.append(f"- `{f.file}:{f.line}` [{f.severity}] **{f.check}** — {f.message}. Suggerimento: {f.suggestion}")
        if not codice_parts:
            codice_parts.append("Nessuna segnalazione: il codice passa tutti i controlli statici.")
        return Delivery(
            sintesi=sintesi,
            codice="\n".join(codice_parts),
            linguaggio="python",
            esecuzione=[
                "applica i fix, poi rilancia `codificatore review <file...>`",
                "in CI il comando esce con codice 1 se ci sono segnalazioni ad alta severità",
            ],
            limiti=[
                "i controlli offline sono euristici (AST + regex): non coprono logica di business, performance o sicurezza applicativa profonda",
                "con un backend LLM configurato la revisione copre anche pattern architetturali e leggibilità",
            ],
            meta={"alta": counts.get("alta", 0), "totale": len(findings)},
        )
