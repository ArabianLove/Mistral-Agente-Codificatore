# Mistral-Agente-Codificatore

🇮🇹 [Versione italiana](#italiano) · 🇬🇧 [English version](#english)

---

## Italiano

Agente di sviluppo software in italiano che **codifica** da zero, **revisiona** il codice altrui (bug, sicurezza, performance, leggibilità) e **debugga** errori con analisi della causa radice, consegnando sempre in 4 sezioni: sintesi, codice completo, come eseguirlo, limiti noti.

### Installazione

```bash
pip install -e .          # installa il comando `codificatore`
# oppure senza installazione:
PYTHONPATH=src python3 -m codificatore --help
```

Nessuna dipendenza esterna: solo Python ≥ 3.9 (stdlib).

### Uso

```bash
# 1) CODIFICA — scaffold da una descrizione (scrittura file con -o)
codificatore create "script python cli che legge un csv" -o out/
codificatore create "pagina html di atterraggio" -l html
codificatore create "api fastapi di demo" -o out/

# 2) DEBUGGA — incolla il traceback (o mettilo in un file) e passa i sorgenti
codificatore debug "$(cat traceback.txt)" -f src/buggy.py
cat traceback.txt | codificatore debug -f src/buggy.py

# 3) REVISIONA — analisi statica di uno o più file; exit code 1 se ci sono
#    segnalazioni ad alta severità (utile in CI)
codificatore review src/*.py

# backend attivo (offline di default)
codificatore backend
```

### Backend LLM (opzionale)

Di default l'agente gira **offline** con euristiche deterministiche e testabili. Per le generazioni/analisi approfondite configura un endpoint OpenAI-compatibile via variabili d'ambiente:

```bash
export CODIFICATORE_API_KEY="..."                       # la chiave non va mai committata
export CODIFICATORE_MODEL="gpt-4o-mini"                 # opzionale, default gpt-4o-mini
export CODIFICATORE_BASE_URL="https://api.openai.com/v1" # opzionale
codificatore backend                                    # mostrerà: http
```

`--backend offline` forza sempre la modalità deterministica.

### Struttura

```
src/codificatore/
├── cli.py                  # create | debug | review | backend
├── agent.py                # orchestratore delle capability
├── llm.py                  # OfflineBackend + HttpBackend (OpenAI-compatibile)
├── delivery.py             # formato di consegna in 4 sezioni + parser risposte LLM
├── prompts.py              # persona e task in italiano
└── capabilities/
    ├── create.py           # scaffold deterministico per linguaggio
    ├── debug.py            # parser traceback + causa radice + fix suggerito
    └── review.py           # AST + regex: segreti, except nudo, default mutabili,
                            # shell=True, open() senza encoding, fix auto-sicuri
tests/                      # 39 test unittest
```

### Test

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
# oppure, dopo pip install -e .:
python3 -m unittest discover -s tests -v
```

### Limiti noti

- In modalità offline `create` produce uno **scaffold** pulito e funzionante, non la logica di business completa: per codice specifico serve un backend LLM.
- `review` offline copre controlli statici euristici (AST + regex); non valuta performance o logica applicativa.
- `debug` offline mappa i tipi di eccezione più comuni a cause radice note.
- Il backend HTTP implementa lo schema standard `/chat/completions`: verificalo contro la documentazione del tuo provider prima dell'uso in produzione.

### Sviluppi futuri

- Modalità interattiva (`codificatore chat`) con memoria di sessione
- Estensione dei controlli di review (complessità cicmatica, duplicazione)
- Hook pre-commit che esegue `codificatore review` sui file modificati
- Supporto nativo ad altri provider LLM tramite plugin

---

## English

A software development agent that **codes** from scratch, **reviews** other people's code (bugs, security, performance, readability) and **debugs** errors with root-cause analysis, always delivering in 4 sections: summary, full code, how to run it, known limits.

### Installation

```bash
pip install -e .          # installs the `codificatore` command
# or without installing:
PYTHONPATH=src python3 -m codificatore --help
```

No external dependencies: Python ≥ 3.9 (standard library only).

### Usage

```bash
# 1) CODE — scaffold from a description (write files with -o)
codificatore create "python cli script that reads a csv" -o out/
codificatore create "html landing page" -l html
codificatore create "demo fastapi api" -o out/

# 2) DEBUG — paste the traceback (or put it in a file) and pass the sources
codificatore debug "$(cat traceback.txt)" -f src/buggy.py
cat traceback.txt | codificatore debug -f src/buggy.py

# 3) REVIEW — static analysis of one or more files; exit code 1 on
#    high-severity findings (useful in CI)
codificatore review src/*.py

# active backend (offline by default)
codificatore backend
```

### LLM backend (optional)

By default the agent runs **offline** with deterministic, testable heuristics. For deeper generation/analysis, configure an OpenAI-compatible endpoint via environment variables:

```bash
export CODIFICATORE_API_KEY="..."                       # never commit the key
export CODIFICATORE_MODEL="gpt-4o-mini"                 # optional, default gpt-4o-mini
export CODIFICATORE_BASE_URL="https://api.openai.com/v1" # optional
codificatore backend                                    # will show: http
```

`--backend offline` always forces the deterministic mode.

### Structure

```
src/codificatore/
├── cli.py                  # create | debug | review | backend
├── agent.py                # capability orchestrator
├── llm.py                  # OfflineBackend + HttpBackend (OpenAI-compatible)
├── delivery.py             # 4-section delivery format + LLM response parser
├── prompts.py              # persona and tasks in Italian
└── capabilities/
    ├── create.py           # deterministic scaffolds per language
    ├── debug.py            # traceback parser + root cause + suggested fix
    └── review.py           # AST + regex: secrets, bare except, mutable defaults,
                            # shell=True, open() without encoding, safe auto-fixes
tests/                      # 39 unittest tests
```

### Tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
# or, after pip install -e .:
python3 -m unittest discover -s tests -v
```

### Known limits

- In offline mode `create` produces a clean, working **scaffold**, not full business logic: for specific code you need an LLM backend.
- Offline `review` covers heuristic static checks (AST + regex); it does not assess performance or application logic.
- Offline `debug` maps the most common exception types to known root causes.
- The HTTP backend implements the standard `/chat/completions` schema: verify it against your provider's documentation before production use.

### Future work

- Interactive mode (`codificatore chat`) with session memory
- More review checks (cyclomatic complexity, duplication)
- Pre-commit hook running `codificatore review` on changed files
- Native support for other LLM providers via plugins
