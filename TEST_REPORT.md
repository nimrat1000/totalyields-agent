# Test report — TotalYields agent tool

Date: 2026-12-06
Location: `~/workspace/goals/totalyields-agent-tool/`
Method: ran the code locally. Nothing was published, no external accounts were created, the live totalyields.com site was not touched.

## 1. Built-in unit checks

Command:

```bash
python3 calculator.py --test
```

Actual output:

```
PASS: 10k at 5%, monthly
PASS: 25k at 5%, monthly
PASS: 10k at 5%, quarterly
PASS: 10k at 5% DRIP 10y ending balance
PASS: 10k at 5% DRIP 10y total income
PASS: 10k at 5% DRIP 10y next-year income
PASS: 10k at 5% no-DRIP 10y
PASS: 10k at 5% tax 30%
PASS: 200k at 6% = $1,000/mo
9/9 checks passed
```

What those checks mean:
- $10,000 at 5% = $500.00/year, $41.67/month
- $25,000 at 5% = $1,250.00/year, $104.17/month
- $10,000 at 5%, quarterly = $125.00 per payment
- $10,000 at 5% with DRIP for 10 years = ending balance $16,288.95, total income $6,288.95, next-year income $814.45 — matches the site's worked example ($10,000 × 1.05^10)
- Same inputs without DRIP for 10 years = ending balance $10,000.00, total income $5,000.00
- $10,000 at 5% with 30% tax = $350.00/year after tax, $29.17/month after tax
- $200,000 at 6% = $1,000.00/month

## 2. JSON files are valid

```bash
python3 -m json.tool mcp_tool.json > /dev/null && echo "mcp_tool.json valid JSON"
python3 -m json.tool ucp.json > /dev/null && echo "ucp.json valid JSON"
```

Actual output:

```
mcp_tool.json valid JSON
ucp.json valid JSON
```

## 3. Live HTTP server test

Started the server locally on `http://127.0.0.1:8000`, ran curl calls, then stopped it.

### Health check

`GET /health` returned:

```json
{"service": "totalyields-agent-tool", "status": "ok", "tool": "calculate_dividend_income", "endpoints": {"calculate": "POST /calculate"}}
```

### $10,000 at 5%, monthly

`POST /calculate {"investment": 10000, "yield_pct": 5, "frequency": "monthly"}` returned:

```json
{"monthly": 41.67, "annual": 500.0, "per_payment": 41.67, "frequency": "monthly", "payments_per_year": 12, "after_tax_monthly": 41.67, "after_tax_annual": 500.0, "after_tax_per_payment": 41.67, "ending_balance": 10000.0, "total_income": 500.0, "total_after_tax_income": 500.0, "years": 1, "drip": false, "year_by_year": [{"year": 1, "starting_balance": 10000.0, "yield_pct": 5.0, "annual_income": 500.0, "after_tax_annual_income": 500.0, "ending_balance": 10000.0}]}
```

### $25,000 at 5%, monthly

`POST /calculate {"investment": 25000, "yield_pct": 5, "frequency": "monthly"}` returned:

```json
{"monthly": 104.17, "annual": 1250.0, "per_payment": 104.17, "frequency": "monthly", "payments_per_year": 12, "after_tax_monthly": 104.17, "after_tax_annual": 1250.0, "after_tax_per_payment": 104.17, "ending_balance": 25000.0, "total_income": 1250.0, "total_after_tax_income": 1250.0, "years": 1, "drip": false, "year_by_year": [{"year": 1, "starting_balance": 25000.0, "yield_pct": 5.0, "annual_income": 1250.0, "after_tax_annual_income": 1250.0, "ending_balance": 25000.0}]}
```

### DRIP for 10 years

`POST /calculate {"investment": 10000, "yield_pct": 5, "frequency": "monthly", "drip": true, "years": 10}` returned:

```
ending_balance: 16288.95
total_income: 6288.95
monthly: 41.67 annual: 500.0
```

### Quarterly

`POST /calculate {"investment": 10000, "yield_pct": 5, "frequency": "quarterly"}` returned:

```
per_payment: 125.0 annual: 500.0
```

### Tax 30%

`POST /calculate {"investment": 10000, "yield_pct": 5, "tax_pct": 30}` returned:

```
after_tax_annual: 350.0 after_tax_monthly: 29.17
```

### Bad input is rejected

`POST /calculate {"investment": 10000, "yield_pct": 150}` returned HTTP 400:

```json
{"error": "yield_pct must be between 0 and 100"}
```

### UCP manifest endpoint

`GET /.well-known/ucp` returned the `ucp.json` contents (first 400 characters shown in the test run, starting with the `calculate_dividend_income` capability).

Server was stopped after the tests. No server is left running.

## Result

All checks passed: 9/9 unit checks, valid JSON files, and all live HTTP calls returned the expected numbers above.

---

## 4. Merged test — TotalYields + CountYield, one service (2026-12-06)

CountYield was merged into this same service (user decision: one live link). The old TotalYields-only calculator was backed up as `calculator-totalyields-only.py`. No live site was changed; this was all tested locally.

### Built-in unit checks

Command:

```bash
python3 calculator.py --test
```

Actual output (last lines):

```
PASS: 10k at 5%, monthly
PASS: 25k at 5%, monthly
PASS: 10k at 5%, quarterly
PASS: 10k at 5% DRIP 10y ending balance
PASS: 10k at 5% DRIP 10y total income
PASS: 10k at 5% DRIP 10y next-year income
PASS: 10k at 5% no-DRIP 10y
PASS: 10k at 5% tax 30%
PASS: 200k at 6% = $1,000/mo
PASS: weekly $30/wk
PASS: twice-weekly $30/wk
PASS: weekly zero shares
PASS: cut $200 25%
PASS: cut extra units pct
PASS: cut extra units whole
PASS: cut extra cost
PASS: cut extra cost exact
PASS: cut per-unit
PASS: cut no units
PASS: cut 0%
PASS: reject (200, 150)
PASS: reject (100, 0.3, 3)
PASS: reject (-5, 0.3, 1)
23/23 checks passed
```

### Live HTTP server test (merged)

Started the merged server from `/tmp` on port 8003 (to prove `ucp.json` resolves next to the script, not the working directory), ran curl calls, then stopped it. No server is left running.

- `GET /health` returned `{"service": "totalyields-agent-tool", "status": "ok", "tools": ["calculate_dividend_income", "calculate_weekly_dividend", "calculate_cut_impact"], ...}` — all three tools listed.
- `POST /calculate {"investment": 10000, "yield_pct": 5, "frequency": "monthly"}` returned monthly 41.67, annual 500.0, per_payment 41.67.
- `POST /calculate_weekly {"shares_owned": 100, "payment_per_share": 0.30, "payments_per_week": 1}` returned weekly 30.0, annual 1560.0, monthly_avg 130.0, payments_per_year 52.
- `POST /calculate_cut {"monthly_income_before": 200, "cut_pct": 25, "share_price": 18, "units_owned": 1000}` returned monthly_after 150.0, monthly_shortfall 50.0, extra_units_whole 334, extra_cost 6012.0.
- Bad inputs all returned HTTP 400: yield 150% on `/calculate`, cut 150% on `/calculate_cut`, payments_per_week 3 on `/calculate_weekly`.
- `GET /.well-known/ucp` returned all three capabilities (`calculate_dividend_income`, `calculate_weekly_dividend`, `calculate_cut_impact`) with pricing $0.01 each for the first 5 questions in total across all three tools, then $0.05 each after that.

Note: the first live-test attempt hit a leftover CountYield test server still bound to port 8003 from an earlier session (health answered as the old CountYield-only service and `/calculate` 404'd). That leftover was killed, the port was confirmed free, and the test was re-run cleanly against the merged code — the results above are from the clean re-run.

### Result (merged)

All checks passed: 23/23 unit checks, valid JSON files, and all live HTTP calls for all three tools returned the expected numbers above.
