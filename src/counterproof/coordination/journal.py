"""Append-only coordination journal (the experiment's primary instrument).

One JSONL line per event, hash-chained, secret-free. The journal is what makes the
experiment measurable and independently checkable:

* every state transition, every retry, every human dependency, every recovery;
* sequence numbers are monotonic and the previous line's hash is committed into
  the next, so silent edits are detectable;
* payloads are *safe* projections only — no key, no signature, no raw header.

A journal is written once per coordination run and is never rewritten.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from counterproof.coordination import taxonomy as T
from counterproof.evidence.hashing import hash_json
from counterproof.identity.run import utc_now_iso

SCHEMA = "cp-coordination-event-v1"

#: Actors. Module/process level, not separate model instances.
BUYER = "BUYER_AGENT"
FUNDING = "FUNDING_AGENT"
OBSERVER = "CHAIN_OBSERVER"
RECONCILER = "RECONCILER"
ORCHESTRATOR = "ORCHESTRATOR"
PROVIDER = "PROVIDER_AGENT"


@dataclass
class JournalEvent:
    sequence: int
    timestamp_utc: str
    actor: str
    event: str
    state_before: str | None
    state_after: str | None
    input_hash: str | None
    output_hash: str | None
    human_intervention: str
    error_class: str | None
    failure_class: str | None
    detail: str | None
    data: dict[str, Any] | None
    prev_hash: str | None
    event_hash: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA,
            "sequence": self.sequence,
            "timestamp_utc": self.timestamp_utc,
            "actor": self.actor,
            "event": self.event,
            "state_before": self.state_before,
            "state_after": self.state_after,
            "input_hash": self.input_hash,
            "output_hash": self.output_hash,
            "human_intervention": self.human_intervention,
            "error_class": self.error_class,
            "failure_class": self.failure_class,
            "detail": self.detail,
            "data": self.data,
            "prev_hash": self.prev_hash,
            "event_hash": self.event_hash,
        }


def _event_hash(payload: dict[str, Any]) -> str:
    core = {k: v for k, v in payload.items() if k != "event_hash"}
    return hash_json(core)


@dataclass
class CoordinationJournal:
    """Hash-chained JSONL trace. Append-only; safe to re-read for metrics."""

    path: Path
    coordination_id: str
    _seq: int = 0
    _prev: str | None = None
    _events: list[JournalEvent] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.touch(exist_ok=True)

    # ---------------------------------------------------------------- writing
    def append(
        self,
        *,
        actor: str,
        event: str,
        state_before: str | None = None,
        state_after: str | None = None,
        input_hash: str | None = None,
        output_hash: str | None = None,
        human_intervention: str = T.NONE,
        failure_class: str | None = None,
        detail: str | None = None,
        data: dict[str, Any] | None = None,
    ) -> JournalEvent:
        if human_intervention not in T.INTERVENTIONS:
            raise ValueError(f"unknown intervention {human_intervention!r}")
        if failure_class is not None and failure_class not in T.FAILURE_CLASSES:
            raise ValueError(f"unknown failure class {failure_class!r}")
        self._seq += 1
        payload: dict[str, Any] = {
            "schema": SCHEMA,
            "coordination_id": self.coordination_id,
            "sequence": self._seq,
            "timestamp_utc": utc_now_iso(),
            "actor": actor,
            "event": event,
            "state_before": state_before,
            "state_after": state_after,
            "input_hash": input_hash,
            "output_hash": output_hash,
            "human_intervention": human_intervention,
            "error_class": failure_class,
            "failure_class": failure_class,
            "detail": detail,
            "data": data,
            "prev_hash": self._prev,
        }
        payload["event_hash"] = _event_hash(payload)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload, sort_keys=True) + "\n")
        ev = JournalEvent(
            sequence=payload["sequence"],
            timestamp_utc=payload["timestamp_utc"],
            actor=actor,
            event=event,
            state_before=state_before,
            state_after=state_after,
            input_hash=input_hash,
            output_hash=output_hash,
            human_intervention=human_intervention,
            error_class=failure_class,
            failure_class=failure_class,
            detail=detail,
            data=data,
            prev_hash=self._prev,
            event_hash=payload["event_hash"],
        )
        self._prev = payload["event_hash"]
        self._events.append(ev)
        return ev

    # ---------------------------------------------------------------- reading
    @staticmethod
    def read(path: str | Path) -> list[dict[str, Any]]:
        p = Path(path)
        if not p.is_file():
            return []
        out = []
        for number, line in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1):
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                # Report a broken chain rather than raising out of verify().
                out.append({"malformed_line": number, "raw_length": len(line)})
        return out

    @staticmethod
    def verify(path: str | Path) -> list[str]:
        """Recompute the chain. Returns findings (empty == intact)."""
        findings: list[str] = []
        prev: str | None = None
        expected_seq = 0
        for raw in CoordinationJournal.read(path):
            expected_seq += 1
            if raw.get("sequence") != expected_seq:
                findings.append(f"sequence gap at line {expected_seq}: {raw.get('sequence')}")
            if raw.get("prev_hash") != prev:
                findings.append(f"chain break at sequence {raw.get('sequence')}")
            if _event_hash(raw) != raw.get("event_hash"):
                findings.append(f"event hash mismatch at sequence {raw.get('sequence')}")
            prev = raw.get("event_hash")
        return findings

    # --------------------------------------------------------------- accessors
    @property
    def count(self) -> int:
        return self._seq

    @property
    def head_hash(self) -> str | None:
        return self._prev

    def events(self) -> list[JournalEvent]:
        return list(self._events)

    def as_evidence(self) -> dict[str, Any]:
        return {
            "path": self.path.name,
            "events": self.count,
            "head_hash": self.head_hash,
            "chain_findings": self.verify(self.path),
        }
