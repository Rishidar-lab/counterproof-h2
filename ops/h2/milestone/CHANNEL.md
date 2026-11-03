# Nov-14 milestone — reporting channel determination

**Determined 2026-11-03 from the captured official rules/timeline (`docs/telegraph-live-probe-20261103T152325Z/anjoman/`).**

## Finding: there is no dedicated milestone submission mechanism
The rules describe the Nov-14 "First Integration Milestone" as: *"Show your first working Telegraph
intelligence request or purchase, an attempt, or what is blocking you. This is a progress check, not
a submission deadline or a disqualification rule."* (rules.txt:172-173, timeline.txt:46-47).

There is **no milestone form, no milestone API, no required upload**. "Showing" is done through the
community/activation channels described in §6 and the "Share your progress" section:
- **Discord** (official; invite linked from the rules page) — the natural place for a progress update.
- **X** — tag `@Telegraphprotoc`, link the Telegraph docs + the evidence.
- **GitHub / blog / YouTube / technical forums** — also accepted as activation evidence.

§6 allocates 20/100 judging points to growth/activation, and is explicit that *"a public post is not
a technical-eligibility requirement; unsupported growth claims do not earn growth points"* and
*"A GitHub issue, accepted PR, reproduction report, verified request, or external integration is
stronger evidence than a signup."*

## Why posting is human-gated (not a Jen step)
Every one of these channels requires the **operator's authenticated account**:
- Discord / X: login + (likely) 2FA — credential gate.
- GitHub: the operator's account (Rishidar-lab) is **suspended**, so the GitHub activation path is
  unavailable until restored.
There is no anonymous official endpoint to post to. Jen does not have and must not use the
operator's social credentials. So the report is **prepared**; **posting is the operator's action.**

## Exact operator action
1. Open `ops/h2/milestone/milestone-report.md`.
2. Post the short form to the official Telegraph **Discord** (progress channel) and/or X (tag
   `@Telegraphprotoc`), with the hackathon-participation disclosure.
3. Paste the resulting message URL / permalink back, and Jen records it in `STATUS.md`
   (`MILESTONE REPORT: SENT`, `MILESTONE PROOF: <url>`) and saves a screenshot under
   `ops/h2/milestone/`.

Do **not** mark the milestone "approved" — organizers do not formally accept the progress check.
