"""Balances a system described in a JSON file: python -m power_grid example.json"""

import argparse
import json
import sys
from pathlib import Path

from .models import Load, PricedGenerator
from .systems import GreenGenerationSystem


def load_system(path: Path) -> GreenGenerationSystem:
    data = json.loads(path.read_text(encoding="utf-8"))
    system = GreenGenerationSystem()
    for generator in data["generators"]:
        system.add_generator(PricedGenerator(**generator))
    for load in data["loads"]:
        system.add_load(Load(**load))
    return system


def report(system: GreenGenerationSystem) -> str:
    lines = [f"{'Generator':<16}{'Source':<10}{'Output':>14}{'Cost':>12}"]
    for generator in system.generators:
        output = f"{generator.output:g}/{generator.capacity:g} MW"
        lines.append(f"{generator.name:<16}{generator.source:<10}{output:>14}{generator.cost:>12.2f}")
    lines += ["", f"{'By source':<16}{'':<10}{'Energy':>14}{'Average':>12}"]
    for source, total in system.totals_by_source().items():
        lines.append(f"{source:<26}{f'{total.energy:g} MW':>14}{total.average_cost:>12.2f}")
    unserved = ", ".join(f"{load.name} ({load.energy:g} MW)" for load in system.unserved)
    return "\n".join([*lines, "", f"Unserved loads: {unserved or 'none'}"])


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="power_grid", description="Balance generators and loads, clean sources first.")
    parser.add_argument("file", type=Path, help="JSON file with the generators and loads")
    parser.add_argument("--csv", type=Path, metavar="FILE", help="also write the balance to a CSV file")
    options = parser.parse_args(arguments)

    try:
        system = load_system(options.file)
    except (OSError, ValueError, TypeError, KeyError) as error:
        print(f"Cannot read {options.file}: {error}", file=sys.stderr)
        return 1

    print(report(system))
    if options.csv:
        # The byte order mark lets Excel recognize UTF-8.
        with options.csv.open("w", encoding="utf-8-sig", newline="") as file:
            system.export_csv(file)
    return 0


if __name__ == "__main__":
    sys.exit(main())
