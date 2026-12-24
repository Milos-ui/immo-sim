#!/usr/bin/env python3
"""Monte Carlo simulation of a rental apartment held for 10 years.

All default numbers are ILLUSTRATIVE EXAMPLE ASSUMPTIONS, not market data,
not personal data and not financial advice.
"""
from __future__ import annotations

import argparse
import math
import random
import statistics
from dataclasses import dataclass, field, replace

HORIZON_YEARS = 10


@dataclass
class Assumptions:
    """Illustrative example assumptions (see README)."""

    price: float = 200_000.0          # purchase price
    area_m2: float = 60.0             # living area, only used for the default running costs
    rent: float = 900.0               # monthly rent paid by the tenant incl. service charges
    running_costs: float | None = None  # monthly costs paid to the property management; default 3.5 per m2
    renovation: float = 5_000.0       # initial renovation, depreciated over 15 years in the tax model
    equity_budget: float = 40_000.0   # cash available (compared with required equity)
    interest: float = 3.75            # mortgage interest, % p.a.
    fixed_years: int = 10             # fixed-interest period
    term_years: int = 35              # mortgage term
    purchase_costs: float = 0.10      # transfer tax, fees, etc. as share of price
    ltv: float = 0.90                 # loan-to-value
    tax_rate: float = 0.30            # marginal income tax rate (simplified)
    selling_costs: float = 0.05       # costs when selling after 10 years
    target_cashflow: float = 200.0    # monthly cash-flow target for the probability output
    n: int = 1000                     # number of simulated paths
    seed: int = 1

    def costs(self) -> float:
        return 3.5 * self.area_m2 if self.running_costs is None else self.running_costs


@dataclass
class PathResult:
    cf_year1: float
    cf_avg: float
    min_cumulative: float
    wealth: float
    equity_needed: float
    total: float
    annual_return: float
    yearly_cf: list[float] = field(default_factory=list)


def annuity(loan: float, annual_rate: float, months: int) -> float:
    """Monthly payment of an annuity loan."""
    if months <= 0:
        return 0.0
    r = annual_rate / 12
    return loan / months if r == 0 else loan * r / (1 - (1 + r) ** -months)


def poisson(rng: random.Random, lam: float) -> int:
    k, p, t = 0, rng.random(), math.exp(-lam)
    c = t
    while p > c:
        k += 1
        t *= lam / k
        c += t
    return k


def equity_needed(a: Assumptions, price: float) -> float:
    return price * (1 - a.ltv) + price * a.purchase_costs + a.renovation


def simulate_path(a: Assumptions, price: float, rng: random.Random) -> PathResult:
    loan = price * a.ltv
    balance = loan
    months_total = a.term_years * 12
    rate_interest = a.interest / 100
    payment = annuity(loan, rate_interest, months_total)
    rent, costs, value = a.rent, a.costs(), price
    cumulative, min_cumulative = 0.0, 0.0
    yearly: list[float] = []
    next_change = rng.expovariate(1 / 3)  # tenant changes on average every 3 years

    for year in range(1, HORIZON_YEARS + 1):
        inflation = rng.uniform(0.01, 0.05)
        crisis = rng.random() < 0.10
        if year == a.fixed_years + 1 and balance > 0:
            rate_interest = rng.uniform(0.02, 0.06)
            payment = annuity(balance, rate_interest, months_total - (year - 1) * 12)

        vacant = 0
        if year >= next_change:
            vacant += rng.choice([0, 0, 1, 1, 2, 3])
            next_change = year + rng.expovariate(1 / 3)
        if crisis:
            vacant += 2
        if rng.random() < 0.02:  # rent default
            vacant += rng.randint(3, 8)
        vacant = min(vacant, 12)

        repairs = sum(rng.uniform(300, 4000) for _ in range(poisson(rng, 0.4)))
        income = rent * (12 - vacant)

        interest_paid = 0.0
        for _ in range(12):
            if balance <= 0:
                break
            i = balance * rate_interest / 12
            interest_paid += i
            balance = max(0.0, balance - (payment - i))
        debt_service = payment * 12 if loan > 0 else 0.0

        depreciation = price * 0.70 * 0.015
        taxable = income - costs * 12 - interest_paid - depreciation - a.renovation / 15 - repairs
        tax = max(0.0, taxable) * a.tax_rate

        cashflow = income - costs * 12 - repairs - debt_service - tax
        yearly.append(cashflow / 12)
        cumulative += cashflow
        min_cumulative = min(min_cumulative, cumulative)

        value *= 1 + rng.gauss(0.02, 0.04) - (0.10 if crisis else 0)
        increase = inflation if inflation <= 0.03 else 0.03 + (inflation - 0.03) / 2
        rent *= 1 + increase
        costs *= 1 + inflation

    wealth = value * (1 - a.selling_costs) - balance
    equity = equity_needed(a, price)
    total = cumulative + wealth - equity
    if equity > 0 and cumulative + wealth > 0:
        annual = ((cumulative + wealth) / equity) ** (1 / HORIZON_YEARS) - 1
    else:
        annual = -1.0
    return PathResult(yearly[0], sum(yearly) / HORIZON_YEARS, min_cumulative, wealth, equity, total, annual, yearly)


def simulate(a: Assumptions, price: float | None = None, seed: int | None = None) -> list[PathResult]:
    rng = random.Random(a.seed if seed is None else seed)
    p = a.price if price is None else price
    return [simulate_path(a, p, rng) for _ in range(a.n)]


def percentile(values: list[float], p: float) -> float:
    v = sorted(values)
    idx = min(len(v) - 1, max(0, int(len(v) * p)))
    return v[idx]


def max_price(a: Assumptions, condition, seed: int = 2, lo: float = 30_000.0) -> float | None:
    """Highest purchase price (bisection) for which condition(results) holds."""
    hi = a.price * 2
    if not condition(simulate(a, lo, seed)):
        return None
    for _ in range(18):
        mid = (lo + hi) / 2
        if condition(simulate(a, mid, seed)):
            lo = mid
        else:
            hi = mid
    return lo


def summarize(a: Assumptions) -> dict:
    results = simulate(a)
    out = {
        "equity_needed": results[0].equity_needed,
        "monthly_payment": annuity(a.price * a.ltv, a.interest / 100, a.term_years * 12),
        "results": results,
    }
    out["max_price_cashflow_positive_80pct"] = max_price(
        a, lambda rs: percentile([r.cf_avg for r in rs], 0.2) >= 0)
    out["max_price_median_cashflow_target"] = max_price(
        a, lambda rs: statistics.median([r.cf_avg for r in rs]) >= a.target_cashflow)
    return out


def format_report(a: Assumptions, s: dict) -> str:
    rs: list[PathResult] = s["results"]
    eq = s["equity_needed"]
    budget = a.equity_budget + a.renovation
    lines = [
        "immo-sim | Monte Carlo, 10-year horizon | ILLUSTRATIVE EXAMPLE ASSUMPTIONS, not advice",
        f"Runs {a.n} | seed {a.seed}",
        f"Purchase price {a.price:,.0f} | equity needed {eq:,.0f} | budget {budget:,.0f}"
        + ("  [!] budget too low" if eq > budget else ""),
        f"Monthly payment {s['monthly_payment']:,.0f} | rent {a.rent:,.0f} | running costs {a.costs():,.0f}",
        "",
    ]
    rows = [
        ("Cash flow/month, year 1 after tax", "cf_year1"),
        ("Cash flow/month, avg over 10 years", "cf_avg"),
    ]
    for label, key in rows:
        v = [getattr(r, key) for r in rs]
        lines.append(f"{label:<36} bad(10%) {percentile(v, .1):+7.0f} | median {percentile(v, .5):+7.0f} | good(90%) {percentile(v, .9):+7.0f}")
    v = [r.min_cumulative for r in rs]
    lines.append(f"{'Largest cash hole (extra cash needed)':<36} bad(10%) {min(0, percentile(v, .1)):+7.0f} | median {min(0, percentile(v, .5)):+7.0f}")
    v = [r.wealth for r in rs]
    lines.append(f"{'Equity in property after 10y (sale-loan)':<36} bad(10%) {percentile(v, .1):7,.0f} | median {percentile(v, .5):7,.0f} | good(90%) {percentile(v, .9):7,.0f}")
    v = [r.annual_return for r in rs]
    lines.append(f"{'Return on equity p.a.':<36} bad(10%) {percentile(v, .1):7.1%} | median {percentile(v, .5):7.1%} | good(90%) {percentile(v, .9):7.1%}")
    loss = sum(r.total < 0 for r in rs) / len(rs)
    hit = sum(r.cf_avg >= a.target_cashflow for r in rs) / len(rs)
    lines.append(f"Chance of a loss after 10 years: {loss:.0%} | chance avg cash flow >= {a.target_cashflow:.0f}: {hit:.0%}")
    for label, key in (("avg cash flow >= 0 in 80% of runs", "max_price_cashflow_positive_80pct"),
                       (f"median avg cash flow >= {a.target_cashflow:.0f}", "max_price_median_cashflow_target")):
        val = s[key]
        lines.append(f"Max purchase price ({label}): " + ("not reachable" if val is None else f"{val:,.0f}"))
    return "\n".join(lines)


def save_chart(a: Assumptions, rs: list[PathResult], path: str) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2))
    totals = [r.total for r in rs]
    ax1.hist(totals, bins=40, color="#4c78a8", edgecolor="white")
    ax1.axvline(0, color="#b3261e", linestyle="--", label="break-even")
    ax1.axvline(statistics.median(totals), color="#1e2023", label="median")
    ax1.set_title("Total result after 10 years")
    ax1.set_xlabel("cash flows + property equity - equity invested")
    ax1.set_ylabel("simulated runs")
    ax1.legend()

    years = list(range(1, HORIZON_YEARS + 1))
    cols = list(zip(*[r.yearly_cf for r in rs]))
    p10 = [percentile(list(c), 0.1) for c in cols]
    p50 = [percentile(list(c), 0.5) for c in cols]
    p90 = [percentile(list(c), 0.9) for c in cols]
    ax2.fill_between(years, p10, p90, alpha=0.25, color="#4c78a8", label="10%-90%")
    ax2.plot(years, p50, color="#1e2023", label="median")
    ax2.axhline(0, color="#b3261e", linestyle="--")
    ax2.set_title("Monthly cash flow after tax per year")
    ax2.set_xlabel("year")
    ax2.legend()
    fig.suptitle("immo-sim example run (illustrative assumptions, not advice)")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def build_parser() -> argparse.ArgumentParser:
    d = Assumptions()
    ap = argparse.ArgumentParser(
        prog="immo-sim",
        description="Monte Carlo simulation of a rental apartment over 10 years. "
                    "Defaults are illustrative example assumptions, not advice.",
    )
    ap.add_argument("--price", type=float, default=d.price)
    ap.add_argument("--m2", type=float, default=d.area_m2, dest="area_m2")
    ap.add_argument("--rent", type=float, default=d.rent, help="monthly rent incl. service charges")
    ap.add_argument("--running-costs", type=float, default=None, help="monthly costs; default 3.5 per m2")
    ap.add_argument("--renovation", type=float, default=d.renovation)
    ap.add_argument("--equity-budget", type=float, default=d.equity_budget)
    ap.add_argument("--interest", type=float, default=d.interest, help="%% p.a.")
    ap.add_argument("--fixed-years", type=int, default=d.fixed_years)
    ap.add_argument("--term-years", type=int, default=d.term_years)
    ap.add_argument("--purchase-costs", type=float, default=d.purchase_costs)
    ap.add_argument("--ltv", type=float, default=d.ltv)
    ap.add_argument("--tax-rate", type=float, default=d.tax_rate)
    ap.add_argument("--target", type=float, default=d.target_cashflow, dest="target_cashflow")
    ap.add_argument("--n", type=int, default=d.n)
    ap.add_argument("--seed", type=int, default=d.seed)
    ap.add_argument("--chart", metavar="PNG", help="also save a PNG chart (needs matplotlib)")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    chart = args.chart
    del args.chart
    a = replace(Assumptions(), **vars(args))
    if a.n < 1:
        raise SystemExit("--n must be >= 1")
    s = summarize(a)
    print(format_report(a, s))
    if chart:
        save_chart(a, s["results"], chart)
        print(f"chart saved: {chart}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
