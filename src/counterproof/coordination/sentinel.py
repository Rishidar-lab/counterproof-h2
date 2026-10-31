"""H2 sentinel classification: validation state vs the qualifying purchase slot.

Two *deliberately separate* concepts live here:

* a **validation / pre-event** coordination result is informational — it records
  that the pipeline was de-risked, and it must never consume the real H2 slot;
* a **QUALIFYING** completion is the thing that permanently blocks another
  qualifying purchase for its acquisition epoch.

A record is treated as qualifying only when it is *machine-verifiable* — schema
understood, explicit run class, matching epoch, completion inside the event
window, event-window validation recorded, confirmed settlement under policy, a
coordination/purchase identity, and a sealed evidence bundle that exists.

``AUTONOMOUS_SUCCESS`` alone is not qualification: an autonomous run before the
window is a validation result.

Classification never deletes anything. The runner archives non-qualifying
records to ``state/history/`` before a qualifying run starts.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from counterproof.procure import (
    EVENT_WINDOW_END,
    EVENT_WINDOW_START,
    event_window_label,
    in_event_window,
)

#: Schema the original (pre-event validation) marker used.
SCHEMA_V1 = "cp-h2-coordination-complete-v1"
#: Schema the qualifying sentinel uses. Explicit run class + epoch + evidence.
SCHEMA_V2 = "cp-h2-coordination-complete-v2"

RUN_CLASS_QUALIFYING = "QUALIFYING"
RUN_CLASS_VALIDATION = "VALIDATION"

#: Sentinel classification states.
ABSENT = "ABSENT"
MALFORMED = "MALFORMED"
PRE_EVENT_VALIDATION = "PRE_EVENT_VALIDATION"
VALIDATION = "VALIDATION"
LEGACY_UNVERIFIED = "LEGACY_UNVERIFIED"
QUALIFYING = "QUALIFYING"
UNKNOWN = "UNKNOWN"

DEFAULT_EPOCH = "h2-qualifying-1"
HISTORY_DIRNAME = "history"

#: Exit-code contract for ``python -m counterproof.coordination.sentinel gate``.
GATE_PROCEED = 0
GATE_BLOCK = 3


def _now_from_env() -> datetime:
    """Real UTC now, unless ``COUNTERPROOF_NOW`` pins it (tests / manual checks)."""
    raw = os.environ.get("COUNTERPROOF_NOW")
    if raw:
        parsed = parse_timestamp(raw)
        if parsed is not None:
            return parsed
    return datetime.now(UTC)


def parse_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _window_iso(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True)
class SentinelVerdict:
    """What the file at the sentinel path *is* — before asking whether it qualifies."""

    state: str
    path: Path
    record: dict[str, Any] | None = None
    reasons: tuple[str, ...] = ()
    run_class: str | None = None
    epoch: str | None = None
    completed_at: str | None = None

    @property
    def present(self) -> bool:
        return self.state != ABSENT


@dataclass
class GateDecision:
    """The live-run decision: proceed, proceed-after-archive, or block."""

    action: str  # PROCEED | PROCEED_AFTER_ARCHIVE | BLOCK
    state: str
    reason: str
    exit_code: int = GATE_PROCEED
    guidance: str = ""
    path: Path | None = None
    archived_to: Path | None = None
    lines: list[str] = field(default_factory=list)

    @property
    def blocked(self) -> bool:
        return self.action == "BLOCK"


# ------------------------------------------------------------------ classification


def classify(doc: Any, *, path: str | Path) -> SentinelVerdict:
    """Classify a parsed sentinel document. Never raises, never writes."""
    p = Path(path)
    if not isinstance(doc, dict):
        return SentinelVerdict(MALFORMED, p, reasons=("not a JSON object",))

    schema = doc.get("schema")
    if schema == SCHEMA_V2:
        run_class = str(doc.get("run_class") or "")
        epoch = str(doc.get("acquisition_epoch") or "") or None
        completed = doc.get("completed_at")
        if run_class == RUN_CLASS_QUALIFYING:
            return SentinelVerdict(
                QUALIFYING, p, record=doc, run_class=run_class, epoch=epoch, completed_at=completed
            )
        if run_class == RUN_CLASS_VALIDATION:
            ts = parse_timestamp(completed)
            state = (
                PRE_EVENT_VALIDATION if ts is not None and ts < EVENT_WINDOW_START else VALIDATION
            )
            return SentinelVerdict(
                state, p, record=doc, run_class=run_class, epoch=epoch, completed_at=completed
            )
        return SentinelVerdict(
            UNKNOWN,
            p,
            record=doc,
            run_class=run_class,
            epoch=epoch,
            completed_at=completed,
            reasons=(f"v2 schema with unknown run_class {run_class!r}",),
        )

    if schema == SCHEMA_V1:
        ts = parse_timestamp(doc.get("completed_at"))
        if ts is None:
            return SentinelVerdict(
                MALFORMED,
                p,
                record=doc,
                completed_at=doc.get("completed_at"),
                reasons=("v1 schema without a parseable completed_at",),
            )
        if ts < EVENT_WINDOW_START:
            return SentinelVerdict(
                PRE_EVENT_VALIDATION,
                p,
                record=doc,
                completed_at=doc.get("completed_at"),
                reasons=("legacy v1 record completed before the event window",),
            )
        return SentinelVerdict(
            LEGACY_UNVERIFIED,
            p,
            record=doc,
            completed_at=doc.get("completed_at"),
            reasons=("v1 schema has no run_class/epoch: not machine-verifiable",),
        )

    return SentinelVerdict(
        UNKNOWN if schema else MALFORMED,
        p,
        record=doc,
        reasons=(f"unknown schema {schema!r}",) if schema else ("no schema field",),
    )


def load(path: str | Path) -> SentinelVerdict:
    """Read + classify the sentinel path. Missing file -> ABSENT; bad JSON -> MALFORMED."""
    p = Path(path)
    if not p.is_file():
        return SentinelVerdict(ABSENT, p)
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError, UnicodeDecodeError) as exc:
        return SentinelVerdict(MALFORMED, p, reasons=(f"unreadable: {exc}",))
    return classify(doc, path=p)


# --------------------------------------------------------------------- predicate


def is_qualifying(
    doc: Any,
    *,
    expected_epoch: str,
    check_evidence: bool = True,
    manifest_sha256: str | None = None,
) -> tuple[bool, tuple[str, ...]]:
    """True only when every qualifying property holds. Returns (ok, failures)."""
    failures: list[str] = []

    def need(name: str, ok: bool, detail: str) -> None:
        if not ok:
            failures.append(f"{name}: {detail}")

    if not isinstance(doc, dict):
        return False, ("record is not a JSON object",)

    need(
        "schema", doc.get("schema") == SCHEMA_V2, f"expected {SCHEMA_V2}, got {doc.get('schema')!r}"
    )
    need("run_class", doc.get("run_class") == RUN_CLASS_QUALIFYING, f"got {doc.get('run_class')!r}")
    epoch = str(doc.get("acquisition_epoch") or "")
    need(
        "acquisition_epoch",
        bool(epoch) and epoch == expected_epoch,
        f"{epoch!r} != {expected_epoch!r}",
    )

    completed = parse_timestamp(doc.get("completed_at"))
    need(
        "completed_at",
        completed is not None and completed >= EVENT_WINDOW_START,
        f"got {doc.get('completed_at')!r}; must be >= {_window_iso(EVENT_WINDOW_START)}",
    )
    need("event_window_validated", doc.get("event_window_validated") is True, "must be true")
    need("settlement", doc.get("settlement") == "CONFIRMED", f"got {doc.get('settlement')!r}")
    need("coordination_id", bool(str(doc.get("coordination_id") or "")), "missing")
    need("purchase_id", bool(str(doc.get("purchase_id") or "")), "missing")
    need("purchase_count", doc.get("purchase_count") == 1, f"got {doc.get('purchase_count')!r}")

    evidence_dir = str(doc.get("evidence_dir") or "")
    need("evidence_dir", bool(evidence_dir), "missing")
    if check_evidence and evidence_dir:
        d = Path(evidence_dir)
        need("evidence_dir_exists", d.is_dir(), f"{d} does not exist")
        if d.is_dir():
            manifest = d / "manifest.json"
            need("evidence_manifest", manifest.is_file(), f"{manifest} missing")
            if manifest.is_file():
                recorded = manifest_sha256
                if recorded is None:
                    try:
                        recorded = json.loads(manifest.read_text(encoding="utf-8")).get(
                            "manifest_sha256"
                        )
                    except (json.JSONDecodeError, OSError):
                        recorded = None
                sentinel_hash = doc.get("manifest_sha256")
                if sentinel_hash and recorded:
                    need(
                        "manifest_sha256",
                        sentinel_hash == recorded,
                        "sentinel and manifest disagree",
                    )
    return (not failures), tuple(failures)


# ---------------------------------------------------------------------- archive


def history_dir(sentinel_path: str | Path) -> Path:
    return Path(sentinel_path).parent / HISTORY_DIRNAME


def archive_record(verdict: SentinelVerdict) -> Path | None:
    """Move a present, non-qualifying record to state/history/. Never deletes it."""
    if not verdict.present or verdict.record is None:
        return None
    dest_dir = history_dir(verdict.path)
    dest_dir.mkdir(parents=True, exist_ok=True)
    ts = parse_timestamp(verdict.completed_at)
    stamp = ts.strftime("%Y%m%dT%H%M%SZ") if ts else datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    stem = f"{verdict.state.lower()}-{stamp}"
    dest = dest_dir / f"{stem}.json"
    n = 2
    while dest.exists():
        dest = dest_dir / f"{stem}-{n}.json"
        n += 1
    try:
        dest.write_bytes(verdict.path.read_bytes())
        verdict.path.unlink()
    except OSError:
        shutil.move(str(verdict.path), str(dest))
    return dest


# ------------------------------------------------------------------------- gate


def gate(
    sentinel_path: str | Path,
    *,
    epoch: str = DEFAULT_EPOCH,
    now: datetime | None = None,
    force: bool = False,
    explicit_epoch: bool = False,
    archive: bool = False,
) -> GateDecision:
    """The one decision a live qualifying run must make, deterministically.

    Order matters: the event window is checked first (a pre-event run is blocked
    by the *window*, never by the sentinel), then the sentinel is classified.
    """
    when = now or _now_from_env()
    label = event_window_label(when)

    if not in_event_window(when):
        return _decision(
            "BLOCK",
            ABSENT,
            f"event window is {label}: a QUALIFYING run only counts between "
            f"{_window_iso(EVENT_WINDOW_START)} and {_window_iso(EVENT_WINDOW_END)}",
            guidance="rerun once the window is open; the timer retries on its own",
        )

    verdict = load(sentinel_path)
    if verdict.state == ABSENT:
        return _decision("PROCEED", ABSENT, "no sentinel present; the qualifying slot is free")
    if verdict.state == MALFORMED:
        return _decision(
            "BLOCK",
            MALFORMED,
            f"malformed sentinel at {verdict.path}: {'; '.join(verdict.reasons)}",
            guidance=f"inspect {verdict.path}; fail safe assumes nothing (no spend)",
        )

    if verdict.state == QUALIFYING:
        # Validate the record against its own epoch first: a valid record for
        # another epoch is still valid, and the epoch *policy* (below), not the
        # predicate, decides whether it blocks.
        sent_epoch = str(verdict.epoch or "")
        ok, failures = is_qualifying(verdict.record, expected_epoch=sent_epoch or epoch)
        if ok:
            if sent_epoch == epoch:
                return _decision(
                    "BLOCK",
                    QUALIFYING,
                    f"qualifying sentinel already present for epoch {epoch}: settlement CONFIRMED; "
                    "no signing, no spending (force does not bypass the same epoch)",
                    guidance="same epoch is already consumed; archive or new epoch + force to buy again",
                    path=verdict.path,
                )
            if not force:
                return _decision(
                    "BLOCK",
                    QUALIFYING,
                    f"qualifying sentinel present for a DIFFERENT epoch {sent_epoch!r} (current {epoch!r})",
                    guidance=(
                        "to acquire for the new epoch set an explicit COUNTERPROOF_ACQUISITION_EPOCH "
                        "and COUNTERPROOF_FORCE_QUALIFYING=1"
                    ),
                    path=verdict.path,
                )
            if not explicit_epoch:
                return _decision(
                    "BLOCK",
                    QUALIFYING,
                    "COUNTERPROOF_FORCE_QUALIFYING is set but the acquisition epoch was not explicit",
                    guidance="force must name the epoch: export COUNTERPROOF_ACQUISITION_EPOCH=<new-epoch>",
                    path=verdict.path,
                )
            return _archive_and_proceed(
                verdict,
                reason=(
                    f"explicit new epoch {epoch} with force acknowledged; previous qualifying epoch "
                    f"{sent_epoch} is preserved in history"
                ),
                archive=archive,
            )
        return _archive_and_proceed(
            verdict,
            reason=(
                f"record claims QUALIFYING for epoch {verdict.epoch!r} but is not machine-verifiable "
                f"({'; '.join(failures)}); continuing under ledger at-most-once protection"
            ),
            archive=archive,
        )

    return _archive_and_proceed(
        verdict,
        reason=(
            f"{verdict.state} record does not consume the qualifying slot"
            + (f" ({'; '.join(verdict.reasons)})" if verdict.reasons else "")
        ),
        archive=archive,
    )


def _decision(
    action: str, state: str, reason: str, *, guidance: str = "", path: Path | None = None
) -> GateDecision:
    d = GateDecision(
        action=action,
        state=state,
        reason=reason,
        guidance=guidance,
        path=path,
        exit_code=GATE_BLOCK if action == "BLOCK" else GATE_PROCEED,
    )
    d.lines.append(f"sentinel   : {state}" + (f" ({path})" if path else ""))
    d.lines.append(f"gate       : {action} — {reason}")
    return d


def _archive_and_proceed(verdict: SentinelVerdict, *, reason: str, archive: bool) -> GateDecision:
    d = _decision("PROCEED_AFTER_ARCHIVE", verdict.state, reason, path=verdict.path)
    if archive:
        try:
            dest = archive_record(verdict)
        except OSError as exc:  # pragma: no cover - defensive
            return _decision(
                "BLOCK",
                verdict.state,
                f"could not archive {verdict.path}: {exc}",
                guidance="inspect the state directory; fail safe assumes nothing",
                path=verdict.path,
            )
        d.archived_to = dest
        d.lines.append(f"archived   : {verdict.path} -> {dest}")
    else:
        d.lines.append(
            f"archived   : would move {verdict.path} -> {history_dir(verdict.path)}/ (dry)"
        )
    return d


# ----------------------------------------------------------------------- status


def status_lines(
    sentinel_path: str | Path,
    *,
    epoch: str = DEFAULT_EPOCH,
    now: datetime | None = None,
    scheduled_run: str | None = None,
) -> list[str]:
    """Unambiguous status. A pre-event validation is never shown as qualifying."""
    when = now or _now_from_env()
    label = event_window_label(when)
    shown_window = {
        "IN_EVENT_WINDOW": "OPEN",
        "PRE_EVENT": "PRE_EVENT",
        "POST_EVENT": "POST_EVENT",
    }[label]

    lines = [f"event window: {shown_window}"]

    preserved = find_preserved_records(sentinel_path)
    if preserved:
        first = preserved[0]
        extra = f" (+{len(preserved) - 1} more)" if len(preserved) > 1 else ""
        lines.append(f"pre-event validation: PRESENT ({first}{extra})")
    else:
        lines.append("pre-event validation: absent")

    verdict = load(sentinel_path)
    if verdict.state == QUALIFYING:
        ok, failures = is_qualifying(verdict.record, expected_epoch=epoch)
        if ok:
            lines.append(
                f"qualifying sentinel: PRESENT (epoch {verdict.epoch}, settlement CONFIRMED, "
                f"completed_at {verdict.completed_at})"
            )
            if str(verdict.epoch or "") == epoch:
                lines.append(
                    f"qualifying slot: CONSUMED (epoch {epoch}; additional purchase BLOCKED)"
                )
            else:
                lines.append(
                    f"qualifying slot: CONSUMED for epoch {verdict.epoch!r}; current epoch {epoch!r} needs "
                    "an explicit new epoch + force"
                )
        else:
            lines.append(
                f"qualifying sentinel: ABSENT (record present but not machine-verifiable: {'; '.join(failures)})"
            )
            lines.append(_slot_line(label, when))
    elif verdict.state in (MALFORMED, UNKNOWN, LEGACY_UNVERIFIED):
        lines.append(f"qualifying sentinel: ABSENT ({verdict.state}: {'; '.join(verdict.reasons)})")
        lines.append(_slot_line(label, when))
    elif verdict.state == ABSENT:
        lines.append("qualifying sentinel: ABSENT")
        lines.append(_slot_line(label, when))
    else:
        lines.append(f"qualifying sentinel: ABSENT ({verdict.state.lower()} record only)")
        lines.append(_slot_line(label, when))

    lines.append(
        f"scheduled run: {scheduled_run if scheduled_run is not None else _scheduled_run()}"
    )
    return lines


def _slot_line(label: str, when: datetime) -> str:
    if label == "PRE_EVENT":
        return f"qualifying slot: AVAILABLE AFTER EVENT OPEN ({_window_iso(EVENT_WINDOW_START)})"
    if label == "POST_EVENT":
        return "qualifying slot: EVENT WINDOW CLOSED"
    return "qualifying slot: AVAILABLE"


def find_preserved_records(sentinel_path: str | Path) -> list[Path]:
    """Archived pre-event/validation records under state/history/, newest first."""
    d = history_dir(sentinel_path)
    if not d.is_dir():
        return []
    found: list[Path] = []
    for p in sorted(d.glob("*.json")):
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        verdict = classify(doc, path=p)
        if verdict.state in (PRE_EVENT_VALIDATION, VALIDATION):
            found.append(p)
    return sorted(found, key=lambda p: p.name, reverse=True)


def _scheduled_run() -> str:
    try:
        out = subprocess.run(
            [
                "systemctl",
                "--user",
                "list-timers",
                "counterproof-h2-qualifying.timer",
                "--no-pager",
            ],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):  # pragma: no cover - environment dependent
        return "unknown (systemctl unavailable)"
    for line in out.stdout.splitlines():
        if "counterproof-h2-qualifying.timer" in line:
            parts = line.split()
            return " ".join(parts[:4]) if len(parts) >= 4 else line.strip()
    return "not scheduled"


# -------------------------------------------------------------------------- cli


def show_lines(
    sentinel_path: str | Path, *, epoch: str = DEFAULT_EPOCH, now: datetime | None = None
) -> list[str]:
    """Short classification for the runner preamble (no schedule lookup)."""
    when = now or _now_from_env()
    verdict = load(sentinel_path)
    out = [
        f"sentinel     : {verdict.state}" + (f" ({verdict.path})" if verdict.present else ""),
        f"event window : {event_window_label(when)}",
    ]
    if verdict.state == QUALIFYING:
        ok, failures = is_qualifying(verdict.record, expected_epoch=epoch)
        out.append(
            "qualifying   : PRESENT"
            if ok
            else f"qualifying   : not verifiable ({'; '.join(failures)})"
        )
    else:
        out.append(
            "qualifying   : absent"
            if not verdict.present
            else "qualifying   : absent (record is not qualifying)"
        )
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="H2 sentinel classification (validation != qualifying)"
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    st = sub.add_parser("status", help="window + state classification, read-only")
    st.add_argument("--sentinel", default="state/h2_coordination_complete.json")
    st.add_argument("--epoch", default=DEFAULT_EPOCH)
    st.add_argument("--schedule", default=None, help="override the scheduled-run line (tests)")

    sh = sub.add_parser("show", help="short classification for a run preamble")
    sh.add_argument("--sentinel", default="state/h2_coordination_complete.json")
    sh.add_argument("--epoch", default=DEFAULT_EPOCH)

    ga = sub.add_parser("gate", help="the live-run decision; exit 0 proceed, 3 block")
    ga.add_argument("--sentinel", default="state/h2_coordination_complete.json")
    ga.add_argument("--epoch", default=DEFAULT_EPOCH)
    ga.add_argument("--force", action="store_true")
    ga.add_argument("--explicit-epoch", action="store_true")
    ga.add_argument(
        "--archive",
        action="store_true",
        help="move a present non-qualifying record to state/history/",
    )

    args = parser.parse_args(argv)
    if args.cmd == "status":
        print("\n".join(status_lines(args.sentinel, epoch=args.epoch, scheduled_run=args.schedule)))
        return GATE_PROCEED
    if args.cmd == "show":
        print("\n".join(show_lines(args.sentinel, epoch=args.epoch)))
        return GATE_PROCEED
    decision = gate(
        args.sentinel,
        epoch=args.epoch,
        force=args.force,
        explicit_epoch=args.explicit_epoch,
        archive=args.archive,
    )
    for line in decision.lines:
        print(line)
    return decision.exit_code


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
