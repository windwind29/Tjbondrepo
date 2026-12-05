from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import date
from math import isfinite

import QuantLib as ql

from ...cash_flow_generation.coupon_schedule import coupon_schedule
from .bond import Bond


@dataclass(frozen=True)
class Call:
    """An optional redemption date and clean call price per 100 of face."""

    date: date
    price: float


class MunicipalBond(Bond):
    """Fixed-rate municipal bullet bond using semiannual 30/360 Bond Basis."""

    def __init__(
        self,
        *,
        issue_date: date,
        maturity_date: date,
        coupon_rate: float,
        face_amount: float = 100.0,
        accrual_start: date | None = None,
        first_coupon_date: date | None = None,
        penultimate_coupon_date: date | None = None,
        calls: Iterable[Call] = (),
    ) -> None:
        accrual_start = issue_date if accrual_start is None else accrual_start
        if not accrual_start <= issue_date < maturity_date:
            raise ValueError("accrual_start must be on or before issue, and issue before maturity")
        if not isfinite(coupon_rate) or coupon_rate < 0:
            raise ValueError("coupon_rate must be finite and nonnegative")
        if not isfinite(face_amount) or face_amount <= 0:
            raise ValueError("face_amount must be finite and positive")
        self.calls = tuple(sorted(calls, key=lambda call: call.date))
        if any(not issue_date < call.date < maturity_date for call in self.calls):
            raise ValueError("Call dates must be after issue and before maturity")
        if any(not isfinite(call.price) or call.price <= 0 for call in self.calls):
            raise ValueError("Call prices must be finite and positive")
        if len({call.date for call in self.calls}) != len(self.calls):
            raise ValueError("Call dates must be unique")

        self.maturity_date = maturity_date
        self._calendar = ql.UnitedStates(ql.UnitedStates.GovernmentBond)
        self._schedule = coupon_schedule(
            accrual_start, maturity_date, self._calendar, ql.Semiannual, False,
            first_coupon_date=first_coupon_date,
            penultimate_coupon_date=penultimate_coupon_date,
        )
        self._municipal_day_count = ql.Thirty360(ql.Thirty360.BondBasis)
        self._issue = ql.Date.from_date(issue_date)
        self._coupon_rate = coupon_rate
        self._face_amount = face_amount
        super().__init__(
            self._make_bond(self._schedule, 100, ql.Following),
            self._municipal_day_count,
            ql.Semiannual,
            pricing_instrument=self._make_bond(self._schedule, 100, ql.Unadjusted),
        )

    def _make_bond(
        self, schedule: ql.Schedule, redemption: float, payment_convention: int,
    ) -> ql.FixedRateBond:
        return ql.FixedRateBond(
            1, self._face_amount, schedule, [self._coupon_rate], self._municipal_day_count,
            payment_convention, redemption, self._issue, self._calendar,
        )

    def call_workouts(self, settlement: date) -> Iterator[tuple[Call, Bond]]:
        """Build remaining call cash flows, retaining accrued interest through each call."""
        for call in self.calls:
            if call.date <= settlement:
                continue
            end = ql.Date.from_date(call.date)
            dates = [day for day in self._schedule if day < end]
            schedule = ql.Schedule([*dates, end], self._calendar)
            instrument = self._make_bond(schedule, call.price, ql.Unadjusted)
            yield call, Bond(instrument, self._municipal_day_count, ql.Semiannual)
