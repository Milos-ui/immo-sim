import subprocess
import sys
from pathlib import Path

from immo_sim.simulate import Assumptions, annuity, percentile, simulate, summarize

ROOT = Path(__file__).resolve().parents[1]


def test_annuity_zero_interest():
    assert annuity(120_000, 0, 120) == 1000


def test_annuity_positive():
    p = annuity(180_000, 0.0375, 35 * 12)
    assert 700 < p < 850


def test_deterministic_with_seed():
    a = Assumptions(n=50)
    assert [r.total for r in simulate(a)] == [r.total for r in simulate(a)]
    assert [r.total for r in simulate(a)] != [r.total for r in simulate(a, seed=7)]


def test_equity_needed():
    a = Assumptions(price=200_000, ltv=0.9, purchase_costs=0.10, renovation=5_000)
    assert simulate(a, )[0].equity_needed == 45_000


def test_percentile_bounds():
    assert percentile([1, 2, 3], 0.99) == 3
    assert percentile([1, 2, 3], 0.0) == 1


def test_lower_price_improves_cashflow():
    a = Assumptions(n=200)
    high = sorted(r.cf_avg for r in simulate(a, 250_000))[100]
    low = sorted(r.cf_avg for r in simulate(a, 120_000))[100]
    assert low > high


def test_summary_keys():
    s = summarize(Assumptions(n=100))
    assert len(s["results"]) == 100
    assert "max_price_cashflow_positive_80pct" in s


def test_cli_runs_and_writes_chart(tmp_path):
    png = tmp_path / "chart.png"
    r = subprocess.run([sys.executable, "-m", "immo_sim", "--n", "100", "--chart", str(png)],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "ILLUSTRATIVE EXAMPLE ASSUMPTIONS" in r.stdout
    assert png.exists() and png.stat().st_size > 1000
