# Crypto Portfolio Analyzer

Part of the **Crypto Market Analysis Toolkit** — dependency-free Python
programs for analyzing crypto markets (standard library only).

Reads holdings from CSV and optional target weights from JSON, then reports
allocation, unrealized profit/loss per position, portfolio concentration
(Herfindahl-Hirschman Index + effective number of assets), and a concrete
buy/sell rebalance plan toward the target weights.

## Usage

```bash
python3 main.py                 # uses bundled holdings.csv + targets.json
python3 main.py --holdings my.csv --targets my_targets.json
python3 main.py --json          # machine-readable report
```

`holdings.csv` columns: `symbol,quantity,avg_cost,current_price`.
`targets.json`: object mapping symbol to target weight (fractions or percents).

## Tests

```bash
python3 -m unittest test_main -v
```
