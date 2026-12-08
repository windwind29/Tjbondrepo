from datetime import date
from math import isfinite

import QuantLib as ql

from .bond import Bond


class TreasuryBill(Bond):
    """U.S. Treasury bill with ACT/360 bank-discount quotes and one redemption."""

    def __init__(self, *, issue_date: date, maturity_date: date, face_amount: float = 100.0) -> None:
        if issue_date >= maturity_date:
            raise ValueError("issue_date must be before maturity_date")
        if not isfinite(face_amount) or face_amount <= 0:
            raise ValueError("face_amount must be finite and positive")

        self.issue_date = issue_date
        self.maturity_date = maturity_date
        calendar = ql.UnitedStates(ql.UnitedStates.GovernmentBond)
        issue = ql.Date.from_date(issue_date)
        maturity = ql.Date.from_date(maturity_date)
        instrument = ql.ZeroCouponBond(1, calendar, face_amount, maturity, ql.Following, 100.0, issue)
        pricing = ql.ZeroCouponBond(1, calendar, face_amount, maturity, ql.Unadjusted, 100.0, issue)
        super().__init__(instrument, ql.Actual360(), ql.Annual, pricing_instrument=pricing)

    def _discount_fraction(self, settlement: date) -> float:
        if not self.issue_date <= settlement < self.maturity_date:
            raise ValueError("settlement must be on or after issue and before maturity")
        return (self.maturity_date - settlement).days / 360

    def price_from_discount_rate(self, discount_rate: float, settlement: date) -> float:
        """Return price per $100 face from a decimal annual bank discount rate."""
        fraction = self._discount_fraction(settlement)
        if not isfinite(discount_rate):
            raise ValueError("discount_rate must be finite")
        price = 100 * (1 - discount_rate * fraction)
        if not isfinite(price) or price <= 0:
            raise ValueError("discount_rate must imply a finite positive price")
        return price

    def discount_rate_from_price(self, price: float, settlement: date) -> float:
        """Return the decimal annual bank discount rate from a price per $100 face."""
        fraction = self._discount_fraction(settlement)
        if not isfinite(price) or price <= 0:
            raise ValueError("price must be finite and positive")
        discount_rate = (1 - price / 100) / fraction
        if not isfinite(discount_rate):
            raise ValueError("price must imply a finite discount rate")
        return discount_rate
