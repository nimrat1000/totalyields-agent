# TotalYields — agent version (local prototype)

This is a small, working copy of the TotalYields monthly dividend calculator, made so an AI agent can call it instead of a person typing on the website.

No accounts, no paid services, no changes to the live totalyields.com site. This is a local demo only.

## What it does, in plain words

You tell it two things:
- how much money is invested, e.g. $10,000
- the yearly yield %, e.g. 5%

It answers:
- how much per month, e.g. $41.67
- how much per year, e.g. $500
- how much per payment, if payments are monthly, quarterly or yearly

It can also do the extras from the site: DRIP (reinvest the income), yield growth over years, extra money added each year, and a simple after-tax guess.

## How to run it

```bash
cd ~/workspace/goals/totalyields-agent-tool
python3 calculator.py
```

It runs on `http://127.0.0.1:8000`. Stop it with Ctrl+C.

Check it is alive:

```bash
curl http://127.0.0.1:8000/health
```

## How an agent calls it

One call, one answer:

```bash
curl -X POST http://127.0.0.1:8000/calculate \
  -H "Content-Type: application/json" \
  -d '{"investment": 10000, "yield_pct": 5, "frequency": "monthly"}'
```

Example answer:

```json
{
  "monthly": 41.67,
  "annual": 500.0,
  "per_payment": 41.67,
  "frequency": "monthly",
  "payments_per_year": 12,
  "after_tax_monthly": 41.67,
  "after_tax_annual": 500.0,
  "after_tax_per_payment": 41.67,
  "ending_balance": 10000.0,
  "total_income": 500.0,
  "total_after_tax_income": 500.0,
  "years": 1,
  "drip": false,
  "year_by_year": [
    {
      "year": 1,
      "starting_balance": 10000.0,
      "yield_pct": 5.0,
      "annual_income": 500.0,
      "after_tax_annual_income": 500.0,
      "ending_balance": 10000.0
    }
  ]
}
```

A longer example — DRIP for 10 years:

```bash
curl -X POST http://127.0.0.1:8000/calculate \
  -H "Content-Type: application/json" \
  -d '{"investment": 10000, "yield_pct": 5, "frequency": "monthly", "drip": true, "years": 10}'
```

That ends with a balance of $16,288.95, the same as the worked example on totalyields.com.

## Deploying on Render (free)

This is still a local prototype — it is **not** live yet. Nothing here deploys itself.

Render is the host picked on 2026-12-06. It is truly free: no credit card required, 750 free instance hours per workspace per month. Fly.io was dropped because it needs a card after $1 / 7 days and can bill the whole month if usage goes over $5 — see `go-live/render-deploy-check.md`.

To put it on a public URL, in plain words (dashboard only, no CLI needed):

1. Put these files in a GitHub repo, then in the Render dashboard: New -> Web Service -> connect that repo. Render reads `render.yaml` in this folder and sets it up as a free web service.
   - Start command: `python3 calculator.py` (already in `render.yaml` and `Procfile`). Render sets a `PORT` number itself and the server uses it.
   - Files the host needs: `calculator.py`, `ucp.json`, `mcp_tool.json`, `render.yaml`, `Procfile`, `requirements.txt` (empty on purpose — standard library only).
2. Render gives you a public URL, for example `https://totalyields-agent-xxxx.onrender.com`. That URL is what goes into the listings. Until you have it, listings cannot be submitted — they ask for it.
3. Check it works live with the same curl calls as above, but with the public URL instead of `127.0.0.1:8000`:
   - `GET <public URL>/health` should say `"status": "ok"`.
   - `POST <public URL>/calculate` with `{"investment": 10000, "yield_pct": 5}` should return `monthly: 41.67`.
4. Separately, the UCP file (`ucp.json`) also needs to live at `https://totalyields.com/.well-known/ucp` on the real website, so agents that find totalyields.com see what it can do. That is a small file upload on totalyields.com itself — it does not change the calculator pages.
5. Payment is **not** wired up yet. The rule decided 2026-12-06 is: free for the first 100 agent questions, then $0.05 per question after that. The first 100 are simply free, and the $0.05 only starts once a way to take payment is added later.

Free-trade-off on Render: a free web service sleeps after 15 minutes with no traffic, and the next request takes about a minute to wake it up. That is fine for testing — it is how Render stays free.

See `go-live/render-deploy-check.md` for the full checklist.

## Files

- `calculator.py` — the calculator and the web service. Stdlib only. Binds to `0.0.0.0` and uses the `PORT` environment variable, so it works on a free host as well as locally.
- `mcp_tool.json` — the tool description an AI agent reads, so it knows what to send and what it gets back.
- `ucp.json` — an example manifest for `totalyields.com/.well-known/ucp`, saying what the site can do for agents. Pricing: free for the first 100 agent questions, then $0.05 per question after that (decided 2026-12-06). No payment is taken during the free period.
- `TEST_REPORT.md` — what was actually run and what it actually returned.
- `Procfile` — start command for free hosts: `python3 calculator.py`.
- `requirements.txt` — empty on purpose: standard library only, nothing to install.
- `render.yaml` — Render Blueprint for a free web service (plan: free, start: `python3 calculator.py`, health check: `/health`). No card needed.
- `fly.toml` + `Dockerfile` — Fly.io pack, kept for reference only. Fly.io was dropped on 2026-12-06 because it needs a card after $1 / 7 days and can bill the whole month if over $5.
- `go-live/` — Step 1 checklist, ready listing texts, Post 1 ready for a final yes, and the Render deploy check. Nothing in there is submitted or posted.

## The maths, in one line

Annual = Investment × (Yield ÷ 100). Monthly = Annual ÷ 12. Per-payment = Annual ÷ payments per year.

Estimates only, not investment or tax advice. Real dividends can change.
