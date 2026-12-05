from abc import ABC, abstractmethod
from datetime import date

from ..cash_flow_generation.cash_flow_generator import CashFlow


class FixedIncomeInstrument(ABC):
    @abstractmethod
    def cash_flows(self, *, after: date | None = None) -> tuple[CashFlow, ...]:
        """Return cash flows, optionally limited to payment dates after a cutoff."""
