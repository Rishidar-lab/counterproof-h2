"""Render the reviewer model into a static, self-contained site.

Deliberate properties, because a judge should be able to trust the page without
trusting the page:

* **No network.** One ``index.html`` with inline CSS and no external asset, no
  font, no CDN, no JavaScript framework. It opens from ``file://`` offline.
* **No write into evidence.** Every artifact is *linked*, never copied; the page
  shows the bundle-relative path it read each value from.
* **Deterministic gate.** :func:`action_gate` is a pure function of the sealed
  verdict plus the verifier report. It fails closed: if the bundle does not
  verify, the gate is HOLD no matter what the verdict says.

The gate is the product. It answers one question in one word:

    is the purchased intelligence trustworthy enough to let an irreversible
    action happen?

with ACCEPT / HOLD / REJECT, the exact rule that produced the word, and the
artifact that the rule read.
"""

from __future__ import annotations

import html
import json
import os
from pathlib import Path
from typing import Any

ACCEPT = "ACCEPT"
HOLD = "HOLD"
REJECT = "REJECT"

# Rule ids are stable and printed verbatim, so a judge can check the code path.
R_UNVERIFIED = "G0"
R_REPRODUCED = "G1"
R_UNREPRODUCED = "G2"
R_NOT_EXECUTABLE = "G3"
R_ERROR = "G4"
R_UNKNOWN = "G5"

_RULE_TEXT = {
    R_UNVERIFIED: "the sealed bundle does not re-verify, so nothing may be accepted",
    R_REPRODUCED: "a blocking counterexample reproduced base-pass/head-fail 3/3 and a "
    "registered property names it",
    R_UNREPRODUCED: "the purchased claim was executed and did not distinguish base from head",
    R_NOT_EXECUTABLE: "the purchased answer carried no runnable action, so nothing was executed",
    R_ERROR: "the local verification errored",
    R_UNKNOWN: "no rule matched the recorded disposition",
}


def gate_for(
    *,
    verdict: Any,
    patch_effect: Any,
    ran: Any,
    disposition: Any,
    reason: Any,
    verified: bool,
    findings: list[str] | None = None,
    action: str = "",
) -> dict[str, Any]:
    """The gate rule table. Pure: same inputs, same word, every time.

    Fail-closed order: a broken hash chain overrides everything; an unknown
    shape degrades to HOLD rather than to ACCEPT.
    """
    source = "verdict.json#/verdict + verification/result.json#/disposition"
    text = reason or "no reason recorded in the sealed verdict"

    if not verified:
        return {
            "gate": HOLD,
            "rule": R_UNVERIFIED,
            "rule_text": _RULE_TEXT[R_UNVERIFIED],
            "reason": "verifier findings: " + "; ".join(findings or ["unknown"]),
            "source": "verification_report (recomputed at build time)",
            "fail_closed": True,
            "action": action,
        }

    if verdict == "CONFIRMED" and patch_effect == "REJECT":
        gate, rule = REJECT, R_REPRODUCED
        text = f"{text} (disposition {disposition})"
    elif verdict == "REJECTED" and ran:
        gate, rule = ACCEPT, R_UNREPRODUCED
        text = f"{text} (disposition {disposition})"
    elif verdict == "INCONCLUSIVE" or ran is False or ran is None:
        gate, rule = HOLD, R_NOT_EXECUTABLE
        text = reason or _RULE_TEXT[R_NOT_EXECUTABLE]
        source = "verification/result.json#/ran + verdict.json#/verdict"
    elif verdict == "ERROR":
        gate, rule = HOLD, R_ERROR
    else:
        gate, rule = HOLD, R_UNKNOWN

    return {
        "gate": gate,
        "rule": rule,
        "rule_text": _RULE_TEXT[rule],
        "reason": text,
        "source": source,
        "fail_closed": gate == HOLD,
        "action": action,
    }


def action_gate(model: dict[str, Any]) -> dict[str, Any]:
    """Derive the gate for the bundle the model was built from."""
    report = model.get("verification_report") or {}
    verdict = model.get("verdict") or {}
    local = verdict.get("local_verification") or {}
    return gate_for(
        verdict=verdict.get("verdict"),
        patch_effect=verdict.get("patch_effect"),
        ran=local.get("ran"),
        disposition=local.get("disposition"),
        reason=verdict.get("reason") or local.get("reason"),
        verified=report.get("ok") is True,
        findings=list(report.get("findings") or []),
        action=_action_of(model),
    )


def _action_of(model: dict[str, Any]) -> str:
    """The irreversible action under consideration, in the repo's own words."""
    job = model.get("job") or {}
    target = job.get("target") or {}
    base, head = target.get("base_sha"), target.get("head_sha")
    if base and head:
        return (
            f"promote {str(base)[:12]}..{str(head)[:12]} "
            f"(patch {target.get('patch_hash')}, property {target.get('registry_ref')})"
        )
    ref = target.get("registry_ref") or "an unnamed property"
    return f"let a purchased counterexample of {ref} block the merge"


def _demo_gate(entry: dict[str, Any]) -> dict[str, Any]:
    """Gate for a replayed/demo bundle. `verified` is its own sealed state."""
    return gate_for(
        verdict=entry.get("verdict"),
        patch_effect=entry.get("patch_effect"),
        ran=entry.get("ran"),
        disposition=entry.get("disposition"),
        reason=entry.get("reason"),
        verified=bool(entry.get("checked")),
        action=str(entry.get("claim") or ""),
    )


# ------------------------------------------------------------------ evidence


def _artifact_rows(bundle: Path) -> list[dict[str, Any]]:
    """The exact list `verify-job` walks, with sizes, from ``hashes.sha256``."""
    listing = bundle / "hashes.sha256"
    rows: list[dict[str, Any]] = []
    try:
        text = listing.read_text(encoding="utf-8")
    except OSError:
        return rows
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        digest, _, rel = line.partition("  ")
        rel = rel.strip()
        p = bundle / rel
        try:
            size = p.stat().st_size
            present = True
        except OSError:
            size, present = None, False
        rows.append({"path": rel, "sha256": digest, "bytes": size, "present": present})
    return rows


def _run_outputs(bundle: Path) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {"base": [], "head": []}
    for side in ("base", "head"):
        d = bundle / "verification" / "purchased"
        if not d.is_dir():
            continue
        for p in sorted(d.glob(f"{side}-*.stdout")):
            try:
                out[side].append(p.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                out[side].append("<unreadable>")
    return out


# ---------------------------------------------------------------- formatting


def _esc(value: Any) -> str:
    if value is None or value == "":
        return '<span class="missing">not recorded</span>'
    return html.escape(str(value))


def _rows(fields: list[dict[str, Any]]) -> str:
    parts = []
    for f in fields or []:
        note = f'<div class="note">{_esc(f["note"])}</div>' if f.get("note") else ""
        src = (
            f'<code class="src">{html.escape(str(f["source"]))}</code>'
            if f.get("source")
            else '<code class="src">unrecorded source</code>'
        )
        parts.append(
            f"<tr><th>{_esc(f.get('label'))}</th>"
            f"<td>{_esc(f.get('value'))}{note}</td><td>{src}</td></tr>"
        )
    return "\n".join(parts)


def _rel(out_dir: Path, target: Path) -> str:
    return os.path.relpath(target, out_dir)


# --------------------------------------------------------------------- CSS

_CSS = """
:root{--bg:#0e1116;--panel:#161b22;--line:#2b3440;--fg:#e6edf3;--dim:#9aa7b4;
--acc:#3fb950;--hold:#d29922;--rej:#f85149;--ink:#58a6ff;--mono:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
a{color:var(--ink)}
header{padding:28px 24px 20px;border-bottom:1px solid var(--line)}
.wrap{max-width:1080px;margin:0 auto;padding:0 24px 80px}
h1{font:700 26px/1.2 var(--mono);letter-spacing:.14em;margin:0 0 6px}
.thesis{font:600 19px/1.35 var(--mono);color:var(--fg);margin:10px 0 4px}
.sub{color:var(--dim)}
h2{font:700 14px/1 var(--mono);letter-spacing:.16em;text-transform:uppercase;color:var(--dim);
margin:38px 0 12px;padding-bottom:8px;border-bottom:1px solid var(--line)}
h3{font:600 13px/1 var(--mono);letter-spacing:.08em;color:var(--dim);margin:22px 0 8px}
table{width:100%;border-collapse:collapse;background:var(--panel);border:1px solid var(--line);border-radius:8px;overflow:hidden}
th,td{text-align:left;padding:9px 12px;border-bottom:1px solid var(--line);vertical-align:top}
tr:last-child th,tr:last-child td{border-bottom:0}
th{width:26%;color:var(--dim);font-weight:600}
code{font-family:var(--mono);font-size:12.5px}
.src{color:var(--dim);display:block;word-break:break-all}
.note{color:var(--dim);font-size:12.5px;margin-top:3px}
.missing{color:var(--hold);font-style:italic}
.badge{display:inline-block;font:800 30px/1 var(--mono);letter-spacing:.1em;padding:16px 26px;border-radius:10px;border:2px solid}
.b-ACCEPT{color:var(--acc);border-color:var(--acc);background:rgba(63,185,80,.08)}
.b-HOLD{color:var(--hold);border-color:var(--hold);background:rgba(210,153,34,.08)}
.b-REJECT{color:var(--rej);border-color:var(--rej);background:rgba(248,81,73,.08)}
.gate{display:flex;gap:24px;align-items:flex-start;flex-wrap:wrap;padding:20px;margin-top:22px;
border:1px solid var(--line);border-radius:10px;background:var(--panel)}
.gate .why{flex:1 1 420px;min-width:280px}
.rule{font-family:var(--mono);color:var(--dim);font-size:12.5px;margin-top:8px}
pre{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:12px;overflow:auto;font-family:var(--mono);font-size:12.5px;margin:8px 0}
details{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:10px 12px;margin:8px 0}
summary{cursor:pointer;font-family:var(--mono);font-size:13px}
.pill{display:inline-block;font:600 11px/1 var(--mono);letter-spacing:.06em;padding:4px 8px;border-radius:999px;border:1px solid var(--line);color:var(--dim);margin-right:6px}
.p-REAL{color:var(--acc);border-color:rgba(63,185,80,.4)}
.p-STAND{color:var(--hold);border-color:rgba(210,153,34,.4)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:12px}
.card h4{margin:0 0 8px;font:700 13px/1.3 var(--mono)}
footer{color:var(--dim);font-size:12.5px;border-top:1px solid var(--line);margin-top:40px;padding-top:16px}
.honest{border-left:3px solid var(--hold);padding-left:12px;color:var(--dim)}
"""


def _render_html(model: dict[str, Any], out_dir: Path) -> str:
    b = Path(model["bundle_path"])
    gate = action_gate(model)
    rows = _artifact_rows(b)
    runs = _run_outputs(b)
    prof = model.get("profile") or {}
    prefix = prof.get("explorer_tx_prefix")
    spend = model.get("spend") or {}
    spend_by_label = {f.get("label"): f.get("value") for f in spend.get("rows") or []}
    tx = spend_by_label.get("Settlement tx")
    tx_link = (
        f'<a href="{html.escape(str(prefix).rstrip("/"))}/{html.escape(str(tx))}">'
        f"{html.escape(str(tx))}</a>"
        if prefix and tx
        else None
    )

    identity = {f.get("label"): f for f in model.get("identity") or []}

    artifacts_html = "\n".join(
        f'<tr><td><a href="{html.escape(_rel(out_dir, b / r["path"]))}">'
        f"{html.escape(r['path'])}</a></td>"
        f"<td>{_esc(r['bytes'])}</td><td><code>{html.escape(r['sha256'])}</code></td>"
        f"<td>{'present' if r['present'] else 'MISSING'}</td></tr>"
        for r in rows
    )

    def side_panel(side: str) -> str:
        outs = runs[side]
        if not outs:
            return (
                f'<div class="card"><h4>{side.upper()}</h4>'
                '<p class="missing">no runs sealed in this bundle — see the replay bundles below</p>'
                "</div>"
            )
        blocks = "".join(
            f"<details><summary>run {i + 1}/{len(outs)}</summary><pre>{html.escape(o)}</pre></details>"
            for i, o in enumerate(outs)
        )
        return f'<div class="card"><h4>{side.upper()} — {len(outs)} runs</h4>{blocks}</div>'

    def demo_diff() -> str:
        """Replay bundles carry a complete base/head differential; show it here."""
        cards = []
        for d in model.get("demo") or []:
            outs = _run_outputs(Path(str(d.get("path"))))
            diff = d.get("differential") or {}
            g = _demo_gate(d)
            body = "".join(
                f"<details><summary>{side} run {i + 1}/{len(outs[side])}</summary>"
                f"<pre>{html.escape(o)}</pre></details>"
                for side in ("base", "head")
                for i, o in enumerate(outs[side])
            )
            cards.append(
                f'<div class="card" style="grid-column:1/-1">'
                f'<h4><span class="badge b-{g["gate"]}" style="font-size:12px;padding:3px 8px">'
                f"{g['gate']}</span> {html.escape(str(d.get('bundle')))} "
                f'<span class="rule">rule {g["rule"]} · REPLAY, not volume</span></h4>'
                f'<div class="rule">claim: {_esc(d.get("claim"))}</div>'
                f"<pre>{html.escape(json.dumps(diff, indent=2, sort_keys=True))}</pre>"
                f"{body}</div>"
            )
        return "".join(cards)

    verdict = model.get("verdict") or {}
    local = verdict.get("local_verification") or {}
    prov = model.get("provenance") or {}
    warnings = prov.get("warnings") or []

    demo_rows = "\n".join(
        f"<tr><td>{html.escape(str(d['bundle']))}</td>"
        f'<td><span class="badge b-{_demo_gate(d)["gate"]}" style="font-size:12px;padding:3px 8px">'
        f'{_demo_gate(d)["gate"]}</span> <span class="rule">{_demo_gate(d)["rule"]}</span></td>'
        f"<td>{_esc(d.get('verdict'))}</td><td>{_esc(d.get('patch_effect'))}</td>"
        f"<td>{_esc(d.get('reason'))}</td></tr>"
        for d in model.get("demo") or []
    )

    boundary = "\n".join(
        f'<tr><td><span class="pill p-{"REAL" if r["status"] == "REAL" else "STAND"}">'
        f"{html.escape(r['status'])}</span> {html.escape(r['layer'])}</td>"
        f"<td>{html.escape(r['detail'])}</td></tr>"
        for r in spend.get("boundary") or []
    )

    txs = model.get("transactions") or {}

    def tx_cell(r: dict[str, Any]) -> str:
        url = r.get("explorer_url")
        if url:
            return f'<a href="{html.escape(str(url))}">tx</a>'
        return _esc(r.get("tx_hash"))

    tx_rows = "\n".join(
        f"<tr><td>{html.escape(str(r.get('bundle')))}</td><td>{_esc(r.get('purpose'))}</td>"
        f"<td>{_esc(r.get('event_window'))}</td><td>{_esc(r.get('payment_state'))}</td>"
        f"<td>{_esc(r.get('amount_atomic'))}</td><td>{_esc(r.get('verdict'))}</td>"
        f"<td>{tx_cell(r)}</td></tr>"
        for r in (txs.get("qualifying") or [])
        + (txs.get("pre_event") or [])
        + (txs.get("no_payment") or [])
    )

    warning_html = (
        "".join(
            f"<li><code>{html.escape(str(w.get('code')))}</code> — severity "
            f"{html.escape(str(w.get('severity')))}, non-fatal "
            f"{html.escape(str(w.get('non_fatal')))}</li>"
            for w in warnings
        )
        or "<li>none</li>"
    )

    layer_html = "\n".join(
        f"<tr><th>{_esc(f.get('label'))}</th><td>{_esc(f.get('value'))}</td>"
        f'<td><code class="src">{html.escape(str(f.get("source")))}</code></td></tr>'
        for f in prov.get("intent_layers") or []
    )

    report = model.get("verification_report") or {}
    gate_color = gate["gate"]

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Counterproof — gate {gate_color}</title>
<style>{_CSS}</style></head><body>
<header><div class="wrap">
<h1>COUNTERPROOF</h1>
<p class="thesis">When purchased machine intelligence is about to trigger an irreversible action,
Counterproof decides whether the evidence is trustworthy enough to <b>ACCEPT</b>, <b>HOLD</b> or
<b>REJECT</b> that action.</p>
<p class="sub">Intelligence is purchased. Truth is reproduced. &nbsp;·&nbsp;
read-only static page generated {_esc(model.get("generated_at"))} &nbsp;·&nbsp;
every value names the sealed artifact it came from.</p>
</div></header>
<div class="wrap">

<div class="gate">
  <div><div class="badge b-{gate_color}">{gate_color}</div>
  <div class="rule">rule {gate["rule"]} — {html.escape(gate["rule_text"])}</div></div>
  <div class="why">
    <div><b>Action under consideration:</b> {html.escape(gate["action"])}</div>
    <div class="rule">Deterministic reason: {html.escape(str(gate["reason"]))}</div>
    <div class="rule">Read from: <code>{html.escape(str(gate["source"]))}</code></div>
    <div class="rule">{"Fail-closed: HOLD because something required is unresolved." if gate["fail_closed"] else "The gate rests on a completed local reproduction."}</div>
  </div>
</div>

<h2>1 · What happened</h2>
<table>{_rows(model.get("identity") or [])}</table>

<h2>2 · What intelligence was purchased</h2>
<table>{_rows(model.get("purchase") or [])}</table>

<h2>3 · The action that was being considered</h2>
<table>
<tr><th>Action</th><td>{html.escape(gate["action"])}</td><td><code class="src">job.json#/target</code></td></tr>
<tr><th>Patch effect</th><td>{_esc(verdict.get("patch_effect"))}</td><td><code class="src">verdict.json#/patch_effect</code></td></tr>
<tr><th>Verdict is about</th><td>{_esc(verdict.get("verdict_is_about"))}</td><td><code class="src">verdict.json#/verdict_is_about</code></td></tr>
</table>

<h2>4 · What evidence was collected</h2>
<p class="sub">Every line below is a file inside the sealed bundle. Click a path to open the raw bytes.
The hashes are the bundle's own <code>hashes.sha256</code>; <code>counterproof verify-job</code> recomputes them.</p>
<table><tr><th style="width:44%">artifact</th><th>bytes</th><th>sha256 (sealed)</th><th>state</th></tr>
{artifacts_html}</table>
<div class="card" style="margin-top:12px">
<h4>Independent verification, run at page build time</h4>
<pre>{html.escape(json.dumps(report, indent=2, sort_keys=True))}</pre>
<p class="rule">command: <code>{html.escape(str(report.get("command")))}</code></p>
</div>

<h2>5 · Was the evidence internally consistent</h2>
<table>
<tr><th>Artifacts checked</th><td>{_esc(report.get("artifacts_checked"))}</td><td><code class="src">manifest.json</code></td></tr>
<tr><th>Stored verdict</th><td>{_esc(report.get("stored_verdict"))}</td><td><code class="src">verdict.json#/verdict</code></td></tr>
<tr><th>Recomputed verdict</th><td>{_esc(report.get("recomputed_verdict"))}</td><td><code class="src">recomputed offline</code></td></tr>
<tr><th>Findings</th><td>{_esc(", ".join(report.get("findings") or []) or "none")}</td><td><code class="src">recomputed offline</code></td></tr>
<tr><th>Manifest self-hash</th><td><code>{_esc((model.get("manifest") or {}).get("self_sha256"))}</code></td><td><code class="src">manifest.json#/manifest_sha256</code></td></tr>
</table>

<h2>6 · What Counterproof independently verified</h2>
<table>
<tr><th>Local verification ran</th><td>{_esc(local.get("ran"))}</td><td><code class="src">verification/result.json#/ran</code></td></tr>
<tr><th>Disposition</th><td>{_esc(local.get("disposition"))}</td><td><code class="src">verification/result.json#/disposition</code></td></tr>
<tr><th>Reason</th><td>{_esc(local.get("reason"))}</td><td><code class="src">verification/result.json#/reason</code></td></tr>
<tr><th>Provider claimed (ignored)</th><td>{_esc((verdict.get("provider_claimed") or {}).get("verdict"))} / confidence {_esc((verdict.get("provider_claimed") or {}).get("confidence"))}</td><td><code class="src">provider_action.json</code></td></tr>
</table>
<p class="honest">{html.escape(str(verdict.get("two_results_note")))}</p>

<h2>7 · What the purchased intelligence actually changed</h2>
<div class="grid">{side_panel("base")}{side_panel("head")}{demo_diff()}</div>
<p class="rule">3 runs per side were sealed. A candidate may only move the decision when it passes
on every base run and fails on every head run, against a property the repository itself declared.
The two bundles below are <b>replays</b> of that mechanism; the qualifying bundle above is the
live purchase. The live run measured the <i>gap</i>: a paid answer that carried no runnable code.</p>

<h2>8 · ACCEPT / HOLD / REJECT</h2>
<div class="gate">
  <div><div class="badge b-{gate_color}">{gate_color}</div></div>
  <div class="why">
    <div><b>rule {gate["rule"]}</b> — {html.escape(gate["rule_text"])}</div>
    <div class="rule">{html.escape(str(gate["reason"]))}</div>
    <div class="rule"><code>{html.escape(str(gate["source"]))}</code></div>
  </div>
</div>

<h2>9 · Why — the exact reason, unedited</h2>
<pre>{html.escape(json.dumps(verdict, indent=2, sort_keys=True))}</pre>

<h2>10 · Cryptographic and reproducibility proof</h2>
<table>
<tr><th>Sealed artifacts</th><td>{_esc(report.get("artifacts_checked"))} artifacts checked; {_esc(len(rows))} lines in <code>hashes.sha256</code> (the extra line is the manifest self-hash)</td><td><code class="src">hashes.sha256</code></td></tr>
<tr><th>Manifest self-hash</th><td><code>{_esc((model.get("manifest") or {}).get("self_sha256"))}</code></td><td><code class="src">manifest.json#/manifest_sha256</code></td></tr>
<tr><th>Verifier outcome</th><td>{"OK — every hash and the verdict recompute" if report.get("ok") else "NOT OK"}</td><td><code class="src">recomputed offline</code></td></tr>
</table>
<h3>Reproduce</h3>
<pre>cd /home/parzival/counterproof

# one command does all of the below, plus a tamper case (no payment, no key, no network)
./scripts/judge_demo.sh

counterproof verify-job {html.escape(str(b))}
counterproof provenance {html.escape(str(b))} --check
scripts/evidence_manifest.sh --check</pre>
<p class="rule">Break it yourself on a copy: rewrite <code>verdict.json</code> and re-run
<code>verify-job</code> — the gate drops to HOLD rule <code>G0</code> and the sealed original is
untouched. Cases: <code>tests/adversarial/test_break_it_gate.py</code>.</p>

<h2>Spend boundary</h2>
<p class="sub">The competition question is whether real value moved. It is answered layer by layer,
and the stand-in layers are named rather than hidden.</p>
<table><tr><th style="width:44%">Layer</th><th>Evidence</th></tr>{boundary}</table>
<h3>What was actually spent</h3>
<table>{_rows(spend.get("rows") or [])}</table>
<p class="rule">Settlement tx: {tx_link or _esc(tx)}</p>

<h2>Why no further payment is needed for this demo</h2>
<table>
<tr><th>Qualifying slot</th><td>CONSUMED — one qualifying purchase, epoch {_esc(identity.get("Acquisition epoch", {}).get("value"))}</td><td><code class="src">state/h2_coordination_complete.json</code></td></tr>
<tr><th>At-most-once</th><td>a repeated run in the same epoch does not re-spend</td><td><code class="src">coordination/sentinel.py</code></td></tr>
<tr><th>Per-call ceiling</th><td>{_esc(spend_by_label.get("Maximum permitted job spend"))}</td><td><code class="src">coordination_intent.json#/maximum_payment</code></td></tr>
<tr><th>Wallet epoch cap</th><td>{_esc(spend_by_label.get("Wallet epoch cap"))}</td><td><code class="src">config/telegraph/sepolia.yaml</code></td></tr>
</table>

<h2>Provenance</h2>
<p class="sub">Five intent layers were observed for one call. They are kept separate; the divergence
is recorded as a non-fatal warning and changes neither the settlement nor the verdict.</p>
<ul>{warning_html}</ul>
<table>{layer_html}</table>

<h2>Other sealed bundles (context, not competition volume)</h2>
<table><tr><th>Bundle</th><th>Gate / rule</th><th>Verdict</th><th>Patch effect</th><th>Reason</th></tr>
{demo_rows}</table>
<p class="sub">All coordination bundles found on disk, grouped by their own recorded purpose:</p>
<table><tr><th>Bundle</th><th>Purpose</th><th>Window</th><th>Payment</th><th>Atomic</th><th>Verdict</th><th>Tx</th></tr>{tx_rows}</table>

<footer>
Generated by <code>counterproof review</code>. The page performs no verification that the CLI
cannot repeat; <code>model.json</code> beside it is the exact data rendered here.<br>
One command for the whole path, including a tamper case: <code>./scripts/judge_demo.sh</code>
(<code>make judge-demo</code>). Requirements: <code>docs/hackathon/COMPLIANCE_MATRIX.md</code>.
Freeze record: <code>docs/hackathon/RELEASE_FREEZE.md</code>.<br>
Wording discipline: <i>provider diversity</i> never independence; <i>tamper-evident</i> never
tamper-proof; testnet only; no production revenue claimed.
</footer>
</div></body></html>
"""


def render_site(model: dict[str, Any], out_dir: str | Path) -> dict[str, Any]:
    """Write ``index.html`` + ``model.json`` and return a build summary."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    gate = action_gate(model)
    doc = {
        "gate": gate,
        "bundle": model.get("bundle_path"),
        "generated_at": model.get("generated_at"),
        "verification_report": model.get("verification_report"),
    }
    (out / "index.html").write_text(_render_html(model, out), encoding="utf-8")
    (out / "model.json").write_text(
        json.dumps(model, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (out / "gate.json").write_text(
        json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return {
        "out_dir": str(out),
        "files": ["index.html", "model.json", "gate.json"],
        "gate": gate["gate"],
        "rule": gate["rule"],
    }
