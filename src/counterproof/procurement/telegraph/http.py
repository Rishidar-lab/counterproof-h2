"""Minimal HTTP client abstraction (Phase 2).

Injectable so tests drive the adapter against captured U3 fixtures with no
network, and the live dry run uses the real urllib client. A 402 is a normal
response here (not an exception): it carries the x402 challenge we need.
"""

from __future__ import annotations

import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Protocol

MAX_BODY = 32 * 1024 * 1024  # cap so a hostile/huge body cannot exhaust host memory


@dataclass(frozen=True)
class HttpResponse:
    status: int
    headers: list[tuple[str, str]]
    body: bytes

    def header(self, name: str) -> str | None:
        nl = name.lower()
        for k, v in self.headers:
            if k.lower() == nl:
                return v
        return None


class HttpClient(Protocol):
    def request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        body: bytes | None = None,
        timeout: float = 20.0,
    ) -> HttpResponse: ...


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: object,
        code: int,
        msg: str,
        headers: object,
        newurl: str,
    ) -> None:
        return None  # never auto-follow; a redirect is surfaced as-is


class UrllibHttpClient:
    """Real client. Does not follow redirects and never retries."""

    name = "urllib"

    def __init__(self) -> None:
        self._opener = urllib.request.build_opener(_NoRedirect())

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        body: bytes | None = None,
        timeout: float = 20.0,
    ) -> HttpResponse:
        req = urllib.request.Request(url, data=body, method=method)
        req.add_header("Accept", "application/json")
        req.add_header("User-Agent", "counterproof-telegraph-adapter/0.2 (dry-run; no payment)")
        for k, v in (headers or {}).items():
            req.add_header(k, v)
        try:
            with self._opener.open(req, timeout=timeout) as resp:
                return HttpResponse(
                    resp.status, list(resp.headers.items()), resp.read(MAX_BODY + 1)[:MAX_BODY]
                )
        except urllib.error.HTTPError as exc:  # 4xx/5xx incl. 402 arrive here
            data = exc.read(MAX_BODY + 1)[:MAX_BODY]
            return HttpResponse(exc.code, list(exc.headers.items()), data)
