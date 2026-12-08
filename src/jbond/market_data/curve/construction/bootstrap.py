from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date
from math import exp, inf, isfinite, log
from typing import Literal

import QuantLib as ql

from ....cash_flow_generation.cash_flow_generator import CashFlowType
from ....instrument.bond.fixed_rate import FixedRateBond
from ....instrument.bond.treasury_bill import TreasuryBill
from ..forward import ForwardCurve, ForwardJump, ForwardSegment, year_fraction


SegmentType = Literal["constant", "linear", "quadratic", "cubic"]
ConnectMethod = Literal["segmentRatio", "midPoint"]


@dataclass(frozen=True)
class TreasuryQuote:
    identifier: str
    bond: FixedRateBond | TreasuryBill
    settlement: date
    clean_price: float
    segment_type: SegmentType | None = None
    use: bool = True
    linear_slope: float | None = None


@dataclass(frozen=True)
class Repricing:
    identifier: str
    pillar: date
    market_clean_price: float
    model_clean_price: float

    @property
    def error(self) -> float:
        return self.model_clean_price - self.market_clean_price


@dataclass(frozen=True)
class BootstrapResult:
    curve: ForwardCurve
    initial_curve: ForwardCurve
    repricing: tuple[Repricing, ...]


@dataclass(frozen=True)
class _Instrument:
    quote: TreasuryQuote
    pillar: date
    accrued: float
    payments: tuple[tuple[date, float], ...]

    def clean_price(self, curve: ForwardCurve) -> float:
        # Work in log discounts to avoid underflow from dividing two factors.
        settle_log = curve.log_discount(self.quote.settlement)
        dirty = 0.0
        for payment, amount in self.payments:
            discounted_log = log(amount) + curve.log_discount(payment) - settle_log
            if discounted_log > 700:
                return inf
            dirty += exp(discounted_log)
        return dirty - self.accrued


def _instrument(quote: TreasuryQuote, base_date: date) -> _Instrument:
    if not isfinite(quote.clean_price) or quote.clean_price <= 0:
        raise ValueError(f"{quote.identifier}: clean price must be finite and positive.")
    if quote.settlement < base_date:
        raise ValueError(f"{quote.identifier}: settlement must be on or after the curve date.")
    flows = quote.bond.cash_flows(after=quote.settlement)
    if not flows:
        raise ValueError(f"{quote.identifier}: no cash flows after settlement.")
    pillar = max(max(flow.payment_date, flow.accrual_end or flow.payment_date) for flow in flows)
    redemption = sum(flow.amount for flow in flows if flow.kind == CashFlowType.PRINCIPAL)
    if redemption <= 0:
        raise ValueError(f"{quote.identifier}: expected positive redemption for a Treasury.")
    payments = tuple(
        (flow.payment_date, flow.amount * 100 / redemption) for flow in flows if flow.amount > 0
    )
    return _Instrument(quote, pillar, quote.bond.accrued_interest(quote.settlement), payments)


def _solve(residual: Callable[[float], float], guess: float, identifier: str) -> float:
    if abs(residual(guess)) <= 1e-12:
        return guess
    width = 0.02
    for _ in range(32):
        low, high = guess - width, guess + width
        low_error, high_error = residual(low), residual(high)
        if low_error == 0:
            return low
        if high_error == 0:
            return high
        if (low_error < 0 < high_error) or (high_error < 0 < low_error):
            solver = ql.Brent()
            solver.setMaxEvaluations(200)
            # Brent only needs the sign once a PV exceeds the representable range.
            def bounded(value: float) -> float:
                return min(1e100, residual(value))

            return solver.solve(bounded, 1e-12, guess, low, high)
        width *= 2
    raise ValueError(f"{identifier}: could not bracket a forward-rate solution.")


def _fit(
    base_date: date,
    previous: list[ForwardSegment],
    instrument: _Instrument,
    jumps: tuple[ForwardJump, ...],
    coefficients: Callable[[float], tuple[float, ...]],
    guess: float,
) -> ForwardSegment:
    start = previous[-1].end if previous else base_date
    end = instrument.pillar

    def segment(x: float) -> ForwardSegment:
        return ForwardSegment(start, end, coefficients(x))

    def residual(x: float) -> float:
        trial = ForwardCurve(base_date, (*previous, segment(x)), jumps)
        return instrument.clean_price(trial) - instrument.quote.clean_price

    try:
        solution = _solve(residual, guess, instrument.quote.identifier)
    except RuntimeError as error:
        raise ValueError(f"{instrument.quote.identifier}: bootstrap failed: {error}") from error
    if abs(residual(solution)) > 1e-7:
        raise ValueError(f"{instrument.quote.identifier}: bootstrap did not match the clean price.")
    return segment(solution)


def bootstrap_treasury_curve(
    base_date: date,
    quotes: Iterable[TreasuryQuote],
    *,
    segment_type: SegmentType = "constant",
    connect_method: ConnectMethod = "segmentRatio",
    jumps: Iterable[ForwardJump] = (),
) -> BootstrapResult:
    """Build the constant-forward bootstrap and then calibrate the selected shapes."""
    allowed = ("constant", "linear", "quadratic", "cubic")
    if segment_type not in allowed or connect_method not in ("segmentRatio", "midPoint"):
        raise ValueError("Unknown forward segment type or connection method.")
    instruments = sorted(
        (_instrument(quote, base_date) for quote in quotes if quote.use),
        key=lambda instrument: instrument.pillar,
    )
    if not instruments:
        raise ValueError("Supply at least one enabled Treasury quote.")
    if len({instrument.quote.identifier for instrument in instruments}) != len(instruments):
        raise ValueError("Enabled Treasury identifiers must be unique.")
    if len({instrument.pillar for instrument in instruments}) != len(instruments):
        raise ValueError("Enabled Treasuries must have distinct pillar dates.")

    adjustments = tuple(jumps)
    first_pass = []
    guess = 0.04
    for instrument in instruments:
        fitted = _fit(base_date, first_pass, instrument, adjustments, lambda value: (value,), guess)
        first_pass.append(fitted)
        guess = fitted.coefficients[0]

    final = []
    for index, instrument in enumerate(instruments):
        original = first_pass[index]
        kind = instrument.quote.segment_type or segment_type
        slope = instrument.quote.linear_slope
        if kind not in allowed:
            raise ValueError(f"{instrument.quote.identifier}: unknown segment type {kind}.")
        if slope is not None and (kind != "linear" or not isfinite(slope)):
            raise ValueError(f"{instrument.quote.identifier}: a finite fixed slope is valid only for a linear segment.")
        if kind == "constant":
            final.append(original)
            continue

        prior = final[-1] if final else None
        initial = original.coefficients[0]
        # Flat extrapolation of the initial forwards supplies a missing neighbor.
        left = prior.rate(original.start) if prior else initial
        right = initial
        if index + 1 < len(first_pass):
            next_segment = first_pass[index + 1]
            weight = 0.5 if connect_method == "midPoint" else (
                original.width / year_fraction(original.start, next_segment.end)
            )
            right += (next_segment.coefficients[0] - initial) * weight

        if kind == "linear":
            if slope is None:
                coefficients = lambda x: (left, x)
                guess = 2 * (initial - left)
            else:
                coefficients = lambda x: (x, slope * original.width)
                guess = initial - slope * original.width / 2
        elif kind == "quadratic":
            coefficients = lambda x: (left, right - left - x, x)
            guess = 0.0
        else:
            left_slope = (prior.end_slope() if prior else 0.0) * original.width
            coefficients = lambda x: (left, left_slope, right - left - left_slope - x, x)
            guess = 0.0

        final.append(_fit(base_date, final, instrument, adjustments, coefficients, guess))

    curve = ForwardCurve(base_date, tuple(final), adjustments)
    return BootstrapResult(
        curve,
        ForwardCurve(base_date, tuple(first_pass), adjustments),
        tuple(
            Repricing(item.quote.identifier, item.pillar, item.quote.clean_price, item.clean_price(curve))
            for item in instruments
        ),
    )
