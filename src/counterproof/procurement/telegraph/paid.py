"""One-shot paid transport and receipt decoding (Season II spec §7, §9).

The irreversible boundary is *releasing the signed header*. Everything around it
is deliberately explicit:

  * ``commit_attempt`` happens in the ledger BEFORE the socket write;
  * exactly ONE application-layer HTTP submission is made — no redirect, no
    library retry, no replay;
  * whatever comes back (200, 402, 429, 500, partial) is captured as bytes and
    hashed locally, because HTTP failure never means unpaid;
  * receipts are decoded as *claims* only. They are recorded as
    PRESENT / NOT_PROVIDED / UNPARSEABLE and never promoted to settlement proof.

Nothing here holds a private key. The signature header is a value passed in.
"""

from __future__ import annotations

import base64
import binascii
import json
from dataclasses import dataclass, field

from counterproof.evidence.hashing import hash_bytes
from counterproof.procurement.telegraph.http import HttpClient, HttpResponse

PAYMENT_SIGNATURE_HEADER = "PAYMENT-SIGNATURE"
PAYMENT_RESPONSE_HEADER = "payment-response"
TELEGRAPH_RECEIPT_HEADER = "x-telegraph-receipt"

MAX_HEADER_BYTES = 32 * 1024
MAX_DECODED_BYTES = 24 * 1024

PRESENT = "PRESENT"
NOT_PROVIDED = "NOT_PROVIDED"
UNPARSEABLE = "UNPARSEABLE"
TRUNCATED = "TRUNCATED"


@dataclass(frozen=True)
class ReceiptClaim:
    """A receipt as *observed*. Never as truth."""

    header_name: str
    status: str  # PRESENT | NOT_PROVIDED | UNPARSEABLE | TRUNCATED
    raw_b64: str | None
    raw_sha256: str | None
    decoded: dict[str, object] | None
    error: str | None = None
    notes: list[str] = field(default_factory=list)

    def as_evidence(self) -> dict[str, object]:
        return {
            "header_name": self.header_name,
            "status": self.status,
            "raw_b64_sha256": self.raw_sha256,
            "raw_b64_bytes": len(self.raw_b64) if self.raw_b64 else None,
            "decoded": self.decoded,
            "error": self.error,
            "notes": list(self.notes),
            "claim_only": True,
        }


def _decode_json_header(name: str, value: str | None) -> ReceiptClaim:
    if value is None or not value.strip():
        return ReceiptClaim(name, NOT_PROVIDED, None, None, None)
    raw = value.strip()
    h = hash_bytes(raw.encode())
    if len(raw) > MAX_HEADER_BYTES:
        return ReceiptClaim(
            name,
            TRUNCATED,
            raw[:MAX_HEADER_BYTES],
            h,
            None,
            error=f"header exceeds {MAX_HEADER_BYTES} bytes",
        )
    try:
        blob = base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError) as exc:
        return ReceiptClaim(name, UNPARSEABLE, raw, h, None, error=f"bad base64: {exc}")
    if len(blob) > MAX_DECODED_BYTES:
        return ReceiptClaim(
            name,
            TRUNCATED,
            raw,
            h,
            None,
            error=f"decoded payload exceeds {MAX_DECODED_BYTES} bytes",
        )
    try:
        doc = json.loads(blob)
    except json.JSONDecodeError as exc:
        return ReceiptClaim(name, UNPARSEABLE, raw, h, None, error=f"bad JSON: {exc}")
    if not isinstance(doc, dict):
        return ReceiptClaim(name, UNPARSEABLE, raw, h, None, error="payload is not a JSON object")
    return ReceiptClaim(name, PRESENT, raw, h, doc)


# Fields the Telegraph receipt documents. Absent fields are recorded as absent —
# never invented, never defaulted.
TELEGRAPH_RECEIPT_FIELDS = (
    "receipt_hash",
    "rail",
    "payer",
    "miner",
    "intent",
    "amount_uusdc",
    "epoch_id",
    "settlement",
    "chain",
    "tx_hash",
    "timestamp",
)

SETTLEMENT_FIELDS = (
    "txHash",
    "tx_hash",
    "transaction",
    "network",
    "success",
    "payer",
    "amount",
)


def field_map(decoded: dict[str, object] | None, names: tuple[str, ...]) -> dict[str, object]:
    out: dict[str, object] = {}
    d = decoded or {}
    for n in names:
        out[n] = d[n] if n in d else None
    return out


@dataclass(frozen=True)
class PaidOutcome:
    request_sha256: str
    response_status: int
    response_sha256: str
    response_size: int
    response_headers: list[tuple[str, str]]
    response_bytes: bytes
    payment_response: ReceiptClaim
    telegraph_receipt: ReceiptClaim
    safe_headers: dict[str, str]
    notes: list[str] = field(default_factory=list)

    @property
    def delivered(self) -> bool:
        return self.response_status == 200

    @property
    def transport_failed(self) -> bool:
        return self.response_status == 0

    @classmethod
    def transport_failure(cls, *, request_sha256: str, error: str) -> PaidOutcome:
        """The signature was released but the read failed.

        Not "unpaid": the ledger keeps the attempt and reconciliation must decide.
        """
        return cls(
            request_sha256=request_sha256,
            response_status=0,
            response_sha256=hash_bytes(b""),
            response_size=0,
            response_headers=[],
            response_bytes=b"",
            payment_response=ReceiptClaim("payment-response", NOT_PROVIDED, None, None, None),
            telegraph_receipt=ReceiptClaim("x-telegraph-receipt", NOT_PROVIDED, None, None, None),
            safe_headers={},
            notes=[
                f"transport failure after release: {error}",
                "the authorization may have settled; reconcile before any retry",
            ],
        )

    def as_evidence(self) -> dict[str, object]:
        return {
            "request_sha256": self.request_sha256,
            "response_status": self.response_status,
            "response_sha256": self.response_sha256,
            "response_size": self.response_size,
            "safe_headers": self.safe_headers,
            "payment_response": self.payment_response.as_evidence(),
            "telegraph_receipt": self.telegraph_receipt.as_evidence(),
            "delivered": self.delivered,
            "notes": list(self.notes),
            "http_failure_means_unpaid": False,
        }


SAFE_HEADERS = frozenset(
    {
        "content-type",
        "content-length",
        "date",
        "server",
        "cf-ray",
        "x-request-id",
        "retry-after",
        "payment-response",
        "x-telegraph-receipt",
    }
)


def send_paid_once(
    client: HttpClient,
    *,
    method: str,
    url: str,
    headers: dict[str, str],
    body: bytes,
    payment_signature_header: str,
    timeout: float,
) -> PaidOutcome:
    """Exactly one HTTP submission carrying the signed authorization."""
    send_headers = dict(headers)
    send_headers[PAYMENT_SIGNATURE_HEADER] = payment_signature_header

    resp: HttpResponse = client.request(
        method, url, headers=send_headers, body=body, timeout=timeout
    )

    lower = {k.lower(): v for k, v in resp.headers}
    notes: list[str] = []
    if resp.status == 402:
        notes.append("402 after submission: indistinguishable from unpaid; treat as UNKNOWN")
    elif resp.status != 200:
        notes.append(f"non-200 status {resp.status}: settlement stays UNKNOWN until reconciled")
    if PAYMENT_RESPONSE_HEADER not in lower:
        notes.append("no PAYMENT-RESPONSE header; absent, not fabricated")
    if TELEGRAPH_RECEIPT_HEADER not in lower:
        notes.append("no X-TELEGRAPH-RECEIPT header; absent, not fabricated")

    return PaidOutcome(
        request_sha256=hash_bytes(body),
        response_status=resp.status,
        response_sha256=hash_bytes(resp.body),
        response_size=len(resp.body),
        response_headers=resp.headers,
        response_bytes=resp.body,
        payment_response=_decode_json_header(
            "payment-response", lower.get(PAYMENT_RESPONSE_HEADER)
        ),
        telegraph_receipt=_decode_json_header(
            "x-telegraph-receipt", lower.get(TELEGRAPH_RECEIPT_HEADER)
        ),
        safe_headers={k: v for k, v in lower.items() if k in SAFE_HEADERS},
        notes=notes,
    )
