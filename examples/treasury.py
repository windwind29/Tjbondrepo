"""Generate cash flows and calculate price and yield for an illustrative Treasury."""

from datetime import date

from jbond import build_us_treasury, price_from_yield, yield_from_price


def main() -> None:
    face_amount = 1_000.0
    bond = build_us_treasury(
        issue_date=date(2024, 5, 15),
        maturity_date=date(2029, 5, 15),
        coupon_rate=0.0425,
        face_amount=face_amount,
    )
    settlement = bond.settlement_date(date(2025, 3, 3))
    input_yield = 0.045
    prices = price_from_yield(bond, input_yield, settlement)
    recovered_yield = yield_from_price(bond, prices.clean, settlement)

    print(f"4.25% Treasury note due 2029-05-15 | Face amount USD {face_amount:,.2f}")
    print(f"Settlement {settlement} | Input yield {input_yield:.4%}")
    print(f"{'Payment date':<14} {'Type':<10} {'Amount (USD)':>12}")
    for payment in bond.cash_flows(after=settlement):
        print(f"{payment.payment_date!s:<14} {payment.kind.value:<10} {payment.amount:>12,.2f}")

    print(f"Clean price per 100  {prices.clean:>10.6f}")
    print(f"Accrued per 100      {prices.accrued:>10.6f}")
    print(f"Dirty price per 100  {prices.dirty:>10.6f}")
    print(f"Yield from price     {recovered_yield:>10.6%}")


if __name__ == "__main__":
    main()
