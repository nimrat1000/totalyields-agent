"""
TotalYields — Monthly Dividend Income Calculator, agent-ready version.
Local prototype only. Stdlib only, no paid services, no external calls.

Core formula from totalyields.com:
    Annual Income = Investment x (Yield / 100)
    Monthly Income = Annual Income / 12
    Per-payment = Annual Income / payments per year

Advanced model (matches the site's Advanced Mode notes):
- DRIP: income is reinvested at the end of each year, so the balance
  grows. Example on the site: $10,000 at 5% for 10 years with DRIP
  gives $10,000 x 1.05^10 = $16,288.95.
- Growth: the yield rate itself grows by growth_pct each year.
  Year 1 yield = yield_pct, Year 2 = yield_pct x (1 + growth), etc.
  The site notes its model "increases the income rate applied to
  the balance each year".
- Annual contribution: added to the balance at the end of each year.
- Tax: a simple estimate only, not tax advice.
  after_tax = pre-tax x (1 - tax_pct / 100).
  With DRIP + tax, the after-tax income is what is reinvested.

Run the API:
    python3 calculator.py
    # listens on http://127.0.0.1:8000 by default, POST /calculate
    # On a public host, set PORT (e.g. PORT=8000) — the server binds
    # to 0.0.0.0 so the host can reach it. See README "Deploying it"
    # and Procfile. Stdlib only, so no requirements to install.

Run the built-in checks:
    python3 calculator.py --test
"""

import json
import math
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FREQUENCY_PAYMENTS = {
    "monthly": 12,
    "quarterly": 4,
    "semi-annual": 2,
    "semiannual": 2,
    "annual": 1,
    "yearly": 1,
}


def _round2(x):
    return round(float(x) + 1e-9, 2)


def calculate_dividend_income(investment, yield_pct, frequency="monthly",
                              drip=False, years=1, growth_pct=0,
                              annual_contribution=0, tax_pct=0):
    """Calculate dividend income. Returns a dict of rounded money values.

    investment: total amount invested (>= 0)
    yield_pct: expected annual dividend yield %, 0-100
    frequency: 'monthly' | 'quarterly' | 'semi-annual' | 'annual'
    drip: True = reinvest income, False = take it as cash
    years: time horizon, integer 1-50
    growth_pct: yield grows by this % each year, 0-100
    annual_contribution: money added at the end of each year (>= 0)
    tax_pct: estimated tax rate %, 0-100 (simple estimate, not tax advice)
    """
    # --- validation ---
    try:
        investment = float(investment)
        yield_pct = float(yield_pct)
        growth_pct = float(growth_pct)
        annual_contribution = float(annual_contribution)
        tax_pct = float(tax_pct)
        years = int(years)
    except (TypeError, ValueError):
        raise ValueError("investment, yield_pct, growth_pct, annual_contribution, "
                         "tax_pct must be numbers and years must be an integer")
    if investment < 0 or investment > 1_000_000_000:
        raise ValueError("investment must be between 0 and 1,000,000,000")
    if not 0 <= yield_pct <= 100:
        raise ValueError("yield_pct must be between 0 and 100")
    if not 0 <= growth_pct <= 100:
        raise ValueError("growth_pct must be between 0 and 100")
    if not 0 <= tax_pct <= 100:
        raise ValueError("tax_pct must be between 0 and 100")
    if annual_contribution < 0:
        raise ValueError("annual_contribution must be >= 0")
    if not 1 <= years <= 50:
        raise ValueError("years must be between 1 and 50")
    if isinstance(frequency, str):
        freq = frequency.strip().lower()
    else:
        raise ValueError("frequency must be a string")
    if freq not in FREQUENCY_PAYMENTS:
        raise ValueError("frequency must be one of: monthly, quarterly, "
                         "semi-annual, annual")
    drip = bool(drip)

    payments_per_year = FREQUENCY_PAYMENTS[freq]

    # Year 1 (the headline figures on the site)
    annual = investment * (yield_pct / 100.0)
    monthly = annual / 12.0
    per_payment = annual / payments_per_year if payments_per_year else annual
    after_tax_annual = annual * (1 - tax_pct / 100.0)
    after_tax_monthly = after_tax_annual / 12.0
    after_tax_per_payment = after_tax_annual / payments_per_year if payments_per_year else after_tax_annual

    # Year-by-year simulation
    balance = float(investment)
    total_income = 0.0
    total_after_tax_income = 0.0
    year_by_year = []
    for year in range(1, years + 1):
        effective_yield = yield_pct * ((1 + growth_pct / 100.0) ** (year - 1))
        year_income = balance * (effective_yield / 100.0)
        year_after_tax = year_income * (1 - tax_pct / 100.0)
        starting_balance = balance
        if drip:
            # Reinvest the after-tax income, then add the contribution.
            balance = balance + year_after_tax + annual_contribution
        else:
            # Cash is taken out, so only the contribution grows the balance.
            balance = balance + annual_contribution
        total_income += year_income
        total_after_tax_income += year_after_tax
        year_by_year.append({
            "year": year,
            "starting_balance": _round2(starting_balance),
            "yield_pct": _round2(effective_yield),
            "annual_income": _round2(year_income),
            "after_tax_annual_income": _round2(year_after_tax),
            "ending_balance": _round2(balance),
        })

    return {
        "monthly": _round2(monthly),
        "annual": _round2(annual),
        "per_payment": _round2(per_payment),
        "frequency": freq,
        "payments_per_year": payments_per_year,
        "after_tax_monthly": _round2(after_tax_monthly),
        "after_tax_annual": _round2(after_tax_annual),
        "after_tax_per_payment": _round2(after_tax_per_payment),
        "ending_balance": _round2(balance),
        "total_income": _round2(total_income),
        "total_after_tax_income": _round2(total_after_tax_income),
        "years": years,
        "drip": drip,
        "year_by_year": year_by_year,
    }


def _run_tests():
    checks = []
    # 1. $10,000 at 5% -> $500/year, $41.67/month
    r1 = calculate_dividend_income(10000, 5)
    checks.append(("10k at 5%, monthly", r1["annual"] == 500.00 and r1["monthly"] == 41.67 and r1["per_payment"] == 41.67))
    # 2. $25,000 at 5% -> $1,250/year, $104.17/month
    r2 = calculate_dividend_income(25000, 5)
    checks.append(("25k at 5%, monthly", r2["annual"] == 1250.00 and r2["monthly"] == 104.17 and r2["per_payment"] == 104.17))
    # 3. Quarterly per-payment: $10,000 at 5% -> $125 per quarter
    r3 = calculate_dividend_income(10000, 5, frequency="quarterly")
    checks.append(("10k at 5%, quarterly", r3["per_payment"] == 125.00 and r3["annual"] == 500.00))
    # 4. DRIP 10 years: $10,000 x 1.05^10 = $16,288.95, next-year income $814.45
    r4 = calculate_dividend_income(10000, 5, drip=True, years=10)
    checks.append(("10k at 5% DRIP 10y ending balance", r4["ending_balance"] == 16288.95))
    checks.append(("10k at 5% DRIP 10y total income", abs(r4["total_income"] - 6288.95) < 0.01))
    # next-year income implied by ending balance: 16288.95 * 5% = 814.45
    checks.append(("10k at 5% DRIP 10y next-year income", _round2(r4["ending_balance"] * 0.05) == 814.45))
    # 5. No DRIP 10 years: balance stays $10,000, total income $5,000
    r5 = calculate_dividend_income(10000, 5, drip=False, years=10)
    checks.append(("10k at 5% no-DRIP 10y", r5["ending_balance"] == 10000.00 and r5["total_income"] == 5000.00))
    # 6. Tax: $10,000 at 5% with 30% tax -> $350 after tax / year, $29.17 / month
    r6 = calculate_dividend_income(10000, 5, tax_pct=30)
    checks.append(("10k at 5% tax 30%", r6["after_tax_annual"] == 350.00 and r6["after_tax_monthly"] == 29.17))
    # 7. $1,000/month goal check: at 6%, $12,000 / 0.06 = $200,000
    r7 = calculate_dividend_income(200000, 6)
    checks.append(("200k at 6% = $1,000/mo", r7["monthly"] == 1000.00))
    for name, ok in checks:
        print(f"{'PASS' if ok else 'FAIL'}: {name}")
    print(f"{sum(1 for _, ok in checks if ok)}/{len(checks)} checks passed")
    return all(ok for _, ok in checks)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):  # keep logs quiet
        pass

    def _send_json(self, status, obj):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/health"):
            self._send_json(200, {
                "service": "totalyields-agent-tool",
                "status": "ok",
                "tool": "calculate_dividend_income",
                "endpoints": {"calculate": "POST /calculate"},
            })
        elif self.path == "/.well-known/ucp":
            # Resolve next to this file, not the working directory,
            # so it works when a host starts it from anywhere.
            ucp_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ucp.json")
            try:
                with open(ucp_path, "r", encoding="utf-8") as f:
                    self._send_json(200, json.load(f))
            except FileNotFoundError:
                self._send_json(404, {"error": "ucp.json not found next to calculator.py"})
        else:
            self._send_json(404, {"error": "not found, try POST /calculate or GET /health"})

    def do_POST(self):
        if self.path != "/calculate":
            self._send_json(404, {"error": "not found, use POST /calculate"})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            data = json.loads(raw.decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            self._send_json(400, {"error": "invalid JSON"})
            return
        if not isinstance(data, dict):
            self._send_json(400, {"error": "body must be a JSON object"})
            return
        try:
            result = calculate_dividend_income(
                investment=data.get("investment"),
                yield_pct=data.get("yield_pct"),
                frequency=data.get("frequency", "monthly"),
                drip=data.get("drip", False),
                years=data.get("years", 1),
                growth_pct=data.get("growth_pct", 0),
                annual_contribution=data.get("annual_contribution", 0),
                tax_pct=data.get("tax_pct", 0),
            )
        except ValueError as e:
            self._send_json(400, {"error": str(e)})
            return
        except TypeError as e:
            self._send_json(400, {"error": f"missing or invalid field: {e}"})
            return
        # year_by_year is included by default; allow ?table=off style opt-out
        if data.get("show_year_by_year") is False and result.get("years", 1) == 1:
            result.pop("year_by_year", None)
        self._send_json(200, result)


if __name__ == "__main__":
    import sys
    if "--test" in sys.argv:
        ok = _run_tests()
        raise SystemExit(0 if ok else 1)
    # PORT is set by most free hosts (Render, Railway, Fly.io).
    # Default 8000 locally. Bind 0.0.0.0 so a host can reach it;
    # locally it is still reachable at http://127.0.0.1:8000.
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print(f"TotalYields agent tool running on http://0.0.0.0:{port}")
    print("POST /calculate  |  GET /health  |  GET /.well-known/ucp")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
