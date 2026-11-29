"""Interfaccia comune delle capability."""

from __future__ import annotations

from typing import Protocol

from ..delivery import Delivery
from ..llm import OfflineBackend, HttpBackend


class Capability(Protocol):
    name: str

    def run(
        self,
        request: str,
        files: dict[str, str],
        backend: OfflineBackend | HttpBackend,
        **kwargs,
    ) -> Delivery: ...
