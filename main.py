#!/usr/bin/env python3
"""Crypto Portfolio Analyzer.

Reads holdings (symbol, quantity, avg_cost, current_price) from CSV and
optional target weights from JSON, then reports allocation, unrealized
profit/loss, concentration (Herfindahl-Hirschman Index) and the trades
needed to rebalance toward the target weights.

Part of the Crypto Market Analysis Toolkit. Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from dataclasses import dataclass


@dataclass
class Holding:
    symbol: str
    quantity: float
    avg_cost: float
    current_price: float

    @property
    def market_value(self) -> float:
        return self.quantity * self.current_price

    @property
    def cost_basis(self) -> float:
        return self.quantity * self.avg_cost

    @property
    def unrealized_pnl(self) -> float:
        return self.market_value - self.cost_basis

    @property
    def unrealized_pnl_pct(self) -> float:
        if self.cost_basis == 0:
            return 0.0
        return self.unrealized_pnl / self.cost_basis * 100.0


def load_holdings(path: str) -> list[Holding]:
    holdings: list[Holding] = []
    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        required = {"symbol", "quantity", "avg_cost", "current_price"}
        if reader.fieldnames is None or not required.issubset(
            {c.strip() for c in reader.fieldnames}
        ):
            raise ValueError(f"CSV must contain columns: {sorted(required)}")
        for row in reader:
            holdings.append(
                Holding(
                    symbol=row["symbol"].strip().upper(),
                    quantity=float(row["quantity"]),
                    avg_cost=float(row["avg_cost"]),
                    current_price=float(row["current_price"]),
                )
            )
    if not holdings:
        raise ValueError("No holdings found in CSV")
    return holdings


def load_targets(path: str) -> dict[str, float]:
    with open(path, encoding="utf-8") as fh:
        raw = json.load(fh)
    targets = {str(k).upper(): float(v) for k, v in raw.items()}
    total = sum(targets.values())
    if total <= 0:
        raise ValueError("Target weights must sum to a positive value")
    # Normalize so weights always sum to 1.0 even if given as percents.
    return {k: v / total for k, v in targets.items()}


def analyze(holdings: list[Holding], targets: dict[str, float] | None = None) -> dict:
    total_value = sum(h.market_value for h in holdings)
    total_cost = sum(h.cost_basis for h in holdings)
    if total_value <= 0:
        raise ValueError("Total portfolio value must be positive")

    positions = []
    for h in sorted(holdings, key=lambda x: x.market_value, reverse=True):
        weight = h.market_value / total_value
        positions.append(
            {
                "symbol": h.symbol,
                "quantity": h.quantity,
                "avg_cost": h.avg_cost,
                "current_price": h.current_price,
                "market_value": round(h.market_value, 2),
                "weight_pct": round(weight * 100, 2),
                "unrealized_pnl": round(h.unrealized_pnl, 2),
                "unrealized_pnl_pct": round(h.unrealized_pnl_pct, 2),
            }
        )

    weights = [h.market_value / total_value for h in holdings]
    hhi = sum(w * w for w in weights)  # 1/n (even) .. 1.0 (single asset)
    effective_assets = 1.0 / hhi if hhi else 0.0
    if hhi >= 0.50:
        concentration = "very high"
    elif hhi >= 0.25:
        concentration = "high"
    elif hhi >= 0.15:
        concentration = "moderate"
    else:
        concentration = "low"

    report = {
        "total_value": round(total_value, 2),
        "total_cost": round(total_cost, 2),
        "unrealized_pnl": round(total_value - total_cost, 2),
        "unrealized_pnl_pct": round(
            (total_value - total_cost) / total_cost * 100 if total_cost else 0.0, 2
        ),
        "positions": positions,
        "concentration": {
            "hhi": round(hhi, 4),
            "effective_assets": round(effective_assets, 2),
            "level": concentration,
        },
    }

    if targets:
        report["rebalance"] = rebalance_plan(holdings, targets, total_value)
    return report


def rebalance_plan(
    holdings: list[Holding], targets: dict[str, float], total_value: float
) -> list[dict]:
    """Trades (buy positive / sell negative) to reach target weights."""
    current = {h.symbol: h for h in holdings}
    plan = []
    for symbol in sorted(set(current) | set(targets)):
        target_weight = targets.get(symbol, 0.0)
        target_value = target_weight * total_value
        holding = current.get(symbol)
        current_value = holding.market_value if holding else 0.0
        delta_value = target_value - current_value
        price = holding.current_price if holding else 0.0
        plan.append(
            {
                "symbol": symbol,
                "current_weight_pct": round(current_value / total_value * 100, 2),
                "target_weight_pct": round(target_weight * 100, 2),
                "action": "buy" if delta_value > 0.01 else "sell" if delta_value < -0.01 else "hold",
                "delta_value": round(delta_value, 2),
                "delta_quantity": round(delta_value / price, 8) if price else None,
            }
        )
    return sorted(plan, key=lambda p: abs(p["delta_value"]), reverse=True)


def format_text(report: dict) -> str:
    lines = [
        "=== Crypto Portfolio Report ===",
        f"Total value : ${report['total_value']:,.2f}",
        f"Cost basis  : ${report['total_cost']:,.2f}",
        f"Unrealized  : ${report['unrealized_pnl']:+,.2f} "
        f"({report['unrealized_pnl_pct']:+.2f}%)",
        "",
        f"{'Symbol':<8}{'Weight':>8}{'Value':>14}{'P/L':>14}{'P/L %':>9}",
    ]
    for p in report["positions"]:
        lines.append(
            f"{p['symbol']:<8}{p['weight_pct']:>7.2f}%"
            f"${p['market_value']:>13,.2f}${p['unrealized_pnl']:>+13,.2f}"
            f"{p['unrealized_pnl_pct']:>+8.2f}%"
        )
    c = report["concentration"]
    lines += [
        "",
        f"Concentration: HHI {c['hhi']:.4f} ({c['level']}), "
        f"effective assets {c['effective_assets']:.2f}",
    ]
    if "rebalance" in report:
        lines += ["", "Rebalance plan (to target weights):"]
        for r in report["rebalance"]:
            lines.append(
                f"  {r['action'].upper():<4} {r['symbol']:<6} "
                f"${abs(r['delta_value']):>10,.2f}  "
                f"({r['current_weight_pct']:.2f}% -> {r['target_weight_pct']:.2f}%)"
            )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    here = os.path.dirname(os.path.abspath(__file__))
    parser = argparse.ArgumentParser(description="Analyze a crypto portfolio CSV.")
    parser.add_argument("--holdings", default=os.path.join(here, "holdings.csv"))
    parser.add_argument("--targets", default=os.path.join(here, "targets.json"))
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    args = parser.parse_args(argv)

    holdings = load_holdings(args.holdings)
    targets = load_targets(args.targets) if args.targets and os.path.exists(args.targets) else None
    report = analyze(holdings, targets)
    print(json.dumps(report, indent=2) if args.json else format_text(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
