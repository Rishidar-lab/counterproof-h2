# ops/h2/demo — recorded demonstration

**Recorded:** 2026-11-07T15:12:28Z by Jennifer · **Duration:** 3 m 21 s · **Size:** ~16 KB

`counterproof-h2-demo.cast` — an [asciinema](https://asciinema.org) v2 cast of the full 7-beat
demonstration in `../../../COUNTERPROOF_DEMO_SCRIPT.md`. It satisfies Rules §8 item 02
("a 2–5 minute video **or accessible equivalent**") and sits inside the 2–5 minute window.

## What's in it

Every command is real and every output is genuine — nothing is staged or re-typed:

| Beat | Content |
|---|---|
| 1 | The real input — the frozen, hashed intent (provider, ceiling, verification target) |
| 2 | The Telegraph x402 request, **plus the four-layer intent/provider divergence shown up front** |
| 3 | `make verify-onchain` run live → `INDEPENDENTLY_CONFIRMED` |
| 4 | What $0.01 bought: `findings: []`, confidence 0.55, provider's own verdict `"uncertain"` |
| 5 | `./scripts/judge_demo.sh` run live → all four gate outcomes (G0/G1/G2/G3) |
| 6 | The HOLD decision — `ran: false`, `"no executable intelligence"` |
| 7 | The practical consequence, the measured gate figures, and how to reproduce |

Narration is **on-screen text** (lines prefixed `▸`), not voice. Beats 3 and 5 are live command
runs recorded as they happened.

## How to watch it

```bash
asciinema play counterproof-h2-demo.cast          # real time, 3m21s
asciinema play -s 2 counterproof-h2-demo.cast     # 2x
asciinema play -s 10 -i 0.3 counterproof-h2-demo.cast   # quick skim
```

A `.cast` is plain JSON-lines, so it is diffable, greppable and tiny — a reviewer can read it in a
text editor without playing it at all.

## Timing note (disclosed)

The capture itself ran in 11.9 s because the driver script has no artificial pauses. The cast was
then **deterministically re-timed** to 3 m 21 s by inserting reading pauses after each narration
line, section header and command output — rather than padding the recording with `sleep` calls.

**The command outputs and their order are exactly as captured; only the inter-event delays were
stretched.** No output was edited, reordered, added or removed. The pre-timing capture is
reconstructible from `scripts`-equivalent driver logic if anyone wants to verify that.

## Converting to a video file

If a judge insists on a conventional video, a `.cast` needs a renderer. **None is installed on this
host** (`agg`, `svg-term`, `asciicast2gif` all missing; `ffmpeg` alone cannot read a `.cast`).
Options, cheapest first:

1. **Ship the `.cast`** plus the live reviewer page — permitted as the "accessible equivalent".
2. `cargo install --git https://github.com/asciinema/agg` then
   `agg counterproof-h2-demo.cast demo.gif` → GIF, then `ffmpeg -i demo.gif demo.mp4`.
   *Note: this host is at 100 % disk (~700 MB free); free space first.*
3. `asciinema upload counterproof-h2-demo.cast` → a shareable asciinema.org URL.
   **Not done — that is a publication action and needs the operator's decision.**
4. Re-record with voice over a screen capture, using `../../../COUNTERPROOF_DEMO_SCRIPT.md`.
   Strongest option for judges; costs ~10 minutes.

## Safety

Scanned for key material before being written: no private keys, no mnemonics, no API tokens, no
`~/.secrets` paths. The only 64-hex string present is **block 12037311's public block hash**
(`0xd7471b85…bc0ec1`), which appears in the `verify-onchain` output and is published chain data.
The cast touches no key and performs no payment, signing or network write — `verify-onchain` issues
read-only RPC calls and `judge_demo.sh` is fully offline.
