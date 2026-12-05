from datetime import date

import QuantLib as ql


def coupon_schedule(
    accrual_start: date,
    maturity_date: date,
    calendar: ql.Calendar,
    frequency: int,
    end_of_month: bool,
    *,
    first_coupon_date: date | None = None,
    last_coupon_date: date | None = None,
) -> ql.Schedule:
    """Generate contractual accrual dates with optional coupon anchors."""
    if first_coupon_date is not None and not accrual_start < first_coupon_date <= maturity_date:
        raise ValueError("first_coupon_date must be after accrual start and on or before maturity")
    if last_coupon_date is not None and not accrual_start < last_coupon_date < maturity_date:
        raise ValueError("last_coupon_date must be after accrual start and before maturity")
    if first_coupon_date is not None and last_coupon_date is not None:
        if first_coupon_date > last_coupon_date:
            raise ValueError("first_coupon_date must be on or before last_coupon_date")

    first = ql.Date() if first_coupon_date is None else ql.Date.from_date(first_coupon_date)
    last = ql.Date() if last_coupon_date is None else ql.Date.from_date(last_coupon_date)
    # A non-month-end anchor takes precedence over automatic month-end alignment.
    end_of_month = end_of_month and all(
        ql.Date.isEndOfMonth(anchor) for anchor in (first, last) if anchor != ql.Date()
    )
    rule = ql.DateGeneration.Backward
    if first_coupon_date is not None and last_coupon_date is None:
        rule = ql.DateGeneration.Forward
    start = ql.Date.from_date(accrual_start)
    maturity = ql.Date.from_date(maturity_date)
    tenor = ql.Period(frequency)
    if first_coupon_date == maturity_date:
        return ql.Schedule(
            [start, maturity],
            calendar,
            ql.Unadjusted,
            ql.Unadjusted,
            tenor,
            ql.DateGeneration.Backward,
            end_of_month,
            [False],
        )
    return ql.Schedule(
        start,
        maturity,
        tenor,
        calendar,
        ql.Unadjusted,
        ql.Unadjusted,
        rule,
        end_of_month,
        first,
        last,
    )
