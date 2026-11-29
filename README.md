# Mistral-Agente-Codificatore


Agente di sviluppo software in italiano che **crea** codice da zero, **debugga** errori con analisi della causa radice e **revisiona** il codice altrui (bug, sicurezza, performance, leggibilità), consegnando sempre in 4 sezioni: sintesi, codice completo, come eseguirlo, limiti noti.

## Installazione

```bash
pip install -e .          # installa il comando `codificatore`
# oppure senza installazione:
PYTHONPATH=src python3 -m codificatore --help
```

Nessuna dipendenza esterna: solo Python ≥ 3.9 (stdlib).

## Uso

```bash
# 1) CREA — scaffold da una descrizione (scrittura file con -o)
codificatore create "script python cli che legge un csv" -o out/
codificatore create "pagina html di atterraggio" -l html
codificatore create "api fastapi di demo" -o out/

# 2) DEBUG — incolla il traceback (o mettilo in un file) e passa i sorgenti
codificatore debug "$(cat traceback.txt)" -f src/buggy.py
cat traceback.txt | codificatore debug -f src/buggy.py

# 3) REVIEW — analisi statica di uno o più file; exit code 1 se ci sono
#    segnalazioni ad alta severità (utile in CI)
codificatore review src/*.py

# backend attivo (offline di default)
codificatore backend
```

## Backend LLM (opzionale)

Di default l'agente gira **offline** con euristiche deterministiche e testabili. Per le generazioni/analisi approfondite configura un endpoint OpenAI-compatibile via variabili d'ambiente:

```bash
export CODIFICATORE_API_KEY="..."                       # la chiave non va mai committata
export CODIFICATORE_MODEL="gpt-4o-mini"                 # opzionale, default gpt-4o-mini
export CODIFICATORE_BASE_URL="https://api.openai.com/v1" # opzionale
codificatore backend                                    # mostrerà: http
```

`--backend offline` forza sempre la modalità deterministica.

## Struttura

```
src/codificatore/
├── cli.py                  # create | debug | review | backend
├── agent.py                # orchestratore delle capability
├── llm.py                  # OfflineBackend + HttpBackend (OpenAI-compatibile)
├── delivery.py             # formato di consegna in 4 sezioni + parser risposte LLM
├── prompts.py              # persona e task in italiano
└── capabilities/
    ├── create.py           # scaffold deterministico per linguaggio
    ├── debug.py            # parser traceback + cause radice + fix suggerito
    └── review.py           # AST + regex: segreti, except nudo, default mutabili,
                            # shell=True, open() senza encoding, fix auto-sicuri
tests/                      # 25 test unittest
```

## Test

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
# oppure, dopo pip install -e .:
python3 -m unittest discover -s tests -v
```

## Limiti noti

- In modalità offline `create` produce uno **scaffold** pulito e funzionante, non la logica di business completa: per codice specifico serve un backend LLM.
- `review` offline copre controlli statici euristici (AST + regex); non valuta performance o logica applicativa.
- `debug` offline mappa i tipi di eccezione più comuni a cause radice note.
- Il backend HTTP implementa lo schema standard `/chat/completions`: verificalo contro la documentazione del tuo provider prima dell'uso in produzione.

## Sviluppi futuri

- Modalità interattiva (`codificatore chat`) con memoria di sessione
- Estensione dei controlli di review (complessità cicmatica, duplicazione)
- Hook pre-commit che esegue `codificatore review` sui file modificati
- Supporto nativo ad altri provider LLM tramite plugin
