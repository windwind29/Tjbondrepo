from importlib.resources import files
import json
from math import isfinite
import re

from jbond.contracts import default_graph, execute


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



def municipal_graph() -> dict:
    return {"schemaVersion": 1, "nodes": [{"id": "pricing", "operation": "muni.price"}]}


def portfolio_run() -> dict:
    book = json.loads(files(__package__).joinpath("muni_book.json").read_text(encoding="utf-8"))
    return {
        "positions": book["positions"],
        "quotes": book["marketData"]["quotes"],
        "settlementDate": book["runConfig"]["settlementDate"],
        "results": execute(book, municipal_graph())["results"],
    }


def call_schedule(value: str) -> list[dict]:
    calls = []
    for line_number, line in enumerate(value.splitlines(), start=1):
        if line.strip():
            day, separator, price = line.partition(",")
            if not separator:
                raise ValueError(f"Call schedule line {line_number} must use YYYY-MM-DD, price.")
            calls.append({"date": day.strip(), "price": number(price, f"Call price on line {line_number}")})
    return calls


def dashboard_run(fields: dict[str, str], *, include_curve: bool = False) -> dict:
    """Convert the form's display units to the JSON contracts and execute them."""
    instrument_type = fields.get("instrument_type", "usTreasury")
    municipal = instrument_type == "usMunicipal"
    position_id = fields.get("position_id") or ("municipal" if municipal else "treasury")
    position = {
        "positionId": position_id,
        "instrumentType": instrument_type,
        "issueDate": fields.get("issue", ""),
        "maturityDate": fields.get("maturity", ""),
        "accrualStart": fields.get("accrual_start") or None,
        "couponRate": number(fields.get("coupon", ""), "Coupon") / 100,
        "faceAmount": number(fields.get("face", ""), "Face amount"),
    }
    first_coupon = fields.get("first_coupon_date")
    if first_coupon:
        position["firstCouponDate"] = first_coupon
    penultimate_coupon = fields.get("penultimate_coupon_date") or fields.get("last_coupon_date")
    if penultimate_coupon:
        position["penultimateCouponDate"] = penultimate_coupon
    if municipal:
        position["callSchedule"] = call_schedule(fields.get("call_schedule", ""))
    mode = fields.get("solve")
    if mode == "yield":
        quote = {"type": "price", "value": clean_price(fields.get("quote", ""), "Clean price")}
    elif mode == "price":
        quote = {"type": "yield", "value": number(fields.get("yield", ""), "Yield") / 100}
    else:
        raise ValueError("Choose whether to calculate yield or price.")

    benchmarks = {}
    mode = "none" if municipal else fields.get("benchmark_mode")
    if mode == "same_bond":
        benchmarks[position_id] = {
            "type": "price",
            "value": clean_price(fields.get("benchmark_quote", ""), "Benchmark clean price"),
            "settlementDate": fields.get("benchmark_settlement", ""),
        }
    elif mode == "yield":
        benchmarks[position_id] = {
            "type": "yield",
            "value": number(fields.get("benchmark_yield", ""), "Benchmark yield") / 100,
        }
    elif mode != "none":
        raise ValueError("Choose a benchmark source.")

    input_document = {
        "schemaVersion": 1,
        "marketData": {"quotes": {position_id: quote}, "benchmarks": benchmarks},
        "positions": [position],
        "runConfig": {"settlementDate": fields.get("settlement", "")},
    }
    graph = municipal_graph() if municipal else default_graph()
    if municipal:
        graph["nodes"].append({"id": "details", "operation": "muni.details", "dependsOn": ["pricing"]})
    elif not include_curve:
        graph["nodes"] = [
            node for node in graph["nodes"] if node["operation"] != "treasury.priceYieldCurve"
        ]
    output = execute(input_document, graph)
    summary = {
        key: value
        for result in output["results"][position_id].values()
        for key, value in result.items()
    }
    return {"input": input_document, "graph": graph, "output": output, "summary": summary}


def analyze_treasury(fields: dict[str, str]) -> dict:
    """Return the existing flat result for callers of the Treasury calculator."""
    return dashboard_run(fields, include_curve=True)["summary"]
