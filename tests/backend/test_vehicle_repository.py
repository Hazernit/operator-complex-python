from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from pydantic import ValidationError

from backend.vehicles.fixtures import demo_snapshot
from backend.vehicles.memory import InMemoryVehicleRepository
from backend.vehicles.models import Vehicle, VehiclesSnapshot


def test_input_and_returned_objects_cannot_change_storage():
    raw = demo_snapshot().model_dump(mode="json")
    store = InMemoryVehicleRepository(VehiclesSnapshot.model_validate(raw))
    raw["vehicles"][0]["position"]["x_m"] = 42
    raw["vehicles"].clear()
    view = store.snapshot()
    assert view.vehicles[0].position.x_m == 18
    with pytest.raises(ValidationError):
        view.vehicles[0].position.x_m = 42
    with pytest.raises(TypeError):
        view.vehicles[0] = view.vehicles[1]
    with pytest.raises(ValidationError):
        view.sequence += 1
    assert store.snapshot() == view


def test_rejected_update_never_advances_cursor():
    original = demo_snapshot()
    store = InMemoryVehicleRepository(original)
    first = original.vehicles[0]
    with pytest.raises(ValueError):
        store.replace(first.model_copy(update={"id": "unknown"}))
    with pytest.raises(ValidationError):
        store.replace(first.model_copy(update={"speed_mps": -1}))
    assert store.snapshot() == original


def test_parallel_writers_share_one_counter_and_preserve_other_records():
    initial = demo_snapshot()
    store = InMemoryVehicleRepository(initial)
    start = Barrier(3, timeout=5)

    def publish(row):
        start.wait()
        return [store.replace(Vehicle.model_validate(dict(row.model_dump(), label=str(i)))).sequence
                for i in range(25)]

    with ThreadPoolExecutor(max_workers=3) as pool:
        sequences = list(pool.map(publish, initial.vehicles))
    assert sorted(seq for group in sequences for seq in group) == list(range(1, 76))
    assert store.snapshot().sequence == 75
    assert [row.label for row in store.snapshot().vehicles] == ["24", "24", "24"]


def test_readers_never_mix_cursor_and_values_while_source_changes():
    initial = demo_snapshot()
    row = initial.vehicles[1]  # speed_mps starts at zero, like sequence.
    store = InMemoryVehicleRepository(initial)
    phase = Barrier(3, timeout=5)

    def read():
        for i in range(1, 101):
            phase.wait()
            state = store.snapshot()
            assert state.stream_id == initial.stream_id
            assert state.sequence in (i - 1, i)
            assert state.vehicles[1].speed_mps == state.sequence
            phase.wait()

    with ThreadPoolExecutor(max_workers=2) as pool:
        readers = [pool.submit(read) for _ in range(2)]
        for i in range(1, 101):
            phase.wait()
            store.replace(Vehicle.model_validate(dict(row.model_dump(), speed_mps=i)))
            phase.wait()
        for reader in readers:
            reader.result()
    assert store.snapshot().sequence == 100
