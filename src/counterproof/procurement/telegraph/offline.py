"""Offline replay transport for the demo (Phase 17/23).

``scripts/demo.sh`` must spend nothing and must not need the network. This client
replays a captured-and-then-frozen session: the real miner catalogue shape, a real
402 challenge shape, and a *synthetic* paid response that is labelled as such.

The value of replaying through the same code path is that the demo exercises the
real state machine, the real validation, the real EIP-3009 signing (with a
throwaway key) and the real sandbox — only the transport is frozen.
"""

from __future__ import annotations

import base64
import json
import urllib.parse
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from counterproof.procurement.telegraph.http import HttpResponse

SCHEMA = "cp-offline-session-v1"


class OfflineError(RuntimeError):
    pass


@dataclass
class OfflineSession:
    label: str
    node_url: str
    miners: list[dict[str, Any]]
    challenge: dict[str, Any]
    paid_response: dict[str, Any]
    paid_status: int = 200
    paid_headers: dict[str, str] | None = None
    signal: dict[str, Any] | None = None

    @classmethod
    def load(cls, path: str | Path) -> OfflineSession:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
        if doc.get("schema") != SCHEMA:
            raise OfflineError(f"expected schema {SCHEMA}, got {doc.get('schema')!r}")
        return cls(
            label=str(doc.get("label", "")),
            node_url=str(doc["node_url"]).rstrip("/"),
            miners=list(doc["miners"]),
            challenge=dict(doc["challenge"]),
            paid_response=dict(doc["paid_response"]),
            paid_status=int(doc.get("paid_status", 200)),
            paid_headers={k.lower(): v for k, v in (doc.get("paid_headers") or {}).items()},
            signal=doc.get("signal"),
        )


class ReplayHttpClient:
    """Serves the frozen session through the normal HttpClient interface."""

    name = "replay"

    def __init__(self, session: OfflineSession) -> None:
        self.session = session
        self.calls: list[tuple[str, str, bool]] = []

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        body: bytes | None = None,
        timeout: float = 20.0,
    ) -> HttpResponse:
        low = {k.lower(): v for k, v in (headers or {}).items()}
        paid = "payment-signature" in low
        self.calls.append((method, url, paid))
        parsed = urllib.parse.urlsplit(url)
        if parsed.netloc != urllib.parse.urlsplit(self.session.node_url).netloc:
            raise OfflineError(f"replay only serves {self.session.node_url}, got {url}")

        if parsed.path == "/api/miners":
            return HttpResponse(
                200,
                [("Content-Type", "application/json")],
                json.dumps(self.session.miners).encode(),
            )

        if parsed.path.startswith("/engine/v1/ask/"):
            if not paid:
                raw = json.dumps(self.session.challenge).encode()
                return HttpResponse(
                    402,
                    [
                        ("Content-Type", "application/json"),
                        ("PAYMENT-REQUIRED", base64.b64encode(raw).decode()),
                    ],
                    b"null",
                )
            hdrs = [("Content-Type", "application/json")]
            for k, v in (self.session.paid_headers or {}).items():
                hdrs.append((k, v))
            return HttpResponse(
                self.session.paid_status, hdrs, json.dumps(self.session.paid_response).encode()
            )

        if parsed.path.startswith("/engine/v1/signal/"):
            if self.session.signal is None:
                return HttpResponse(404, [], b"null")
            return HttpResponse(
                200,
                [("Content-Type", "application/json")],
                json.dumps(self.session.signal).encode(),
            )

        raise OfflineError(f"replay has no route for {method} {parsed.path}")
