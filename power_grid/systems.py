"""Systems that match the output of generators to the demand of loads."""

import csv
from collections.abc import Iterable
from dataclasses import dataclass
from typing import TextIO

from .models import Generator, Load, OverloadError, PricedGenerator, Source


def _dispatch(generators: Iterable[Generator], demand: float) -> None:
    """Uses each generator to its limit, in the given order, until the demand is met."""
    for generator in generators:
        generator.shut_down()
        if energy := min(generator.capacity, demand):
            generator.generate(energy)
            demand -= energy


class GenerationSystem:
    """Balances on request, and refuses a demand it cannot meet."""

    def __init__(self) -> None:
        self.generators: list[Generator] = []
        self.loads: list[Load] = []

    @property
    def capacity(self) -> float:
        return sum(generator.capacity for generator in self.generators)

    @property
    def demand(self) -> float:
        return sum(load.energy for load in self.loads if load.connected)

    def add_generator(self, generator: Generator) -> None:
        self.generators.append(generator)

    def add_load(self, load: Load) -> None:
        self.loads.append(load)

    def balance(self) -> None:
        """Meets the demand with the largest generators first."""
        if self.demand > self.capacity:
            raise OverloadError(f"Demand is {self.demand:g} MW and capacity is {self.capacity:g} MW.")
        _dispatch(sorted(self.generators, key=lambda generator: -generator.capacity), self.demand)


@dataclass(frozen=True)
class SourceTotal:
    energy: float
    cost: float

    @property
    def average_cost(self) -> float:
        return self.cost / self.energy if self.energy else 0


class GreenGenerationSystem(GenerationSystem):
    """Balances after every change, preferring clean sources and then lower costs."""

    generators: list[PricedGenerator]

    @property
    def unserved(self) -> list[Load]:
        """Loads that the current capacity cannot supply."""
        return [load for load in self.loads if not load.connected]

    def add_generator(self, generator: PricedGenerator) -> None:
        super().add_generator(generator)
        self.balance()

    def add_load(self, load: Load) -> None:
        super().add_load(load)
        self.balance()

    def balance(self) -> None:
        # Connecting the smallest loads first supplies as many of them as possible.
        remaining = self.capacity
        for load in sorted(self.loads, key=lambda load: load.energy):
            if load.energy <= remaining:
                load.connect()
                remaining -= load.energy
            else:
                load.disconnect()

        merit = sorted(self.generators, key=lambda generator: (not generator.source.is_clean, generator.cost_per_mw))
        _dispatch(merit, self.demand)

    def totals_by_source(self) -> dict[Source, SourceTotal]:
        """Energy and cost of each source in use."""
        totals: dict[Source, SourceTotal] = {}
        for generator in self.generators:
            if generator.output:
                total = totals.get(generator.source, SourceTotal(0, 0))
                totals[generator.source] = SourceTotal(total.energy + generator.output, total.cost + generator.cost)
        return totals

    def export_csv(self, file: TextIO) -> None:
        """Writes the balance: one row per generator, then one per load."""
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["kind", "name", "source", "energy_mw", "capacity_mw", "cost", "status"])
        for generator in self.generators:
            status = "on" if generator.output else "off"
            writer.writerow(["generator", generator.name, generator.source, generator.output, generator.capacity, round(generator.cost, 2), status])
        for load in self.loads:
            writer.writerow(["load", load.name, "", load.energy, "", "", "served" if load.connected else "unserved"])
