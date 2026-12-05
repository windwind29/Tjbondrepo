from ..instrument.bond.api.yield_based_risk import yield_based_risk
from ..instrument.bond.api.yield_discount_margin import price_from_yield, yield_from_price
from .data_model import TreasuryContext, _number, _object, read_date


def _pricing(context: TreasuryContext, dependencies: dict) -> dict:
    quote = _object(context.market_quote, "Market quote")
    value = _number(quote.get("value"), "Market quote value")
    if quote.get("type") == "price":
        ytm = yield_from_price(context.bond, value, context.settlement)
    elif quote.get("type") == "yield":
        ytm = value
    else:
        raise ValueError("Market quote type must be price or yield.")
    prices = price_from_yield(context.bond, ytm, context.settlement)
    return {
        "yield": ytm,
        "annual_yield": ytm * (1 + ytm / 4),
        "current_yield": context.coupon * 100 / prices.clean,
        "clean": prices.clean,
        "accrued": prices.accrued,
        "dirty": prices.dirty,
    }


def _risk(context: TreasuryContext, dependencies: dict) -> dict:
    pricing = dependencies["treasury.price"]
    risk = yield_based_risk(context.bond, pricing["yield"], context.settlement)
    par_risk = pricing["dirty"] * risk.modified_duration / 100
    return {
        "modified_duration": risk.modified_duration,
        "convexity": risk.convexity,
        "par_risk": par_risk,
        "dv01": par_risk * context.face * 0.0001,
    }


def _invoice(context: TreasuryContext, dependencies: dict) -> dict:
    pricing = dependencies["treasury.price"]
    scale = context.face / 100
    principal = round(pricing["clean"] * scale, 2)
    accrued_cash = round(pricing["accrued"] * scale, 2)
    return {
        "face": context.face,
        "principal": principal,
        "accrued_cash": accrued_cash,
        "invoice": round(principal + accrued_cash, 2),
    }


def _spread(context: TreasuryContext, dependencies: dict) -> dict:
    if context.benchmark is None:
        return {"benchmark": None, "spread_bp": None}
    quote = _object(context.benchmark, "Benchmark quote")
    value = _number(quote.get("value"), "Benchmark quote value")
    if quote.get("type") == "price":
        settlement = read_date(quote.get("settlementDate"), "Benchmark settlementDate")
        benchmark = yield_from_price(context.bond, value, settlement)
    elif quote.get("type") == "yield":
        benchmark = value
    else:
        raise ValueError("Benchmark quote type must be price or yield.")
    return {
        "benchmark": benchmark,
        "spread_bp": (dependencies["treasury.price"]["yield"] - benchmark) * 10_000,
    }


def _curve(context: TreasuryContext, dependencies: dict) -> dict:
    ytm = dependencies["treasury.price"]["yield"]
    chart_start = ytm - min(0.01, (ytm + 2) / 2)
    chart_stop = ytm + 0.01
    chart_yields = [chart_start + index * (chart_stop - chart_start) / 20 for index in range(21)]
    return {
        "chart": [
            [rate, price_from_yield(context.bond, rate, context.settlement).clean]
            for rate in chart_yields
        ],
    }


def _cash_flows(context: TreasuryContext, dependencies: dict) -> dict:
    return {
        "cash_flows": [
            {
                "payment_date": flow.payment_date.isoformat(),
                "kind": flow.kind.value.title(),
                "accrual_start": str(flow.accrual_start or ""),
                "accrual_end": str(flow.accrual_end or ""),
                "amount": flow.amount,
            }
            for flow in context.bond.cash_flows(after=context.settlement)
        ],
    }


# Operations declare which result types they need. The graph binds those types to node IDs.
OPERATIONS = {
    "treasury.price": (_pricing, ()),
    "treasury.risk": (_risk, ("treasury.price",)),
    "treasury.invoice": (_invoice, ("treasury.price",)),
    "treasury.spread": (_spread, ("treasury.price",)),
    "treasury.priceYieldCurve": (_curve, ("treasury.price",)),
    "treasury.cashFlows": (_cash_flows, ()),
}
