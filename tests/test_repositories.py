"""Repository tests (they replace the original notebook)."""

import datetime as dt

import pytest
from sqlalchemy.exc import IntegrityError

from domain.models import Driver, Race, RaceResult, Track, Tyre, TyreUsage


def make_driver(number: int = 14) -> Driver:
    return Driver(name="Fernando Alonso", nationality="Spain", number=number)


def test_driver_crud(unit_of_work_factory):
    with unit_of_work_factory() as uow:
        driver_id = uow.drivers.add(make_driver()).id
        uow.commit()

    with unit_of_work_factory() as uow:
        driver = uow.drivers.get(driver_id)
        driver.name = "F. Alonso"
        uow.drivers.update(driver)
        uow.commit()

    with unit_of_work_factory() as uow:
        assert [d.name for d in uow.drivers.find()] == ["F. Alonso"]
        uow.drivers.delete(uow.drivers.get(driver_id))
        uow.commit()

    with unit_of_work_factory() as uow:
        assert uow.drivers.get(driver_id) is None


def test_changes_without_commit_are_discarded(unit_of_work_factory):
    with unit_of_work_factory() as uow:
        uow.drivers.add(make_driver())

    with unit_of_work_factory() as uow:
        assert uow.drivers.find() == []


def test_driver_number_is_unique(unit_of_work_factory):
    with unit_of_work_factory() as uow:
        uow.drivers.add(make_driver())
        with pytest.raises(IntegrityError):
            uow.drivers.add(make_driver())


def test_podium_and_tyre_usage(unit_of_work_factory):
    with unit_of_work_factory() as uow:
        track = uow.tracks.add(Track(name="Monaco", country="Monaco", length_km=3.3))
        race = uow.races.add(
            Race(
                grand_prix_name="Monaco GP",
                date=dt.date(2026, 5, 24),
                season=2026,
                track_id=track.id,
            )
        )
        for position in (4, 2, 1, 3):
            driver = uow.drivers.add(make_driver(number=position))
            result = uow.race_results.add(
                RaceResult(
                    final_position=position,
                    points=10,
                    driver_id=driver.id,
                    race_id=race.id,
                )
            )
        tyre = uow.tyres.add(Tyre(compound_name="Soft"))
        uow.race_results.add_tyre_usage(
            TyreUsage(
                result_id=result.id, stint=1, tyre_id=tyre.id, laps=20, usage_number=1
            )
        )
        uow.commit()

        podium = uow.race_results.get_podium(race.id)
        assert [r.final_position for r in podium] == [1, 2, 3]
        assert result.tyre_usages[0].laps == 20


def test_find_filters_and_paginates(unit_of_work_factory):
    with unit_of_work_factory() as uow:
        for number in (1, 2, 3):
            uow.drivers.add(make_driver(number))

        assert len(uow.drivers.find({"name": "alonso"})) == 3
        assert [d.number for d in uow.drivers.find({"number": 2})] == [2]
        assert [d.number for d in uow.drivers.find(page=2, page_size=2)] == [3]
