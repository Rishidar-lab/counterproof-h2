# H2 — Next Actions (2026-11-09, Jennifer)

Ordered by what unblocks what. **Items 1–3 are the only path to a *new* result; every one needs a human and is irreversible on-chain. Do not automate them. Do not treat `--live` or a prior simulation as authorization.**

## A. Testnet "win" attempt (optional — may legitimately still end in HOLD)
> Per `ops/h2/TESTNET_EXECUTION_PLAN.md §3.1`, even a flawless second purchase may return HOLD. This is an *attempt*, not a guaranteed win.

1. **[HUMAN]** Faucet gas. Open `https://sepolia-faucet.pk910.de`, paste `0xeA426bDB…5254`, **solve the captcha** (`requiredForStart`), mine, claim. Cost: none. No bypass exists or is to be attempted.
   - verify: `.venv/bin/python scripts/h2_mint.py` → expect `can pay gas YES` (today: NO).
2. **[OWNER, irreversible]** One mint: `.venv/bin/python scripts/h2_mint.py --send` → `mint(buyer, 20000)`, chain 11155111, ≤ 0.0001 ETH. Confirm the uncommitted `--amount` default (20 000) is in effect, or pass `--amount 20000` explicitly.
3. **[OWNER, irreversible]** One purchase: `bash scripts/h2_purchase.sh --live --epoch h2-followup-1` → spends 10 000 atomic test-USDC (cap `MAX_USDC=0.01`). Capture tx hash + receipt + gate verdict; **do not retry a paid tx on failure** — classify the cause first.

## B. Eligibility (organizer/owner — independent of A; A is worthless if B fails)
4. **[ORGANIZER]** H2 **submission form 404** — confirm the live URL / that submissions are open. Inquiry draft: `ops/h2/ORGANIZER_INQUIRY_GITHUB_20261108.md` (unsent).
5. **[OWNER]** Confirm **H2 registration** (currently UNVERIFIED).
6. **[ORGANIZER]** Resolve **Rules §5-06** (star bounties repo) given the **suspended** GitHub account — get a written accommodation or it can rule the entry ineligible regardless of engineering.

## C. Repo hygiene (reversible, owner-gated)
7. Decide whether to **commit** the safety-positive `h2_mint.py --amount` default (30M→20k) + the formatting pass + `TESTNET_EXECUTION_PLAN.md` + this session's three docs on `agent/jen-faucet-live-recon-20261103`. Jen recommendation: commit them (scoped, verified) so the 20k default and the plan are not lost; do **not** merge to `main` (frozen refs: `main`, tag `h2-submission`).

## What NOT to do
- No mainnet tx, no real-value spend, no second follow-up purchase, no faucet-captcha bypass, no gas request to third parties (`0x5e437bee…`/`0xa5600c2b…` are **not ours**), no auto-retry of a paid tx, no submission/publication without explicit owner say-so.
