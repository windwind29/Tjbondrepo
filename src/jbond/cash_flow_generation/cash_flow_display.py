from collections.abc import Iterable

from .cash_flow_generator import CashFlow


def format_cash_flows(cash_flows: Iterable[CashFlow]) -> str:
    """Return a plain-text table with dates in ISO format and amounts to two decimals."""
    rows = [
        (
            flow.payment_date.isoformat(),
            flow.kind.value.title(),
            str(flow.accrual_start or ""),
            str(flow.accrual_end or ""),
            f"{flow.amount:,.2f}",
        )
        for flow in cash_flows
    ]
    if not rows:
        return "No cash flows."

    rows.insert(0, ("Payment date", "Type", "Accrual start", "Accrual end", "Amount"))
    amount_width = max(len(amount) for _, _, _, _, amount in rows)
    return "\n".join(
        f"{payment:<12}  {kind:<9}  {start:<13}  {end:<11}  {amount:>{amount_width}}"
        for payment, kind, start, end, amount in rows
    )
