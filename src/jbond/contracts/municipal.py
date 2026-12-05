from .data_model import MunicipalContext, _number, _object
from ..instrument.bond.api.yield_discount_margin import price_from_yield, yield_from_price


def price_municipal(context: MunicipalContext, dependencies: dict) -> dict:
    """Price to maturity and evaluate all remaining call workouts at the same clean price."""
    bond, settlement = context.bond, context.settlement
    quote = _object(context.market_quote, "Market quote")
    value = _number(quote.get("value"), "Market quote value")
    if quote.get("type") == "price":
        ytm = yield_from_price(bond, value, settlement)
    elif quote.get("type") == "yield":
        ytm = value
    else:
        raise ValueError("Market quote type must be price or yield.")
    prices = price_from_yield(bond, ytm, settlement)
    clean = value if quote["type"] == "price" else prices.clean

    calls = [
        {
            "date": call.date.isoformat(),
            "price": call.price,
            "yield": yield_from_price(workout, clean, settlement),
        }
        for call, workout in bond.call_workouts(settlement)
    ]
    maturity = {"date": bond.maturity_date.isoformat(), "price": 100.0, "yield": ytm}
    # Prefer maturity when yields agree within solver precision.
    worst = min(calls, key=lambda call: call["yield"], default=maturity)
    if worst["yield"] >= ytm - 1e-9:
        worst = maturity
    return {
        "clean": prices.clean,
        "accrued": prices.accrued,
        "dirty": prices.dirty,
        "yield_to_maturity": ytm,
        "yield_to_call": calls[0]["yield"] if calls else None,
        "yield_to_worst": worst["yield"],
        "workout_date": worst["date"],
        "workout_price": worst["price"],
        "workout_type": "maturity" if worst is maturity else "call",
        "call_yields": calls,
    }
