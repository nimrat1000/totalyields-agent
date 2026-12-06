"""
TotalYields + CountYield — agent-ready version, one live link.
Local prototype / live service. Stdlib only, no paid services,
no external calls. One Render service, one live link:
https://totalyields-agent.onrender.com

Tool 1 — TotalYields monthly dividend income (POST /calculate):
    Annual Income = Investment x (Yield / 100)
    Monthly Income = Annual Income / 12
    Per-payment = Annual Income / payments per year
    Advanced model: DRIP, yield growth, annual contributions, tax estimate.
    Example: $10,000 at 5% = $500/year, $41.67/month.
    DRIP 10 years: $10,000 x 1.05^10 = $16,288.95.

Tool 2 — CountYield weekly dividend income (POST /calculate_weekly):
    per_payment = shares_owned x payment_per_share
    weekly = per_payment x payments_per_week (1 or 2)
    annual = weekly x 52
    monthly_avg = annual / 12
    Example: 100 shares x $0.30, once a week -> $30/week,
    $1,560/year, $130/month on average.

Tool 3 — CountYield dividend cut impact (POST /calculate_cut):
    monthly_after = monthly_before x (1 - cut_pct/100)
    monthly_shortfall = monthly_before - monthly_after
    extra_units_pct = cut_pct / (100 - cut_pct) x 100
    If units_owned and share_price are given, extra whole units
    (rounded up) and their cost are worked out.
    Example: 1,000 units, $0.20 -> $0.15 (25% cut),
    monthly $200 -> $150, shortfall $50, need 334 extra units,
    cost $6,012 at $18/unit.

Pricing (recorded rule only, no payment wired up yet):
    $0.01 each for the first 5 questions in total across all
    three tools, then $0.05 each after that.

Run the API:
    python3 calculator.py
    # listens on http://127.0.0.1:8000 by default
    # POST /calculate, POST /calculate_weekly, POST /calculate_cut
    # GET /health, GET /.well-known/ucp
    # On a public host, set PORT — the server binds to 0.0.0.0.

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


# ---------------------------------------------------------------------------
# Tool 1 — TotalYields monthly dividend income
# ---------------------------------------------------------------------------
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

    annual = investment * (yield_pct / 100.0)
    monthly = annual / 12.0
    per_payment = annual / payments_per_year if payments_per_year else annual
    after_tax_annual = annual * (1 - tax_pct / 100.0)
    after_tax_monthly = after_tax_annual / 12.0
    after_tax_per_payment = after_tax_annual / payments_per_year if payments_per_year else after_tax_annual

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
            balance = balance + year_after_tax + annual_contribution
        else:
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


# ---------------------------------------------------------------------------
# Tool 2 — CountYield weekly dividend income
# ---------------------------------------------------------------------------
def calculate_weekly_dividend(shares_owned, payment_per_share,
                              payments_per_week=1):
    """Weekly dividend income. Returns a dict of rounded money values.

    shares_owned: number of units held (>= 0)
    payment_per_share: cash paid per unit per payment (>= 0)
    payments_per_week: 1 or 2 (weekly or twice-weekly payer)
    """
    try:
        shares_owned = float(shares_owned)
        payment_per_share = float(payment_per_share)
        payments_per_week = int(payments_per_week)
    except (TypeError, ValueError):
        raise ValueError("shares_owned and payment_per_share must be numbers "
                         "and payments_per_week must be 1 or 2")
    if shares_owned < 0 or shares_owned > 1_000_000_000:
        raise ValueError("shares_owned must be between 0 and 1,000,000,000")
    if payment_per_share < 0 or payment_per_share > 1_000_000:
        raise ValueError("payment_per_share must be between 0 and 1,000,000")
    if payments_per_week not in (1, 2):
        raise ValueError("payments_per_week must be 1 or 2")

    per_payment = shares_owned * payment_per_share
    weekly = per_payment * payments_per_week
    payments_per_year = payments_per_week * 52
    annual = weekly * 52
    monthly_avg = annual / 12.0

    return {
        "per_payment": _round2(per_payment),
        "weekly": _round2(weekly),
        "annual": _round2(annual),
        "monthly_avg": _round2(monthly_avg),
        "payments_per_week": payments_per_week,
        "payments_per_year": payments_per_year,
        "shares_owned": _round2(shares_owned),
        "payment_per_share": _round2(payment_per_share),
    }


# ---------------------------------------------------------------------------
# Tool 3 — CountYield dividend cut impact
# ---------------------------------------------------------------------------
def calculate_cut_impact(monthly_income_before, cut_pct,
                         share_price=None, units_owned=None):
    """Dividend cut impact. Returns a dict of rounded money values.

    monthly_income_before: monthly cash before the cut (>= 0)
    cut_pct: payout cut %, 0-100 (25 = payout falls by a quarter)
    share_price: current price per unit, optional (> 0 if given)
    units_owned: units held, optional (>= 0 if given)
    Extra units/cost are only worked out when BOTH units_owned
    and share_price are given.
    """
    try:
        monthly_income_before = float(monthly_income_before)
        cut_pct = float(cut_pct)
    except (TypeError, ValueError):
        raise ValueError("monthly_income_before and cut_pct must be numbers")
    if monthly_income_before < 0 or monthly_income_before > 1_000_000_000:
        raise ValueError("monthly_income_before must be between 0 and 1,000,000,000")
    if not 0 <= cut_pct <= 100:
        raise ValueError("cut_pct must be between 0 and 100")

    if share_price in (None, ""):
        share_price = None
    else:
        try:
            share_price = float(share_price)
        except (TypeError, ValueError):
            raise ValueError("share_price must be a number")
        if share_price <= 0 or share_price > 1_000_000:
            raise ValueError("share_price must be between 0 and 1,000,000")
    if units_owned in (None, ""):
        units_owned = None
    else:
        try:
            units_owned = float(units_owned)
        except (TypeError, ValueError):
            raise ValueError("units_owned must be a number")
        if units_owned < 0 or units_owned > 1_000_000_000:
            raise ValueError("units_owned must be between 0 and 1,000,000,000")

    monthly_after = monthly_income_before * (1 - cut_pct / 100.0)
    monthly_shortfall = monthly_income_before - monthly_after
    annual_before = monthly_income_before * 12
    annual_after = monthly_after * 12
    annual_shortfall = monthly_shortfall * 12

    if cut_pct >= 100:
        extra_units_pct = None
    else:
        extra_units_pct = cut_pct / (100.0 - cut_pct) * 100.0

    result = {
        "monthly_before": _round2(monthly_income_before),
        "monthly_after": _round2(monthly_after),
        "monthly_shortfall": _round2(monthly_shortfall),
        "annual_before": _round2(annual_before),
        "annual_after": _round2(annual_after),
        "annual_shortfall": _round2(annual_shortfall),
        "cut_pct": _round2(cut_pct),
        "extra_units_pct": _round2(extra_units_pct) if extra_units_pct is not None else None,
        "extra_units_exact": None,
        "extra_units_whole": None,
        "extra_cost": None,
        "extra_cost_exact": None,
    }

    if units_owned is not None and monthly_income_before > 0:
        result["payment_per_unit_before"] = _round2(monthly_income_before / units_owned)
        result["payment_per_unit_after"] = _round2(monthly_after / units_owned)

    if (units_owned is not None and share_price is not None
            and extra_units_pct is not None):
        extra_exact = units_owned * extra_units_pct / 100.0
        extra_whole = math.ceil(extra_exact - 1e-9) if extra_exact > 0 else 0
        result["extra_units_exact"] = _round2(extra_exact)
        result["extra_units_whole"] = extra_whole
        result["extra_cost_exact"] = _round2(extra_exact * share_price)
        result["extra_cost"] = _round2(extra_whole * share_price)

    return result


def _run_tests():
    checks = []
    # --- Tool 1: TotalYields (9 checks, as before) ---
    r1 = calculate_dividend_income(10000, 5)
    checks.append(("10k at 5%, monthly", r1["annual"] == 500.00 and r1["monthly"] == 41.67 and r1["per_payment"] == 41.67))
    r2 = calculate_dividend_income(25000, 5)
    checks.append(("25k at 5%, monthly", r2["annual"] == 1250.00 and r2["monthly"] == 104.17 and r2["per_payment"] == 104.17))
    r3 = calculate_dividend_income(10000, 5, frequency="quarterly")
    checks.append(("10k at 5%, quarterly", r3["per_payment"] == 125.00 and r3["annual"] == 500.00))
    r4 = calculate_dividend_income(10000, 5, drip=True, years=10)
    checks.append(("10k at 5% DRIP 10y ending balance", r4["ending_balance"] == 16288.95))
    checks.append(("10k at 5% DRIP 10y total income", abs(r4["total_income"] - 6288.95) < 0.01))
    checks.append(("10k at 5% DRIP 10y next-year income", _round2(r4["ending_balance"] * 0.05) == 814.45))
    r5 = calculate_dividend_income(10000, 5, drip=False, years=10)
    checks.append(("10k at 5% no-DRIP 10y", r5["ending_balance"] == 10000.00 and r5["total_income"] == 5000.00))
    r6 = calculate_dividend_income(10000, 5, tax_pct=30)
    checks.append(("10k at 5% tax 30%", r6["after_tax_annual"] == 350.00 and r6["after_tax_monthly"] == 29.17))
    r7 = calculate_dividend_income(200000, 6)
    checks.append(("200k at 6% = $1,000/mo", r7["monthly"] == 1000.00))
    # --- Tool 2: weekly dividend (3 checks) ---
    w1 = calculate_weekly_dividend(100, 0.30, 1)
    checks.append(("weekly $30/wk", w1["per_payment"] == 30.00 and w1["weekly"] == 30.00
                   and w1["annual"] == 1560.00 and w1["monthly_avg"] == 130.00
                   and w1["payments_per_year"] == 52))
    w2 = calculate_weekly_dividend(100, 0.15, 2)
    checks.append(("twice-weekly $30/wk", w2["per_payment"] == 15.00 and w2["weekly"] == 30.00
                   and w2["annual"] == 1560.00 and w2["monthly_avg"] == 130.00
                   and w2["payments_per_year"] == 104))
    w3 = calculate_weekly_dividend(0, 0.50, 1)
    checks.append(("weekly zero shares", w3["weekly"] == 0.00 and w3["annual"] == 0.00))
    # --- Tool 3: cut impact (8 checks) ---
    c1 = calculate_cut_impact(200, 25, share_price=18, units_owned=1000)
    checks.append(("cut $200 25%", c1["monthly_after"] == 150.00 and c1["monthly_shortfall"] == 50.00
                   and c1["annual_shortfall"] == 600.00))
    checks.append(("cut extra units pct", c1["extra_units_pct"] == 33.33))
    checks.append(("cut extra units whole", c1["extra_units_whole"] == 334))
    checks.append(("cut extra cost", c1["extra_cost"] == 6012.00))
    checks.append(("cut extra cost exact", c1["extra_cost_exact"] == 6000.00))
    checks.append(("cut per-unit", c1["payment_per_unit_before"] == 0.20
                   and c1["payment_per_unit_after"] == 0.15))
    c2 = calculate_cut_impact(200, 25)
    checks.append(("cut no units", c2["monthly_after"] == 150.00
                   and c2["extra_units_pct"] == 33.33
                   and c2["extra_units_whole"] is None and c2["extra_cost"] is None))
    c3 = calculate_cut_impact(200, 0, share_price=18, units_owned=1000)
    checks.append(("cut 0%", c3["monthly_after"] == 200.00 and c3["monthly_shortfall"] == 0.00
                   and c3["extra_units_pct"] == 0.00 and c3["extra_units_whole"] == 0
                   and c3["extra_cost"] == 0.00))
    # --- Validation: bad inputs rejected (3 checks) ---
    for fn, args in [
        (calculate_cut_impact, (200, 150)),
        (calculate_weekly_dividend, (100, 0.30, 3)),
        (calculate_weekly_dividend, (-5, 0.30, 1)),
    ]:
        try:
            fn(*args)
            checks.append((f"reject {args}", False))
        except ValueError:
            checks.append((f"reject {args}", True))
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
                "tools": ["calculate_dividend_income", "calculate_weekly_dividend",
                          "calculate_cut_impact"],
                "endpoints": {
                    "calculate": "POST /calculate",
                    "calculate_weekly": "POST /calculate_weekly",
                    "calculate_cut": "POST /calculate_cut",
                },
            })
        elif self.path == "/.well-known/ucp":
            ucp_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ucp.json")
            try:
                with open(ucp_path, "r", encoding="utf-8") as f:
                    self._send_json(200, json.load(f))
            except FileNotFoundError:
                self._send_json(404, {"error": "ucp.json not found next to calculator.py"})
        else:
            self._send_json(404, {"error": "not found, try POST /calculate, POST /calculate_weekly, POST /calculate_cut or GET /health"})

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            data = json.loads(raw.decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            return None
        return data if isinstance(data, dict) else None

    def do_POST(self):
        if self.path == "/calculate":
            data = self._read_body()
            if data is None:
                self._send_json(400, {"error": "invalid JSON, body must be a JSON object"})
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
            if data.get("show_year_by_year") is False and result.get("years", 1) == 1:
                result.pop("year_by_year", None)
            self._send_json(200, result)
            return
        if self.path == "/calculate_weekly":
            data = self._read_body()
            if data is None:
                self._send_json(400, {"error": "invalid JSON, body must be a JSON object"})
                return
            try:
                result = calculate_weekly_dividend(
                    shares_owned=data.get("shares_owned"),
                    payment_per_share=data.get("payment_per_share"),
                    payments_per_week=data.get("payments_per_week", 1) or 1,
                )
            except ValueError as e:
                self._send_json(400, {"error": str(e)})
                return
            except TypeError as e:
                self._send_json(400, {"error": f"missing or invalid field: {e}"})
                return
            self._send_json(200, result)
            return
        if self.path == "/calculate_cut":
            data = self._read_body()
            if data is None:
                self._send_json(400, {"error": "invalid JSON, body must be a JSON object"})
                return
            try:
                args = {k: data.get(k) for k in
                        ("monthly_income_before", "cut_pct", "share_price", "units_owned")}
                args = {k: v for k, v in args.items() if v is not None}
                result = calculate_cut_impact(**args)
            except ValueError as e:
                self._send_json(400, {"error": str(e)})
                return
            except TypeError as e:
                self._send_json(400, {"error": f"missing or invalid field: {e}"})
                return
            self._send_json(200, result)
            return
        self._send_json(404, {"error": "not found, use POST /calculate, POST /calculate_weekly or POST /calculate_cut"})


if __name__ == "__main__":
    import sys
    if "--test" in sys.argv:
        ok = _run_tests()
        raise SystemExit(0 if ok else 1)
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print(f"TotalYields + CountYield agent tool running on http://0.0.0.0:{port}")
    print("POST /calculate  |  POST /calculate_weekly  |  POST /calculate_cut  |  GET /health  |  GET /.well-known/ucp")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
