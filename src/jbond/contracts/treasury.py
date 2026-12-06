from ..instrument.bond.api.yield_discount_margin import price_from_yield, yield_from_price
from .data_model import TreasuryContext, _number, _object, read_date
from .fixed_income import cash_flow_details, invoice_details, risk_details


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
    return risk_details(context.bond, pricing["yield"], context.settlement, pricing["dirty"], context.face)


def _invoice(context: TreasuryContext, dependencies: dict) -> dict:
    pricing = dependencies["treasury.price"]
    return invoice_details(context.face, pricing["clean"], pricing["accrued"])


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
    return cash_flow_details(context.bond, context.settlement)


# Operations declare which result types they need. The graph binds those types to node IDs.
OPERATIONS = {
    "treasury.price": (_pricing, ()),
    "treasury.risk": (_risk, ("treasury.price",)),
    "treasury.invoice": (_invoice, ("treasury.price",)),
    "treasury.spread": (_spread, ("treasury.price",)),
    "treasury.priceYieldCurve": (_curve, ("treasury.price",)),
    "treasury.cashFlows": (_cash_flows, ()),
}
