# Power Grid

A Python model of a small power grid. It matches generators to loads, uses clean sources first, and shows what it could not supply. It has no dependencies.

This started as a group assignment for an object-oriented programming course at UniBrasil, by João Vitor Soares da Silva, Yan Percegona Weiss, Gustavo Almeida de Freitas and Brayan Wosch. The current version was rewritten later, in English, with the same requirements.

## The problem

Given generators with different sources, capacities and costs, decide how much each one produces:

1. Clean sources come first. Thermal plants run only when there is no alternative.
2. Within each group, the cheapest generators come first.
3. When demand exceeds capacity, some loads are disconnected, keeping as many as possible connected.
4. Every new generator or load rebalances the system.

## Try it

Python 3.11 or newer.

```bash
git clone https://github.com/Woschbrayan/Gerador_POO.git
cd Gerador_POO
python3 -m power_grid example.json
```

```text
Generator       Source            Output        Cost
River dam       hydro         300/300 MW    27000.00
Coast wind      wind          120/120 MW     8400.00
Valley solar    solar           80/80 MW     6800.00
Gas plant       thermal        70/200 MW     4200.00

By source                         Energy     Average
hydro                             300 MW       90.00
wind                              120 MW       70.00
solar                              80 MW       85.00
thermal                            70 MW       60.00

Unserved loads: Steelworks (400 MW)
```

The gas plant is the cheapest and still runs last. Add `--csv balance.csv` to export the result to a spreadsheet.

As a library:

```python
from power_grid import GreenGenerationSystem, Load, PricedGenerator, Source

system = GreenGenerationSystem()
system.add_generator(PricedGenerator("Dam", 100, Source.HYDRO, cost_per_mw=90))
system.add_load(Load("City", 60))
system.totals_by_source()[Source.HYDRO].average_cost  # 90.0
```

## Design

| Class | Role |
|---|---|
| `Generator` | Capacity and current output; refuses to exceed the capacity |
| `PricedGenerator` | A generator with a source and a cost per MW |
| `Load` | Demand that can be connected or disconnected |
| `GenerationSystem` | Balances on request and raises an error on overload |
| `GreenGenerationSystem` | Balances after every change, following the rules above |

Loads are connected from the smallest to the largest, which gives the highest possible number of loads served. A test compares this with every other choice in 200 random systems.

## Tests

```bash
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install --group dev
.venv/bin/pytest --cov=power_grid --cov-branch
```

CI requires 100% line and branch coverage, on Python 3.11 and 3.14.

## Limitations

- It balances one moment in time: there are no schedules, start-up costs or transmission losses.
- Loads have no priority. In the example, the hospital stays connected because it is small, not because it matters more.
