# immo-sim

A small **Monte Carlo simulator** that plays a rental apartment investment through **10 years**, 1,000 times by default, and reports the spread of cash flows, the largest cash shortfall, the equity left after a sale, and the return on equity.

The simulation core uses only the Python standard library. Charts are optional and need Matplotlib. **No scraped or personal data** is included: every input is a number you pass on the command line.

> **Disclaimer:** All default values are **illustrative example assumptions** chosen to demonstrate the model. They are not market data, not anyone's personal finances, and **not financial, tax or investment advice**.

## Quickstart

```bash
git clone https://github.com/Milos-ui/immo-sim
cd immo-sim
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt      # only needed for --chart

python -m immo_sim
python -m immo_sim --price 180000 --rent 850 --m2 55 --chart result.png
```

Useful options: `--price`, `--rent`, `--m2`, `--running-costs`, `--renovation`, `--equity-budget`, `--interest`, `--fixed-years`, `--term-years`, `--purchase-costs`, `--ltv`, `--tax-rate`, `--target`, `--n`, `--seed`, `--chart PNG`. Run `python -m immo_sim --help` for details.

## Example output (default example assumptions)

```text
immo-sim | Monte Carlo, 10-year horizon | ILLUSTRATIVE EXAMPLE ASSUMPTIONS, not advice
Runs 1000 | seed 1
Purchase price 200,000 | equity needed 45,000 | budget 45,000
Monthly payment 770 | rent 900 | running costs 210

Cash flow/month, year 1 after tax    bad(10%)    -404 | median     -80 | good(90%)     -80
Cash flow/month, avg over 10 years   bad(10%)    -200 | median    -125 | good(90%)     -65
Largest cash hole (extra cash needed) bad(10%)  -24216 | median  -15332
Equity in property after 10y (sale-loan) bad(10%)  19,129 | median  57,642 | good(90%) 104,466
Return on equity p.a.                bad(10%)  -27.4% | median   -0.5% | good(90%)    7.0%
Chance of a loss after 10 years: 53% | chance avg cash flow >= 200: 0%
Max purchase price (avg cash flow >= 0 in 80% of runs): 148,422
Max purchase price (median avg cash flow >= 200): 94,760
```

![Example distribution](assets/sample-distribution.png)

*Left: distribution of the total result after 10 years (cash flows + equity in the property after selling and repaying the loan − equity invested). Right: monthly cash flow after tax per year, median and 10–90 % band.*

## Model and example assumptions

Each simulated year draws random values for:

| Factor | Example assumption |
|---|---|
| Tenant change | on average every 3 years, then 0–3 months vacancy |
| Rent default | 2 % chance per year, 3–8 months lost |
| Repairs | Poisson, on average 0.4 per year, 300–4,000 each |
| Inflation | uniform 1–5 %; rent rises fully up to 3 %, above that only half of the excess |
| Interest after fixed period | uniform 2–6 % |
| Property value | about 2 % ± 4 % per year |
| Crisis year | 10 % chance: value −10 %, +2 months vacancy |

Other simplifications:

- Annuity mortgage; purchase costs and down payment come from equity.
- Simplified tax view: (rent − running costs − interest − depreciation − renovation/15 − repairs) × marginal tax rate, never below zero. Loss carry-forward, depreciation rules and local specifics differ by country.
- Sale after 10 years with 5 % selling costs.
- "Max purchase price" is found by bisection for two conditions: average cash flow ≥ 0 in 80 % of runs, and median average cash flow ≥ target.

## Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

## License

MIT, see [LICENSE](LICENSE).
