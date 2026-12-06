# TotalYields + CountYield — agent version, one live link

This is a small, working copy of the TotalYields monthly dividend calculator plus the CountYield weekly dividend and dividend cut impact calculators, made so an AI agent can call them instead of a person typing on a website. One service, one live link, three jobs.

No accounts, no paid services, no changes to the live totalyields.com or countyield.base44.app sites. Live since 2026-12-06 at https://totalyields-agent.onrender.com (free Render plan). Pricing: $0.01 each for the first 5 questions in total across all three tools, then $0.05 each after that — no payment is wired up yet, this is the recorded rule only.

## What it does, in plain words

You tell it two things:
- how much money is invested, e.g. $10,000
- the yearly yield %, e.g. 5%

It answers:
- how much per month, e.g. $41.67
- how much per year, e.g. $500
- how much per payment, if payments are monthly, quarterly or yearly

It can also do the extras from the site: DRIP (reinvest the income), yield growth over years, extra money added each year, and a simple after-tax guess.

It also does two CountYield jobs on the same live link:
- **Weekly dividend** — tell it shares owned and cash paid per share, e.g. 100 shares x $0.30 once a week. It answers $30 a week, $1,560 a year, $130 a month on average.
- **Dividend cut impact** — tell it the monthly income before the cut and the cut %, e.g. $200 a month, 25% cut. It answers $150 after, $50 shortfall a month, and if you give units owned and share price (1,000 units at $18), 334 extra units costing $6,012 to get the old income back.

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

Two more examples, same live link — CountYield jobs:

```bash
# Weekly dividend: 100 shares x $0.30, once a week
curl -X POST http://127.0.0.1:8000/calculate_weekly \
  -H "Content-Type: application/json" \
  -d '{"shares_owned": 100, "payment_per_share": 0.30, "payments_per_week": 1}'
# -> weekly: 30.00, annual: 1560.00, monthly_avg: 130.00

# Cut impact: $200/month, 25% cut, 1,000 units at $18
curl -X POST http://127.0.0.1:8000/calculate_cut \
  -H "Content-Type: application/json" \
  -d '{"monthly_income_before": 200, "cut_pct": 25, "share_price": 18, "units_owned": 1000}'
# -> monthly_after: 150.00, monthly_shortfall: 50.00, extra_units_whole: 334, extra_cost: 6012.00
```

## Deploying on Render (free)

This is **live** since 2026-12-06 at https://totalyields-agent.onrender.com (free Render plan, verified: GET /health ok, POST /calculate $10,000 at 5% = $41.67/month). Nothing here deploys itself — the Render steps below are how it got there.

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
5. Payment is **not** wired up yet. The rule decided 2026-12-06 is: $0.01 each for the first 5 questions in total across all three tools, then $0.05 each after that. That only starts once a way to take payment is added later.

Free-trade-off on Render: a free web service sleeps after 15 minutes with no traffic, and the next request takes about a minute to wake it up. That is fine for testing — it is how Render stays free.

See `go-live/render-deploy-check.md` for the full checklist.

## Files

- `calculator.py` — the calculator and the web service. Stdlib only. Binds to `0.0.0.0` and uses the `PORT` environment variable, so it works on a free host as well as locally.
- `mcp_tool.json` — the tool descriptions an AI agent reads (all three tools), so it knows what to send and what it gets back.
- `ucp.json` — the manifest for `/.well-known/ucp`, saying what the service can do for agents. Pricing: $0.01 each for the first 5 questions in total, then $0.05 each after that (decided 2026-12-06). No payment is wired up yet.
- `calculator-totalyields-only.py` — backup of the calculator before CountYield was merged in (TotalYields tool only).
- `TEST_REPORT.md` — what was actually run and what it actually returned.
- `Procfile` — start command for free hosts: `python3 calculator.py`.
- `requirements.txt` — empty on purpose: standard library only, nothing to install.
- `render.yaml` — Render Blueprint for a free web service (plan: free, start: `python3 calculator.py`, health check: `/health`). No card needed.
- `fly.toml` + `Dockerfile` — Fly.io pack, kept for reference only. Fly.io was dropped on 2026-12-06 because it needs a card after $1 / 7 days and can bill the whole month if over $5.
- `go-live/` — Step 1 checklist, ready listing texts, Post 1 ready for a final yes, and the Render deploy check. Nothing in there is submitted or posted.

## The maths, in one line

Annual = Investment × (Yield ÷ 100). Monthly = Annual ÷ 12. Per-payment = Annual ÷ payments per year.

Estimates only, not investment or tax advice. Real dividends can change.
