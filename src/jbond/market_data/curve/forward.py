from bisect import bisect_right
from dataclasses import dataclass
from datetime import date, timedelta
from functools import cached_property
from math import exp, isfinite


def year_fraction(start: date, end: date) -> float:
    """ACT/365 Fixed curve time, independent of bond accrual conventions."""
    return (end - start).days / 365


@dataclass(frozen=True)
class ForwardJump:
    """A forward-rate shift effective on a date, optionally lasting one calendar day."""

    date: date
    amount: float
    one_day: bool = False

    def __post_init__(self) -> None:
        if not isfinite(self.amount):
            raise ValueError("Forward jumps must be finite decimal rates.")

    def rate(self, day: date) -> float:
        return self.amount if day >= self.date and (not self.one_day or day == self.date) else 0.0

    def integral(self, start: date, end: date) -> float:
        left = max(start, self.date)
        right = min(end, self.date + timedelta(days=1)) if self.one_day else end
        return self.amount * max(0.0, year_fraction(left, right))


@dataclass(frozen=True)
class ForwardSegment:
    """Polynomial coefficients in increasing powers of (t - start) / segment width."""

    start: date
    end: date
    coefficients: tuple[float, ...]

    @property
    def width(self) -> float:
        return year_fraction(self.start, self.end)

    def rate(self, day: date) -> float:
        x = year_fraction(self.start, day) / self.width
        return sum(coefficient * x**power for power, coefficient in enumerate(self.coefficients))

    def end_slope(self) -> float:
        return sum(power * value for power, value in enumerate(self.coefficients)) / self.width

    def integral(self, day: date) -> float:
        x = year_fraction(self.start, day) / self.width
        return self.width * sum(
            coefficient * x ** (power + 1) / (power + 1)
            for power, coefficient in enumerate(self.coefficients)
        )


@dataclass(frozen=True)
class ForwardCurve:
    base_date: date
    segments: tuple[ForwardSegment, ...]
    jumps: tuple[ForwardJump, ...] = ()

    def __post_init__(self) -> None:
        previous = self.base_date
        for segment in self.segments:
            if segment.start != previous or segment.end <= segment.start:
                raise ValueError("Curve segments must be consecutive and have positive lengths.")
            previous = segment.end
        if not self.segments:
            raise ValueError("A curve requires at least one segment.")

    @cached_property
    def _ends(self) -> tuple[date, ...]:
        return tuple(segment.end for segment in self.segments)

    @cached_property
    def _prefix_integrals(self) -> tuple[float, ...]:
        totals = [0.0]
        for segment in self.segments[:-1]:
            totals.append(totals[-1] + segment.integral(segment.end))
        return tuple(totals)

    def _index(self, day: date) -> int:
        if day < self.base_date:
            raise ValueError(f"{day} is before the curve base date.")
        return min(bisect_right(self._ends, day), len(self.segments) - 1)

    def log_discount(self, day: date) -> float:
        index = self._index(day)
        segment = self.segments[index]
        inside = min(day, segment.end)
        main = self._prefix_integrals[index] + segment.integral(inside)
        if day > segment.end:
            main += segment.rate(segment.end) * year_fraction(segment.end, day)
        adjustment = sum(jump.integral(self.base_date, day) for jump in self.jumps)
        return -(main + adjustment)

    def discount(self, day: date) -> float:
        return exp(self.log_discount(day))

    def zero_rate(self, day: date) -> float:
        """Continuously compounded zero rate."""
        if day == self.base_date:
            return self.forward_rate(day)
        return -self.log_discount(day) / year_fraction(self.base_date, day)

    def forward_rate(self, day: date) -> float:
        segment = self.segments[self._index(day)]
        return segment.rate(min(day, segment.end)) + sum(jump.rate(day) for jump in self.jumps)
