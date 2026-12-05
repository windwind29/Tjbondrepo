from datetime import date
from math import isfinite
import re

from jbond import build_us_treasury, price_from_yield, yield_from_price
from jbond.instrument.bond.api.yield_based_risk import yield_based_risk


def number(value: str, label: str) -> float:
    try:
        result = float(value.strip())
    except ValueError:
        raise ValueError(f"{label} must be a number.") from None
    if not isfinite(result):
        raise ValueError(f"{label} must be a finite number.")
    return result


def clean_price(value: str, label: str) -> float:
    """Read a decimal quote or a Treasury quote in 32nds and eighths of a 32nd."""
    quote = re.fullmatch(r"(\d+)-(\d{2})([+0-7]?)", value.strip())
    if quote:
        points, ticks, eighths = quote.groups()
        if int(ticks) >= 32:
            raise ValueError(f"{label} must have fewer than 32 ticks after the hyphen.")
        fraction = 4 if eighths == "+" else int(eighths or "0")
        price = int(points) + int(ticks) / 32 + fraction / 256
    else:
        try:
            price = number(value, label)
        except ValueError:
            raise ValueError(f"{label} must be a decimal or Treasury quote such as 99-29+.") from None
    if price <= 0:
        raise ValueError(f"{label} must be positive.")
    return price


def read_date(value: str, label: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValueError(f"{label} must be a date in YYYY-MM-DD format.") from None


def analyze_treasury(fields: dict[str, str]) -> dict:
    coupon = number(fields.get("coupon", ""), "Coupon") / 100
    face = number(fields.get("face", ""), "Face amount")
    accrual = fields.get("accrual_start")
    bond = build_us_treasury(
        issue_date=read_date(fields.get("issue", ""), "Issue date"),
        accrual_start=read_date(accrual, "Accrual start") if accrual else None,
        maturity_date=read_date(fields.get("maturity", ""), "Maturity"),
        coupon_rate=coupon,
        face_amount=face,
    )
    settlement = read_date(fields.get("settlement", ""), "Settlement")
    mode = fields.get("solve")
    if mode == "yield":
        price = clean_price(fields.get("quote", ""), "Clean price")
        ytm = yield_from_price(bond, price, settlement)
    elif mode == "price":
        ytm = number(fields.get("yield", ""), "Yield") / 100
    else:
        raise ValueError("Choose whether to calculate yield or price.")

    prices = price_from_yield(bond, ytm, settlement)
    risk = yield_based_risk(bond, ytm, settlement)
    benchmark = None
    benchmark_mode = fields.get("benchmark_mode")
    if benchmark_mode == "same_bond":
        benchmark = yield_from_price(
            bond,
            clean_price(fields.get("benchmark_quote", ""), "Benchmark clean price"),
            read_date(fields.get("benchmark_settlement", ""), "Benchmark settlement"),
        )
    elif benchmark_mode == "yield":
        benchmark = number(fields.get("benchmark_yield", ""), "Benchmark yield") / 100
    elif benchmark_mode != "none":
        raise ValueError("Choose a benchmark source.")

    cash_flows = bond.cash_flows(after=settlement)
    scale = face / 100
    # The local slope of the dirty price divided by par gives the risk per unit of face.
    par_risk = prices.dirty * risk.modified_duration / 100
    principal = round(prices.clean * scale, 2)
    accrued_cash = round(prices.accrued * scale, 2)
    chart_start = ytm - min(0.01, (ytm + 2) / 2)
    chart_stop = ytm + 0.01
    chart_yields = [chart_start + index * (chart_stop - chart_start) / 20 for index in range(21)]
    return {
        "yield": ytm,
        "annual_yield": ytm * (1 + ytm / 4),
        "current_yield": coupon * 100 / prices.clean,
        "clean": prices.clean,
        "accrued": prices.accrued,
        "dirty": prices.dirty,
        "face": face,
        "principal": principal,
        "accrued_cash": accrued_cash,
        "invoice": round(principal + accrued_cash, 2),
        "benchmark": benchmark,
        "spread_bp": (ytm - benchmark) * 10_000 if benchmark is not None else None,
        "modified_duration": risk.modified_duration,
        "par_risk": par_risk,
        "convexity": risk.convexity,
        "dv01": par_risk * face * 0.0001,
        "chart": [[rate, price_from_yield(bond, rate, settlement).clean] for rate in chart_yields],
        "cash_flows": [
            {
                "payment_date": flow.payment_date.isoformat(),
                "kind": flow.kind.value.title(),
                "accrual_start": str(flow.accrual_start or ""),
                "accrual_end": str(flow.accrual_end or ""),
                "amount": flow.amount,
            }
            for flow in cash_flows
        ],
    }
