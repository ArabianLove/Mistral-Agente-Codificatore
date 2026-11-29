"""Orchestratore: instrada le richieste alle tre capability."""

from __future__ import annotations

from .capabilities.create import CreateCapability
from .capabilities.debug import DebugCapability
from .capabilities.review import ReviewCapability
from .delivery import Delivery
from .llm import get_backend

CAPABILITIES = {
    "create": CreateCapability,
    "debug": DebugCapability,
    "review": ReviewCapability,
}


class Agent:
    def __init__(self, backend=None):
        self.backend = backend if backend is not None else get_backend()
        self._capabilities = {name: cls() for name, cls in CAPABILITIES.items()}

    @property
    def backend_name(self) -> str:
        return getattr(self.backend, "name", type(self.backend).__name__)

    def run(self, capability: str, request: str = "", files: dict[str, str] | None = None, **kwargs) -> Delivery:
        if capability not in self._capabilities:
            raise ValueError(
                f"capability sconosciuta: {capability!r} (disponibili: {', '.join(sorted(self._capabilities))})"
            )
        return self._capabilities[capability].run(request, files or {}, self.backend, **kwargs)
