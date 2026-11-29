"""Capability debug: parse del traceback, causa radice e correzione suggerita."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

from ..delivery import Delivery, parse_llm_delivery
from ..prompts import DEBUG_TASK, PERSONA

_FILE_LINE = re.compile(r'^\s*File "(?P<file>.+)", line (?P<line>\d+)')
_IDENT = re.compile(r"[A-Za-z_][\w.]*")

ROOT_CAUSES = {
    "KeyError": ("accesso a una chiave mancante nel dizionario", "usa `dati.get('chiave', default)` oppure verifica `if 'chiave' in dati` prima dell'accesso"),
    "IndexError": ("indice fuori dai limiti della sequenza", "controlla `len(seq)` prima dell'accesso oppure itera con `for` / `enumerate`"),
    "FileNotFoundError": ("il percorso indicato non esiste", "verifica il path con `Path(p).resolve()` e crea le directory con `mkdir(parents=True, exist_ok=True)`"),
    "PermissionError": ("permessi insufficienti sul file o directory", "controlla permessi e ACL, oppure scegli una directory scrivibile"),
    "ModuleNotFoundError": ("modulo non installato o non nel path", "installa il pacchetto (`pip install ...`) o verifica il nome esatto del modulo importato"),
    "ImportError": ("import non riuscito", "verifica nome del modulo, ambiente virtuale attivo e dipendenze installate"),
    "NameError": ("nome non definito in questo scope", "controlla refusi, import mancanti e che la variabile sia definita prima dell'uso"),
    "AttributeError": ("accesso a un attributo inesistente (spesso l'oggetto è None)", "aggiungi un controllo `if obj is not None` o verifica il tipo dell'oggetto"),
    "TypeError": ("operazione su un tipo incompatibile", "converti il tipo (es. `int(x)`) oppure controlla gli argomenti passati alla funzione"),
    "ValueError": ("valore nel tipo giusto ma non valido", "valida l'input e mostra un messaggio d'errore chiaro prima di usarlo"),
    "ZeroDivisionError": ("divisione per zero", "aggiungi una guardia `if denominatore == 0`"),
    "SyntaxError": ("errore di sintassi nel codice", "correggi la riga indicata dal parser: spesso mancano parentesi o l'indentazione"),
    "ConnectionError": ("connessione di rete non riuscita", "gestisci timeout e riprova con backoff; mostra un messaggio chiaro all'utente"),
    "StopIteration": ("iteratore esaurito", "usa `next(it, default)` oppure verifica che l'iteratore non sia vuoto"),
}


@dataclass
class TracebackInfo:
    exception_type: str
    message: str
    file: str | None = None
    line: int | None = None
    source_line: str | None = None
    frames: list = field(default_factory=list)


def parse_traceback(text: str) -> TracebackInfo:
    frames = []
    for line in text.splitlines():
        m = _FILE_LINE.match(line)
        if m:
            frames.append((m.group("file"), int(m.group("line"))))
    exc_type, msg = "", ""
    non_empty = [l.strip() for l in text.splitlines() if l.strip()]
    if non_empty:
        last = non_empty[-1]
        if ":" in last:
            head, _, rest = last.partition(":")
            if _IDENT.fullmatch(head.strip()):
                exc_type, msg = head.strip(), rest.strip()
        if not exc_type:
            exc_type = last
    file, line = frames[-1] if frames else (None, None)
    source_line = None
    if file and line and os.path.isfile(file):
        try:
            with open(file, encoding="utf-8", errors="replace") as fh:
                lines = fh.read().splitlines()
        except OSError:
            lines = []
        if 1 <= line <= len(lines):
            source_line = lines[line - 1].strip()
    return TracebackInfo(exc_type, msg, file, line, source_line, frames)


class DebugCapability:
    name = "debug"

    def run(self, request: str, files: dict[str, str], backend, **kwargs) -> Delivery:
        info = parse_traceback(request)
        if getattr(backend, "supports_llm", False):
            user = request + "\n\nFile sorgenti:\n"
            user += "\n\n".join(f"### {p}\n```python\n{s}\n```" for p, s in files.items())
            return parse_llm_delivery(backend.complete(PERSONA + "\n" + DEBUG_TASK, user), "python")
        return self._offline(request, files, info)

    def _offline(self, request: str, files: dict[str, str], info: TracebackInfo) -> Delivery:
        causa, correzione = ROOT_CAUSES.get(
            info.exception_type,
            (
                "causa non mappata",
                "leggi il traceback dal basso verso l'alto: l'ultima riga è l'eccezione, i frame sopra sono il percorso",
            ),
        )
        sintesi = [
            f"Eccezione `{info.exception_type}` con messaggio `{info.message or '(vuoto)'}`.",
            f"Causa radice probabile: {causa}.",
        ]
        if info.file and info.line:
            where = f"Si manifesta in `{info.file}` riga {info.line}"
            if info.source_line:
                where += f": `{info.source_line}`"
            sintesi.append(where + ".")
        codice_parts = []
        if info.file and info.file in files:
            codice_parts.append(f"### {info.file}\n```python\n{files[info.file].rstrip()}\n```")
        codice_parts.append(f"**Correzione suggerita:** {correzione}")
        return Delivery(
            sintesi=sintesi,
            codice="\n\n".join(codice_parts),
            linguaggio="python",
            esecuzione=[
                "riproduci l'errore con lo stesso input che ha causato il traceback",
                "applica la correzione suggerita e rilancia",
                "aggiungi un test di regressione per questo caso limite",
            ],
            limiti=[
                "l'analisi offline usa euristiche sui tipi di eccezione noti: per cause complesse configura un backend LLM (CODIFICATORE_API_KEY)",
                "la riga sorgente è letta solo se il file è passato con --file o esiste sul disco",
            ],
        )
