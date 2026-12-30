"""Generators and loads. Energy is in MW and cost in reais per MW."""

from dataclasses import dataclass, field
from enum import StrEnum


class Source(StrEnum):
    HYDRO = "hydro"
    WIND = "wind"
    SOLAR = "solar"
    THERMAL = "thermal"

    @property
    def is_clean(self) -> bool:
        return self is not Source.THERMAL


class OverloadError(ValueError):
    """More energy was requested than is available."""


def _require_positive(value: float, label: str) -> None:
    if not value > 0:  # Also refuses NaN.
        raise ValueError(f"{label} must be greater than zero.")


@dataclass(eq=False)
class Generator:
    name: str
    capacity: float
    output: float = field(default=0, init=False)

    def __post_init__(self) -> None:
        _require_positive(self.capacity, "Capacity")

    @property
    def available(self) -> float:
        return self.capacity - self.output

    def generate(self, energy: float) -> None:
        """Adds `energy` to the current output."""
        _require_positive(energy, "Energy")
        if energy > self.available:
            raise OverloadError(f"{self.name} has only {self.available:g} MW available.")
        self.output += energy

    def shut_down(self) -> None:
        self.output = 0


@dataclass(eq=False)
class PricedGenerator(Generator):
    source: Source
    cost_per_mw: float

    def __post_init__(self) -> None:
        super().__post_init__()
        self.source = Source(self.source)
        if not self.cost_per_mw >= 0:
            raise ValueError("Cost cannot be negative.")

    @property
    def cost(self) -> float:
        return self.output * self.cost_per_mw


@dataclass(eq=False)
class Load:
    name: str
    energy: float
    connected: bool = field(default=True, init=False)

    def __post_init__(self) -> None:
        _require_positive(self.energy, "Energy")

    def connect(self) -> None:
        self.connected = True

    def disconnect(self) -> None:
        self.connected = False
