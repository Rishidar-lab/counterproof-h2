# Provenance overlay — `coord-cf847643ea71044b`

This directory is **additive**. It does not modify, rewrite or re-seal
`../coord-cf847643ea71044b/`. The sealed bundle's own `manifest.json` and
`hashes.sha256` remain the content addresses of the acquisition.

## Why it exists

The qualifying run was sealed before Counterproof captured the Telegraph
*stored signal* alongside the job bundle. The signal is a free read-only lookup
(`GET /engine/v1/signal/<signal_hash>`), retrieved after the fact on
2026-11-01T02:19:23Z. It is the only source for
`result.routing.intent` / `result.routing.subnet_id`, so its exact bytes are
preserved here instead of being written into the sealed directory.

No paid request was made for this overlay.

## Contents

| Path | What it is |
|---|---|
| `signal_lookup.raw.json` | exact response body bytes (HTTP 200, 3 298 bytes) |
| `signal_lookup.headers.txt` | exact response header bytes |
| `signal_lookup.meta.json` | URL, status, fetch evidence, digests, `paid: false` |
| `provenance.json` | derived model: two identifier namespaces, five intent layers, one warning |
| `hashes.sha256` | digests over the three raw/meta files and the derived model |

## Reproduce

```bash
counterproof provenance ../coord-cf847643ea71044b \
  --signal signal_lookup.raw.json --check
sha256sum -c hashes.sha256
```

`provenance.json` is deterministic apart from `generated_at`; a fresh build
compares equal once that field is removed.
