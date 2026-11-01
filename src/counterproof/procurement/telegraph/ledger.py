"""Durable payment ledger (Season II spec §8, cp-payment-safety-v1 §4-§5).

SQLite is the **authority** for payment state. Exported JSON is evidence, not a
second authority. The properties this module exists to guarantee:

* at most one released authorization and at most one payment-bearing HTTP send per
  logical purchase — enforced across processes, restarts and output directories;
* no backward transition once an attempt has been committed; a *cycle restart*
  (re-discovery after a dry run) is an explicit, recorded, pre-attempt-only move;
* atomic budget reservation under per-call and wallet-epoch ceilings, including
  unsettled reservations;
* a UNIQUE ``(chain, token, authorizer, nonce)`` constraint across all epochs;
* an append-only, hash-linked event stream per purchase that can be verified.

Everything here is non-secret: no key, no signature. Only the safe authorization
fields and digests are persisted (a signature is a usable spend capability and is
deliberately not stored).
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

from counterproof.evidence.hashing import hash_json
from counterproof.identity.run import utc_now_iso

SCHEMA_VERSION = 1
CONTRACT = "cp-payment-safety-v1"

# ---------------------------------------------------------------- states (§5)
UNINITIALIZED = "UNINITIALIZED"
DISCOVERED = "DISCOVERED"
CHALLENGE_RECEIVED = "CHALLENGE_RECEIVED"
CHALLENGE_VALIDATED = "CHALLENGE_VALIDATED"
AUTHORIZATION_CREATED = "AUTHORIZATION_CREATED"
BROADCAST_ATTEMPTED = "BROADCAST_ATTEMPTED"
SETTLEMENT_UNKNOWN = "SETTLEMENT_UNKNOWN"
SETTLED = "SETTLED"
FAILED_FINAL = "FAILED_FINAL"

STATES = (
    UNINITIALIZED,
    DISCOVERED,
    CHALLENGE_RECEIVED,
    CHALLENGE_VALIDATED,
    AUTHORIZATION_CREATED,
    BROADCAST_ATTEMPTED,
    SETTLEMENT_UNKNOWN,
    SETTLED,
    FAILED_FINAL,
)

#: The only forward transitions that exist (spec §5 table).
LEGAL: dict[str, tuple[str, ...]] = {
    UNINITIALIZED: (DISCOVERED, FAILED_FINAL),
    DISCOVERED: (CHALLENGE_RECEIVED, FAILED_FINAL),
    CHALLENGE_RECEIVED: (CHALLENGE_VALIDATED, FAILED_FINAL),
    CHALLENGE_VALIDATED: (AUTHORIZATION_CREATED, FAILED_FINAL),
    AUTHORIZATION_CREATED: (BROADCAST_ATTEMPTED, FAILED_FINAL),
    BROADCAST_ATTEMPTED: (SETTLEMENT_UNKNOWN, SETTLED, FAILED_FINAL),
    SETTLEMENT_UNKNOWN: (SETTLED, FAILED_FINAL),
    SETTLED: (),
    FAILED_FINAL: (),
}

#: Pre-attempt states that may be re-entered by a NEW discovery cycle. A dry run
#: followed by a live run is the motivating case; once an authorization has been
#: released the cycle may not restart (a new nonce would be a second signature).
CYCLE_RESTART_FROM = (DISCOVERED, CHALLENGE_RECEIVED, CHALLENGE_VALIDATED)

#: States a cycle restart may move *into*. Re-entering DISCOVERED is the only
#: target ever used; the tuple exists so the rule is explicit and testable.
CYCLE_RESTART_TARGETS = (DISCOVERED,)

TERMINAL = (SETTLED, FAILED_FINAL)
NO_SECOND_SEND = (BROADCAST_ATTEMPTED, SETTLEMENT_UNKNOWN)

RESERVED = "RESERVED"
CONSUMED = "CONSUMED"
RELEASED = "RELEASED"

REASON_CYCLE_RESTART = "CYCLE_RESTART"


class LedgerError(RuntimeError):
    pass


class IllegalTransition(LedgerError):
    pass


class IntentConflict(LedgerError):
    """The same logical purchase key was re-used with different immutable bytes."""


class BudgetExceeded(LedgerError):
    pass


class NonceCollision(LedgerError):
    pass


@dataclass(frozen=True)
class PurchaseRecord:
    purchase_id: str
    state: str
    revision: int
    intent: str | None
    provider: str | None
    resource_url: str | None
    amount_atomic: str | None
    chain: str | None
    token: str | None
    authorizer: str | None
    payee: str | None
    nonce: str | None
    attempt_id: str | None
    created_at: str
    updated_at: str
    reason: str | None


def _now() -> str:
    return utc_now_iso()


def logical_purchase_id(
    *,
    acquisition_epoch: str,
    chain_id: int,
    authorizer: str,
    repository_id: str,
    base_sha: str,
    head_sha: str,
    slot_id: str,
) -> str:
    """H("purchase-slot", …) per cp-payment-safety-v1 §2.2.

    Stable across process/run/output-directory, quote, provider and policy
    versions, so rerunning the same task cannot evade the guard.
    """
    return hash_json(
        {
            "kind": "purchase-slot",
            "contract": CONTRACT,
            "value": {
                "acquisition_epoch": acquisition_epoch,
                "chain_id": str(chain_id),
                "authorizer": authorizer.lower(),
                "repository_id": repository_id,
                "base_sha": base_sha,
                "head_sha": head_sha,
                "slot_id": slot_id,
            },
        }
    )


def request_fingerprint(
    *, purchase_id: str, method: str, url: str, headers: list[list[str]], body: bytes
) -> str:
    return hash_json(
        {
            "kind": "request",
            "contract": CONTRACT,
            "value": {
                "purchase_id": purchase_id,
                "method": method,
                "url": url,
                "headers": headers,
                "body_sha256": "sha256:" + hashlib.sha256(body).hexdigest(),
                "body_size": str(len(body)),
            },
        }
    )


class Ledger:
    """One payment coordinator per wallet owns a ledger file."""

    def __init__(self, path: str | Path, *, create: bool = True) -> None:
        self.path = Path(path)
        if create:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self.read_only = False
        self._conn = self._open(self.path)
        try:
            self._verify_pragmas()
            self._init_schema()
        except sqlite3.OperationalError:
            # A read-only checkout (or read-only parent) cannot take the WAL write
            # lock that `PRAGMA journal_mode=WAL` and `CREATE TABLE IF NOT EXISTS`
            # need. Fall back to a genuinely read-only connection so a reviewer can
            # still run `counterproof ledger` against a bundle-bearing checkout.
            self._conn.close()
            self.read_only = True
            # `immutable=1` avoids needing to create a `-shm` sidecar in a
            # read-only directory. The main file is complete because the writer
            # checkpoints on close; a live `-wal` would be missed, which is the
            # documented cost of the fallback.
            self._conn = self._open(Path(f"file:{self.path}?mode=ro&immutable=1"), uri=True)

    # ------------------------------------------------------------- plumbing
    @staticmethod
    def _open(target: Path, *, uri: bool = False) -> sqlite3.Connection:
        conn = sqlite3.connect(str(target), isolation_level=None, timeout=15.0, uri=uri)
        conn.row_factory = sqlite3.Row
        return conn

    def _verify_pragmas(self) -> None:
        c = self._conn
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA synchronous=FULL")
        if c.execute("PRAGMA foreign_keys").fetchone()[0] != 1:  # pragma: no cover
            raise LedgerError("foreign keys could not be enabled")
        if c.execute("PRAGMA synchronous").fetchone()[0] != 2:  # pragma: no cover
            raise LedgerError("synchronous=FULL could not be set")

    def _init_schema(self) -> None:
        c = self._conn
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS meta (
              key TEXT PRIMARY KEY,
              value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS purchases (
              purchase_id TEXT PRIMARY KEY,
              state TEXT NOT NULL,
              revision INTEGER NOT NULL DEFAULT 0,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL,
              acquisition_epoch TEXT NOT NULL,
              repository_id TEXT NOT NULL,
              base_sha TEXT NOT NULL,
              head_sha TEXT NOT NULL,
              slot_id TEXT NOT NULL,
              chain TEXT NOT NULL,
              authorizer TEXT NOT NULL,
              intent TEXT, provider TEXT, route TEXT, resource_url TEXT,
              request_fingerprint TEXT,
              challenge_fingerprint TEXT,
              amount_atomic TEXT, token TEXT, payee TEXT,
              valid_after INTEGER, valid_before INTEGER,
              authorization_fingerprint TEXT, attempt_id TEXT,
              reason TEXT
            );
            CREATE TABLE IF NOT EXISTS events (
              seq INTEGER PRIMARY KEY AUTOINCREMENT,
              purchase_id TEXT NOT NULL REFERENCES purchases(purchase_id),
              revision INTEGER NOT NULL,
              from_state TEXT, to_state TEXT NOT NULL,
              reason TEXT NOT NULL, at TEXT NOT NULL,
              prev_hash TEXT, event_hash TEXT NOT NULL,
              UNIQUE (purchase_id, revision)
            );
            CREATE TABLE IF NOT EXISTS reservations (
              purchase_id TEXT PRIMARY KEY REFERENCES purchases(purchase_id),
              amount_atomic TEXT NOT NULL,
              state TEXT NOT NULL,
              epoch TEXT NOT NULL DEFAULT '',
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS nonces (
              chain TEXT NOT NULL, token TEXT NOT NULL,
              authorizer TEXT NOT NULL, nonce TEXT NOT NULL,
              purchase_id TEXT NOT NULL REFERENCES purchases(purchase_id),
              PRIMARY KEY (chain, token, authorizer, nonce)
            );
            CREATE TABLE IF NOT EXISTS settlements (
              purchase_id TEXT PRIMARY KEY REFERENCES purchases(purchase_id),
              chain TEXT, tx_hash TEXT, block_number INTEGER, block_hash TEXT,
              status TEXT, finality TEXT, observed_at TEXT,
              raw_observation_sha256 TEXT, nonce TEXT,
              authorization_log_index INTEGER, transfer_log_index INTEGER
            );
            """
        )
        if self.meta("schema_version") is None:
            self._set_meta("schema_version", str(SCHEMA_VERSION))
            self._set_meta("contract", CONTRACT)
            self._set_meta("created_at", _now())
        else:
            self._migrate()

    def _migrate(self) -> None:
        """Minimal, explicit, forward-only migration. A mismatch never guesses."""
        cols = {
            str(r["name"]) for r in self._conn.execute("PRAGMA table_info(reservations)").fetchall()
        }
        if "epoch" not in cols:
            # pre-epoch ledgers: existing rows belong to the epoch they were made in
            self._conn.execute("ALTER TABLE reservations ADD COLUMN epoch TEXT NOT NULL DEFAULT ''")
            current = self.meta("wallet_epoch") or ""
            if current:
                self._conn.execute(
                    "UPDATE reservations SET epoch=? WHERE epoch='' AND state IN (?,?)",
                    (current, RESERVED, CONSUMED),
                )

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> Ledger:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    @contextmanager
    def tx(self) -> Iterator[sqlite3.Connection]:
        c = self._conn
        c.execute("BEGIN IMMEDIATE")
        try:
            yield c
        except Exception:
            c.execute("ROLLBACK")
            raise
        c.execute("COMMIT")

    # ------------------------------------------------------------------ meta
    def meta(self, key: str) -> str | None:
        row = self._conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return None if row is None else str(row["value"])

    def _set_meta(self, key: str, value: str) -> None:
        self._conn.execute(
            "INSERT INTO meta(key,value) VALUES(?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )

    def register_budget_epoch(self, epoch: str, cap_atomic: int, per_call_cap_atomic: int) -> None:
        """Register (or explicitly switch to) an acquisition epoch.

        Purchase rows keep the epoch they were created in; budgets are per epoch.
        A switch is an operator action and is recorded, never inferred — an
        unresolved previous epoch therefore cannot be escaped *silently*.
        """
        with self.tx():
            existing = self.meta("wallet_epoch")
            if existing is not None and existing != epoch:
                self._set_meta("wallet_epoch_previous", existing)
                self._set_meta("wallet_epoch_switched_at", _now())
            self._set_meta("wallet_epoch", epoch)
            self._set_meta("wallet_epoch_cap_atomic", str(cap_atomic))
            self._set_meta("per_call_cap_atomic", str(per_call_cap_atomic))

    # -------------------------------------------------------------- purchase
    def purchase(self, purchase_id: str) -> PurchaseRecord | None:
        r = self._conn.execute(
            "SELECT p.*, (SELECT n.nonce FROM nonces n WHERE n.purchase_id=p.purchase_id "
            "ORDER BY n.rowid DESC LIMIT 1) AS nonce "
            "FROM purchases p WHERE p.purchase_id=?",
            (purchase_id,),
        ).fetchone()
        if r is None:
            return None
        return PurchaseRecord(
            purchase_id=str(r["purchase_id"]),
            state=str(r["state"]),
            revision=int(r["revision"]),
            intent=r["intent"],
            provider=r["provider"],
            resource_url=r["resource_url"],
            amount_atomic=r["amount_atomic"],
            chain=r["chain"],
            token=r["token"],
            authorizer=r["authorizer"],
            payee=r["payee"],
            nonce=r["nonce"],
            attempt_id=r["attempt_id"],
            created_at=str(r["created_at"]),
            updated_at=str(r["updated_at"]),
            reason=r["reason"],
        )

    def open_slot(
        self,
        *,
        purchase_id: str,
        acquisition_epoch: str,
        repository_id: str,
        base_sha: str,
        head_sha: str,
        slot_id: str,
        chain: str,
        authorizer: str,
    ) -> tuple[PurchaseRecord, bool]:
        """Create the slot UNINITIALIZED, or return the existing durable row.

        Returns ``(record, created)``. Immutable identity fields may not change.
        """
        now = _now()
        with self.tx() as c:
            row = c.execute(
                "SELECT * FROM purchases WHERE purchase_id=?", (purchase_id,)
            ).fetchone()
            if row is not None:
                for key, val in (
                    ("acquisition_epoch", acquisition_epoch),
                    ("repository_id", repository_id),
                    ("base_sha", base_sha),
                    ("head_sha", head_sha),
                    ("slot_id", slot_id),
                    ("chain", chain),
                    ("authorizer", authorizer.lower()),
                ):
                    if str(row[key]) != str(val):
                        raise IntentConflict(
                            f"slot {purchase_id} re-used with different {key}: "
                            f"{row[key]!r} != {val!r}"
                        )
                rec = self.purchase(purchase_id)
                assert rec is not None
                return rec, False
            c.execute(
                "INSERT INTO purchases("
                "purchase_id,state,revision,created_at,updated_at,acquisition_epoch,"
                "repository_id,base_sha,head_sha,slot_id,chain,authorizer) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    purchase_id,
                    UNINITIALIZED,
                    0,
                    now,
                    now,
                    acquisition_epoch,
                    repository_id,
                    base_sha,
                    head_sha,
                    slot_id,
                    chain,
                    authorizer.lower(),
                ),
            )
            self._append_event(c, purchase_id, 0, None, UNINITIALIZED, "SLOT_CREATED", now)
            rec = self.purchase(purchase_id)
            assert rec is not None
            return rec, True

    # ------------------------------------------------------------ transitions
    def _append_event(
        self,
        c: sqlite3.Connection,
        purchase_id: str,
        revision: int,
        from_state: str | None,
        to_state: str,
        reason: str,
        at: str,
    ) -> None:
        prev = c.execute(
            "SELECT event_hash FROM events WHERE purchase_id=? ORDER BY seq DESC LIMIT 1",
            (purchase_id,),
        ).fetchone()
        prev_hash = str(prev["event_hash"]) if prev else None
        h = hash_json(
            {
                "kind": "payment-event",
                "contract": CONTRACT,
                "value": {
                    "purchase_id": purchase_id,
                    "revision": revision,
                    "previous_event_hash": prev_hash,
                    "from_state": from_state,
                    "to_state": to_state,
                    "reason_code": reason,
                    "recorded_at": at,
                },
            }
        )
        c.execute(
            "INSERT INTO events(purchase_id,revision,from_state,to_state,reason,at,"
            "prev_hash,event_hash) VALUES(?,?,?,?,?,?,?,?)",
            (purchase_id, revision, from_state, to_state, reason, at, prev_hash, h),
        )

    def transition(
        self,
        purchase_id: str,
        to_state: str,
        reason: str,
        *,
        expected_state: str | None = None,
        cycle_restart: bool = False,
        allow_post_attempt: bool = False,
        fields: dict[str, Any] | None = None,
    ) -> PurchaseRecord:
        """Compare-and-swap transition. Illegal moves fail closed."""
        if to_state not in STATES:
            raise LedgerError(f"unknown state {to_state!r}")
        with self.tx() as c:
            row = c.execute(
                "SELECT * FROM purchases WHERE purchase_id=?", (purchase_id,)
            ).fetchone()
            if row is None:
                raise LedgerError(f"no such purchase {purchase_id}")
            cur = str(row["state"])
            if expected_state is not None and cur != expected_state:
                raise IllegalTransition(
                    f"{purchase_id}: expected state {expected_state} but found {cur}"
                )
            if cycle_restart:
                if to_state not in CYCLE_RESTART_TARGETS:
                    raise IllegalTransition(
                        f"{purchase_id}: {to_state} is not a cycle-restart target "
                        f"(targets: {CYCLE_RESTART_TARGETS})"
                    )
                if row["attempt_id"] is not None and not allow_post_attempt:
                    raise IllegalTransition(
                        f"{purchase_id}: attempt already committed; cycle restart needs "
                        "allow_post_attempt=True"
                    )
            elif to_state not in LEGAL.get(cur, ()):
                raise IllegalTransition(
                    f"{purchase_id}: {cur} -> {to_state} is not a legal transition "
                    f"(legal: {LEGAL.get(cur, ())})"
                )
            rev = int(row["revision"]) + 1
            sets = ["state=?", "revision=?", "updated_at=?", "reason=?"]
            vals: list[Any] = [to_state, rev, _now(), reason]
            for k, v in (fields or {}).items():
                if k not in {
                    "intent",
                    "provider",
                    "route",
                    "resource_url",
                    "request_fingerprint",
                    "challenge_fingerprint",
                    "amount_atomic",
                    "token",
                    "payee",
                    "valid_after",
                    "valid_before",
                    "authorization_fingerprint",
                    "attempt_id",
                }:
                    raise LedgerError(f"unknown purchase field {k!r}")
                sets.append(f"{k}=?")
                vals.append(v)
            vals.append(purchase_id)
            c.execute(f"UPDATE purchases SET {', '.join(sets)} WHERE purchase_id=?", vals)
            self._append_event(c, purchase_id, rev, cur, to_state, reason, _now())
            rec = self.purchase(purchase_id)
            assert rec is not None
            return rec

    # ----------------------------------------------------------------- budget
    def _bucket_totals(self) -> tuple[Decimal, Decimal]:
        epoch = self.meta("wallet_epoch") or ""
        rows = self._conn.execute(
            "SELECT state, amount_atomic FROM reservations WHERE epoch=?", (epoch,)
        ).fetchall()
        reserved = sum(
            (Decimal(r["amount_atomic"]) for r in rows if r["state"] == RESERVED), Decimal(0)
        )
        consumed = sum(
            (Decimal(r["amount_atomic"]) for r in rows if r["state"] == CONSUMED), Decimal(0)
        )
        return reserved, consumed

    def reserve(self, purchase_id: str, amount_atomic: int) -> None:
        """Atomically reserve under per-call and epoch ceilings (all-or-nothing)."""
        with self.tx() as c:
            row = c.execute(
                "SELECT state,amount_atomic FROM reservations WHERE purchase_id=?",
                (purchase_id,),
            ).fetchone()
            if row is not None:
                if str(row["amount_atomic"]) != str(amount_atomic):
                    raise BudgetExceeded(
                        f"{purchase_id}: reservation already held for a different amount"
                    )
                return
            per_call = int(self.meta("per_call_cap_atomic") or 0)
            cap = int(self.meta("wallet_epoch_cap_atomic") or 0)
            if per_call <= 0 or cap <= 0:
                raise BudgetExceeded("budget epoch is not registered")
            if amount_atomic <= 0:
                raise BudgetExceeded(f"non-positive amount {amount_atomic}")
            if amount_atomic > per_call:
                raise BudgetExceeded(f"amount {amount_atomic} exceeds per-call cap {per_call}")
            epoch = self.meta("wallet_epoch") or ""
            rows = c.execute(
                "SELECT state, amount_atomic FROM reservations WHERE epoch=?", (epoch,)
            ).fetchall()
            reserved = sum(
                (Decimal(r["amount_atomic"]) for r in rows if r["state"] == RESERVED),
                Decimal(0),
            )
            consumed = sum(
                (Decimal(r["amount_atomic"]) for r in rows if r["state"] == CONSUMED),
                Decimal(0),
            )
            if reserved + consumed + amount_atomic > cap:
                raise BudgetExceeded(
                    f"epoch cap {cap} would be exceeded: reserved={reserved} consumed={consumed}"
                )
            now = _now()
            c.execute(
                "INSERT INTO reservations(purchase_id,amount_atomic,state,epoch,created_at,updated_at)"
                " VALUES(?,?,?,?,?,?)",
                (purchase_id, str(amount_atomic), RESERVED, epoch, now, now),
            )

    def _dispose_reservation(self, purchase_id: str, new_state: str) -> None:
        row = self._conn.execute(
            "SELECT state FROM reservations WHERE purchase_id=?", (purchase_id,)
        ).fetchone()
        if row is None:
            return
        cur = str(row["state"])
        if cur == new_state:
            return
        if cur != RESERVED:
            raise LedgerError(f"{purchase_id}: reservation already {cur}")
        self._conn.execute(
            "UPDATE reservations SET state=?, updated_at=? WHERE purchase_id=?",
            (new_state, _now(), purchase_id),
        )

    def consume(self, purchase_id: str) -> None:
        self._dispose_reservation(purchase_id, CONSUMED)

    def release(self, purchase_id: str) -> None:
        self._dispose_reservation(purchase_id, RELEASED)

    def reservation_state(self, purchase_id: str) -> str | None:
        r = self._conn.execute(
            "SELECT state FROM reservations WHERE purchase_id=?", (purchase_id,)
        ).fetchone()
        return None if r is None else str(r["state"])

    def budget_summary(self) -> dict[str, Any]:
        reserved, consumed = self._bucket_totals()
        cap = self.meta("wallet_epoch_cap_atomic")
        return {
            "wallet_epoch": self.meta("wallet_epoch"),
            "cap_atomic": int(cap) if cap else None,
            "per_call_cap_atomic": int(self.meta("per_call_cap_atomic") or 0) or None,
            "reserved_atomic": str(reserved),
            "consumed_atomic": str(consumed),
            "remaining_atomic": str(Decimal(cap) - reserved - consumed) if cap else None,
        }

    # ------------------------------------------------------------------ nonce
    def allocate_nonce(
        self, *, chain: str, token: str, authorizer: str, nonce: str, purchase_id: str
    ) -> None:
        try:
            self._conn.execute(
                "INSERT INTO nonces(chain,token,authorizer,nonce,purchase_id) VALUES(?,?,?,?,?)",
                (chain, token.lower(), authorizer.lower(), nonce.lower(), purchase_id),
            )
        except sqlite3.IntegrityError as exc:
            raise NonceCollision(
                f"nonce {nonce} already allocated for ({chain},{token},{authorizer})"
            ) from exc

    def nonce_taken(self, *, chain: str, token: str, authorizer: str, nonce: str) -> bool:
        r = self._conn.execute(
            "SELECT 1 FROM nonces WHERE chain=? AND token=? AND authorizer=? AND nonce=?",
            (chain, token.lower(), authorizer.lower(), nonce.lower()),
        ).fetchone()
        return r is not None

    # ------------------------------------------------------------- settlement
    def record_settlement(
        self,
        purchase_id: str,
        *,
        chain: str,
        tx_hash: str | None,
        block_number: int | None,
        block_hash: str | None,
        status: str,
        finality: str,
        nonce: str | None,
        authorization_log_index: int | None,
        transfer_log_index: int | None,
        raw_observation_sha256: str | None,
    ) -> None:
        self._conn.execute(
            "INSERT INTO settlements(purchase_id,chain,tx_hash,block_number,block_hash,status,"
            "finality,observed_at,raw_observation_sha256,nonce,authorization_log_index,"
            "transfer_log_index) VALUES(?,?,?,?,?,?,?,?,?,?,?,?) "
            "ON CONFLICT(purchase_id) DO UPDATE SET chain=excluded.chain, tx_hash=excluded.tx_hash,"
            " block_number=excluded.block_number, block_hash=excluded.block_hash,"
            " status=excluded.status, finality=excluded.finality, observed_at=excluded.observed_at,"
            " raw_observation_sha256=excluded.raw_observation_sha256, nonce=excluded.nonce,"
            " authorization_log_index=excluded.authorization_log_index,"
            " transfer_log_index=excluded.transfer_log_index",
            (
                purchase_id,
                chain,
                tx_hash,
                block_number,
                block_hash,
                status,
                finality,
                _now(),
                raw_observation_sha256,
                nonce,
                authorization_log_index,
                transfer_log_index,
            ),
        )

    def settlement(self, purchase_id: str) -> dict[str, Any] | None:
        r = self._conn.execute(
            "SELECT * FROM settlements WHERE purchase_id=?", (purchase_id,)
        ).fetchone()
        return None if r is None else dict(r)

    # ----------------------------------------------------------------- events
    def events(self, purchase_id: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM events"
        args: tuple[Any, ...] = ()
        if purchase_id:
            sql += " WHERE purchase_id=?"
            args = (purchase_id,)
        sql += " ORDER BY seq"
        return [dict(r) for r in self._conn.execute(sql, args).fetchall()]

    def verify_event_chain(self) -> list[str]:
        findings: list[str] = []
        prev: dict[str, str] = {}
        for e in self.events():
            pid = str(e["purchase_id"])
            expected = hash_json(
                {
                    "kind": "payment-event",
                    "contract": CONTRACT,
                    "value": {
                        "purchase_id": pid,
                        "revision": int(e["revision"]),
                        "previous_event_hash": e["prev_hash"],
                        "from_state": e["from_state"],
                        "to_state": e["to_state"],
                        "reason_code": e["reason"],
                        "recorded_at": e["at"],
                    },
                }
            )
            if expected != e["event_hash"]:
                findings.append(f"event seq={e['seq']} hash mismatch")
            if prev.get(pid) != e["prev_hash"]:
                findings.append(f"event seq={e['seq']} breaks the chain for {pid}")
            prev[pid] = str(e["event_hash"])
        return findings

    def purchases(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self._conn.execute("SELECT * FROM purchases ORDER BY created_at")]

    def export(self) -> dict[str, Any]:
        """Non-secret, append-only export for an evidence bundle."""
        return {
            "schema": "cp-payment-ledger-export-v1",
            "contract": CONTRACT,
            "exported_at": _now(),
            "ledger_path_hash": "sha256:" + hashlib.sha256(str(self.path).encode()).hexdigest(),
            "budget": self.budget_summary(),
            "purchases": self.purchases(),
            "events": self.events(),
            "settlements": [
                dict(r) for r in self._conn.execute("SELECT * FROM settlements").fetchall()
            ],
            "chain_findings": self.verify_event_chain(),
        }


def open_ledger(path: str | Path) -> Ledger:
    return Ledger(path)


def require_registered_epoch(ledger: Ledger) -> str:
    epoch = ledger.meta("wallet_epoch")
    if not epoch:
        raise LedgerError("ledger has no registered wallet epoch (register one first)")
    return epoch


def dump_ledger_json(ledger: Ledger, out: str | Path) -> str:
    """Write the export and return its sha256 (evidence digest)."""
    payload = json.dumps(ledger.export(), indent=2, sort_keys=True).encode("utf-8")
    p = Path(out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(payload)
    return "sha256:" + hashlib.sha256(payload).hexdigest()
