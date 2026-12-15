import pytest

from domain.entities import Driver, Race, Track, Tyre
from domain.errors import ConflictError, NotFoundError, ValidationError
from server.services import CrudService, RaceResultService


@pytest.fixture
def drivers(unit_of_work_factory):
    return CrudService(unit_of_work_factory, Driver, "drivers")


def driver_payload(number: int = 14) -> dict:
    data = {"name": "Fernando Alonso", "nationality": "Spain", "number": number}
    return {"data": data}


def test_create_returns_a_domain_entity(drivers):
    driver = drivers.create(driver_payload())
    assert type(driver) is Driver
    assert drivers.get({"id": driver.id}) == driver


def test_update_changes_only_the_received_fields(drivers):
    driver = drivers.create(driver_payload())
    updated = drivers.update({"id": driver.id, "data": {"number": 41}})
    assert (updated.name, updated.number) == ("Fernando Alonso", 41)


def test_delete(drivers):
    driver = drivers.create(driver_payload())
    drivers.delete({"id": driver.id})
    with pytest.raises(NotFoundError):
        drivers.get({"id": driver.id})


def test_find_filters_and_pages(drivers):
    for number in (1, 2, 3):
        drivers.create(driver_payload(number))
    assert len(drivers.find({"filters": {"name": "alonso"}})) == 3
    assert [d.number for d in drivers.find({"page": 2, "page_size": 2})] == [3]
    with pytest.raises(ValidationError):
        drivers.find({"page_size": 1000})


def test_duplicated_number_is_a_conflict(drivers):
    drivers.create(driver_payload())
    with pytest.raises(ConflictError):
        drivers.create(driver_payload())


def test_podium_and_tyre_usages(unit_of_work_factory, drivers):
    track = CrudService(unit_of_work_factory, Track, "tracks").create(
        {"data": {"name": "Monaco", "country": "Monaco", "length_km": 3.3}}
    )
    race_data = {
        "grand_prix_name": "Monaco GP",
        "date": "2026-05-24",
        "season": 2026,
        "track_id": track.id,
    }
    race = CrudService(unit_of_work_factory, Race, "races").create({"data": race_data})
    tyre = CrudService(unit_of_work_factory, Tyre, "tyres").create(
        {"data": {"compound_name": "Soft"}}
    )
    results = RaceResultService(unit_of_work_factory)
    for position in (4, 2, 1, 3):
        result_data = {
            "final_position": position,
            "points": 10,
            "driver_id": drivers.create(driver_payload(position)).id,
            "race_id": race.id,
        }
        result = results.create({"data": result_data})

    podium = results.get_podium({"race_id": race.id})
    assert [r.final_position for r in podium] == [1, 2, 3]

    usage = {
        "result_id": result.id,
        "stint": 1,
        "tyre_id": tyre.id,
        "laps": 20,
        "usage_number": 1,
    }
    created = results.add_tyre_usage({"data": usage})
    assert results.list_tyre_usages({"id": result.id}) == [created]
    with pytest.raises(ConflictError):
        results.add_tyre_usage({"data": usage})
