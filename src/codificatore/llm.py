"""Backend del modello: interfaccia comune, engine offline deterministico e endpoint OpenAI-compatibile opzionale."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request


class OfflineBackend:
    """Backend deterministico senza rete: le capability usano le proprie euristiche."""

    name = "offline"
    supports_llm = False

    def complete(self, system: str, user: str) -> str:
        raise NotImplementedError("il backend offline non esegue complete(): usa le euristiche delle capability")


class HttpBackend:
    """Backend per qualsiasi endpoint OpenAI-compatibile (schema /chat/completions), configurato via env."""

    name = "http"
    supports_llm = True

    def __init__(self, base_url: str, api_key: str, model: str, timeout: float = 60.0):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def complete(self, system: str, user: str) -> str:
        payload = {
            "model": self.model,
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        req = urllib.request.Request(
            self.base_url + "/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise RuntimeError(f"backend LLM non raggiungibile ({self.base_url}): {exc}") from exc
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError("risposta del backend LLM non valida: atteso choices[0].message.content") from exc


def get_backend() -> OfflineBackend | HttpBackend:
    api_key = os.environ.get("CODIFICATORE_API_KEY")
    if api_key:
        return HttpBackend(
            base_url=os.environ.get("CODIFICATORE_BASE_URL", "https://api.openai.com/v1"),
            api_key=api_key,
            model=os.environ.get("CODIFICATORE_MODEL", "gpt-4o-mini"),
        )
    return OfflineBackend()
