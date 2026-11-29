"""CLI di Codificatore: create | debug | review | backend."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .agent import Agent
from .delivery import extract_files_from_markdown
from .llm import OfflineBackend


def _read_stdin() -> str:
    return sys.stdin.read()


def _read_file(path: str) -> str:
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="codificatore",
        description="Codificatore: agente di sviluppo che codifica, revisiona e debugga codice.",
    )
    parser.add_argument(
        "--backend",
        choices=["auto", "offline"],
        default="auto",
        help="backend LLM: auto usa CODIFICATORE_API_KEY se presente, altrimenti offline",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_create = sub.add_parser("create", help="crea codice da una descrizione")
    p_create.add_argument("request", nargs="?", default=None, help="descrizione del task (se omessa: stdin)")
    p_create.add_argument("--linguaggio", "-l", default=None, help="linguaggio desiderato (python, html, javascript)")
    p_create.add_argument("--output", "-o", default=None, help="directory in cui scrivere i file generati")

    p_debug = sub.add_parser("debug", help="analizza un traceback e propone la causa radice")
    p_debug.add_argument("request", nargs="?", default=None, help="traceback (se omesso: stdin)")
    p_debug.add_argument("--file", "-f", action="append", default=[], help="file sorgente (ripetibile)")

    p_review = sub.add_parser(
        "review",
        help="revisiona file (exit code 1 se ci sono segnalazioni ad alta severità)",
    )
    p_review.add_argument("files", nargs="+", help="file da revisionare")

    sub.add_parser("backend", help="mostra il backend attivo")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    backend = OfflineBackend() if getattr(args, "backend", "auto") == "offline" else None

    if args.command == "backend":
        agent = Agent(backend)
        print(f"backend attivo: {agent.backend_name}")
        return 0

    agent = Agent(backend)

    if args.command == "create":
        request = args.request if args.request is not None else _read_stdin()
        delivery = agent.run("create", request, linguaggio=args.linguaggio)
        if args.output:
            out = Path(args.output)
            out.mkdir(parents=True, exist_ok=True)
            generated = delivery.meta.get("files") or extract_files_from_markdown(delivery.codice)
            for name, content in generated.items():
                target = out / name
                target.write_text(content, encoding="utf-8")
                print(f"scritto: {target}")
        print(delivery.render())
        return 0

    if args.command == "debug":
        request = args.request if args.request is not None else _read_stdin()
        files = {p: _read_file(p) for p in args.file}
        delivery = agent.run("debug", request, files)
        print(delivery.render())
        return 0

    if args.command == "review":
        files = {p: _read_file(p) for p in args.files}
        delivery = agent.run("review", "", files)
        print(delivery.render())
        return 1 if delivery.meta.get("alta", 0) > 0 else 0

    return 2
