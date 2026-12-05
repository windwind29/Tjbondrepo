from datetime import date

import QuantLib as ql

from ...cash_flow_generation.cash_flow_generator import CashFlow, extract_bond_cash_flows
from ..fixed_income_instrument import FixedIncomeInstrument


class Bond(FixedIncomeInstrument):
    def __init__(
        self,
        instrument: ql.Bond,
        day_count: ql.DayCounter,
        frequency: int,
        *,
        pricing_instrument: ql.Bond | None = None,
    ) -> None:
        self._instrument = instrument
        self._pricing_instrument = instrument if pricing_instrument is None else pricing_instrument
        self._day_count = day_count
        self._frequency = frequency

    def cash_flows(self, *, after: date | None = None) -> tuple[CashFlow, ...]:
        return extract_bond_cash_flows(self._instrument.cashflows(), after=after)

    def settlement_date(self, trade_date: date) -> date:
        """Advance a trade date by the bond's business-day settlement lag."""
        trade = ql.Date.from_date(trade_date)
        if not self._instrument.calendar().isBusinessDay(trade):
            raise ValueError("trade_date must be a business day on the bond calendar")
        return self._instrument.settlementDate(trade).to_date()

    def accrued_interest(self, settlement: date) -> float:
        """Return accrued interest per 100 of par at settlement."""
        return ql.BondFunctions.accruedAmount(
            self._pricing_instrument, self._pricing_settlement(settlement)
        )

    def _pricing_settlement(self, settlement: date) -> ql.Date:
        day = ql.Date.from_date(settlement)
        if day < self._pricing_instrument.issueDate() or not ql.BondFunctions.isTradable(
            self._pricing_instrument, day
        ):
            raise ValueError("settlement must be on or after issue and before final payment")
        return day
