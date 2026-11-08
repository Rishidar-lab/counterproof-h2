# ORGANIZER INQUIRY — GitHub eligibility accommodation (prepared 2026-11-08, NOT SENT)

**Project:** Counterproof · **Track:** Apps & Agents · **Entrant:** Rishidar D
**Where to send:** the H2 Discord (`#report-issues` / hackathon channel) and/or `sprints@apartresearch.com`
if the Discord route is unavailable. **Do not send without owner approval.**

---

## The problem, stated exactly

Rules §05 item 06, verbatim (fetched 2026-11-08):

> **Star the bounties repo.** Star the Telegraph bounties repository on GitHub
> (github.com/telegraphprotocol/bounties). This is required for every track and is part of your
> entry.

Rules §08 item 01, verbatim:

> Your team/contact, track, project name, chosen missions or Intents, a working or reviewer-access
> link, and **the GitHub username that starred the bounties repository**.

**Which part actually fails — measured, not assumed (2026-11-08):**

| Thing | Result |
|---|---|
| `github.com/telegraphprotocol/bounties` | **HTTP 200** — public, not archived, 6 stargazers, last push 2026-11-01 |
| `api.github.com/repos/telegraphprotocol/bounties` | **200** — repo is fine |
| `api.github.com/orgs/telegraphprotocol` | **404** — it is a *user*, not an org (cosmetic) |
| `github.com/Rishidar-lab` (the entrant's account) | **404** — **this is the blocker** |
| `api.github.com/users/Rishidar-lab` | **404** |
| `github.com/telegraphprotocol/bounties/stargazers` (logged out) | **404** |
| local `gh` token for that account | `gh auth status` → "The token … is invalid" |

So: **the bounties repo is not missing — the entrant's GitHub identity is.** Because the star cannot
be cast from a 404 account, and the stargazers list needs auth, the star is currently
**UNVERIFIED, and no GitHub username can honestly be named in the §08-01 field.**

---

## Message to send (paste-ready)

> **Apps & Agents — eligibility question about the mandated bounties-repo star**
>
> Rule §05 item 06 requires starring `github.com/telegraphprotocol/bounties` and §08 item 01 requires
> "the GitHub username that starred" it. The repo itself is fine (200, public, not archived). The
> problem is my GitHub account: `github.com/Rishidar-lab` and `api.github.com/users/Rishidar-lab`
> both return **404**, and my local `gh` token for it is invalid — the account appears
> suspended/removed, and I can't push or star from it.
>
> Three questions, so I file honest information rather than guess:
>
> 1. **Is a star from a different, working GitHub account acceptable** — i.e. any account I control
>    — given the original identity is unrecoverable? If yes, that username goes in the §08-01 field.
> 2. **Alternatively, does the entry qualify with the star recorded as "attempted but not
>    satisfiable"?** I would rather state that plainly than invent a star.
> 3. **How should the star be evidenced?** `github.com/…/stargazers` returns 404 when logged out, and
>    the stargazers API needs auth, so I cannot self-check it from this machine. Is a screenshot of
>    the starred repo from the account enough?
>
> For context, this is the same account suspension that already forced our *reviewer-access link*
> onto Hugging Face (a signed git bundle, sha256 `468a7337…89a4`, publicly cloneable and
> hash-verified) — so both remaining GitHub touchpoints come from one root cause.
>
> Rules §11 "Network problems" says a verified platform issue can extend affected milestones; if
> this is a me-problem rather than a platform-problem, say so and I'll just create a new account.
> Happy to do whatever is cleanest.
>
> Track: Apps & Agents · project "Counterproof" (Telegraph intelligence, independently reproduced
> before use). Thanks!

---

## What must NOT be claimed until answered

- Do **not** write a GitHub username into §08-01 yet — none has been verified.
- Do **not** state the star exists.
- Do **not** invent a GitHub identity or a "starred on behalf of" artefact.
- Do **not** re-read `github.com/Rishidar-lab` as "restored" without a fresh 200.

## If the answer is "any working account is fine"

The owner creates (or uses) a working GitHub account, stars the repo from it, records **the exact
username**, takes a dated screenshot, and that username is filed in §08-01. That is the only
remaining GitHub dependency for the H2 entry.
