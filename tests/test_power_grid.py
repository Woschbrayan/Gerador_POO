import csv
import io
import json
import random
from itertools import combinations
from pathlib import Path

import pytest

from power_grid import GenerationSystem, Generator, GreenGenerationSystem, Load, OverloadError, PricedGenerator, Source
from power_grid.__main__ import main

EXAMPLE = Path(__file__).parent.parent / "example.json"


def green_system(generators, loads):
    system = GreenGenerationSystem()
    for name, capacity, source, cost in generators:
        system.add_generator(PricedGenerator(name, capacity, source, cost))
    for name, energy in loads:
        system.add_load(Load(name, energy))
    return system


def outputs(system):
    return {generator.name: generator.output for generator in system.generators}


def test_a_generator_respects_its_capacity():
    generator = Generator("G1", 100)
    generator.generate(60)
    with pytest.raises(OverloadError, match="only 40 MW"):
        generator.generate(41)
    assert generator.output == 60
    generator.shut_down()
    assert generator.output == 0


@pytest.mark.parametrize(
    "create",
    [
        lambda: Generator("G", 0),
        lambda: Generator("G", float("nan")),
        lambda: Load("L", -1),
        lambda: Generator("G", 10).generate(-1),
        lambda: PricedGenerator("G", 10, "solar", -1),
        lambda: PricedGenerator("G", 10, "coal", 1),
    ],
)
def test_invalid_values_are_refused(create):
    with pytest.raises(ValueError):
        create()


def test_the_basic_system_meets_the_connected_demand():
    system = GenerationSystem()
    small, large = Generator("small", 90), Generator("large", 150)
    system.add_generator(small)
    system.add_generator(large)
    loads = [Load("A", 50), Load("B", 110), Load("C", 80)]
    for load in loads:
        system.add_load(load)

    system.balance()
    assert (small.output, large.output) == (90, 150)

    loads[2].disconnect()
    system.balance()
    assert (small.output, large.output) == (10, 150)


def test_the_basic_system_reports_an_overload():
    system = GenerationSystem()
    system.add_generator(Generator("G1", 90))
    system.add_load(Load("A", 200))
    with pytest.raises(OverloadError, match="Demand is 200 MW and capacity is 90 MW"):
        system.balance()


def test_clean_sources_come_before_cheaper_thermal_ones():
    system = green_system([("coal", 100, "thermal", 1), ("wind", 60, "wind", 9), ("solar", 30, "solar", 5)], [("city", 80)])
    assert outputs(system) == {"coal": 0, "wind": 50, "solar": 30}

    system.add_load(Load("factory", 40))
    assert outputs(system) == {"coal": 30, "wind": 60, "solar": 30}


def test_a_load_waits_for_a_generator():
    system = green_system([], [("city", 50)])
    assert [load.name for load in system.unserved] == ["city"]

    system.add_generator(PricedGenerator("dam", 100, Source.HYDRO, 2))
    assert system.unserved == []
    assert outputs(system) == {"dam": 50}


def test_a_cheaper_clean_generator_takes_over():
    system = green_system([("old", 100, "solar", 8)], [("city", 50)])
    system.add_generator(PricedGenerator("new", 100, "wind", 3))
    assert outputs(system) == {"old": 0, "new": 50}


def test_balancing_again_changes_nothing():
    system = green_system([("dam", 100, "hydro", 2)], [("A", 60), ("B", 70)])
    before = outputs(system), [load.energy for load in system.loads]
    system.balance()
    assert (outputs(system), [load.energy for load in system.loads]) == before


def test_random_systems_serve_as_many_loads_as_any_choice_could():
    generator = random.Random(7)
    for _ in range(200):
        generators = [(f"G{i}", generator.randint(1, 60), generator.choice(list(Source)), generator.randint(0, 9)) for i in range(generator.randint(0, 4))]
        loads = [(f"L{i}", generator.randint(1, 60)) for i in range(generator.randint(0, 6))]
        system = green_system(generators, loads)

        served = len(system.loads) - len(system.unserved)
        sizes = [energy for _, energy in loads]
        possible = max(n for n in range(len(sizes) + 1) if any(sum(choice) <= system.capacity for choice in combinations(sizes, n)))
        assert served == possible
        assert sum(outputs(system).values()) == system.demand
        if any(g.source is Source.THERMAL and g.output for g in system.generators):
            assert all(g.available == 0 for g in system.generators if g.source.is_clean)


def test_totals_and_average_cost_by_source():
    system = green_system([("w1", 10, "wind", 2), ("w2", 30, "wind", 4), ("coal", 50, "thermal", 1), ("spare", 5, "thermal", 9)], [("city", 60)])
    totals = system.totals_by_source()
    assert set(totals) == {Source.WIND, Source.THERMAL}
    assert (totals[Source.WIND].energy, totals[Source.WIND].cost, totals[Source.WIND].average_cost) == (40, 140, 3.5)
    assert totals[Source.THERMAL].average_cost == 1
    assert green_system([], []).totals_by_source() == {}


def test_csv_lists_generators_and_loads():
    system = green_system([("dam", 100, "hydro", 2.5), ("coal", 10, "thermal", 1)], [("city, north", 50), ("plant", 500)])
    file = io.StringIO()
    system.export_csv(file)
    rows = list(csv.DictReader(io.StringIO(file.getvalue())))
    assert [(row["name"], row["status"]) for row in rows] == [("dam", "on"), ("coal", "off"), ("city, north", "served"), ("plant", "unserved")]
    assert (rows[0]["source"], rows[0]["energy_mw"], rows[0]["cost"]) == ("hydro", "50", "125.0")


def test_the_command_reports_and_exports(tmp_path, capsys):
    assert main([str(EXAMPLE)]) == 0
    assert "Unserved loads: Steelworks (400 MW)" in capsys.readouterr().out

    target = tmp_path / "balance.csv"
    assert main([str(EXAMPLE), "--csv", str(target)]) == 0
    assert target.read_text(encoding="utf-8-sig").startswith("kind,name")


@pytest.mark.parametrize("content", ["{", "{}", json.dumps({"generators": [{"name": "G"}], "loads": []})])
def test_the_command_explains_a_bad_file(tmp_path, capsys, content):
    file = tmp_path / "bad.json"
    file.write_text(content)
    assert main([str(file)]) == 1
    assert "Cannot read" in capsys.readouterr().err
