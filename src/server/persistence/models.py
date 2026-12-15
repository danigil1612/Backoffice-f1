"""SQLAlchemy models.

Attribute names are English; the table and column names created by the
original migrations are kept through the first argument of ``mapped_column``.
"""

from __future__ import annotations

import datetime as dt

from sqlalchemy import (
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class LastUpdateMixin:
    """Shared column that stores when a row was last modified."""

    last_update: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class Driver(LastUpdateMixin, Base):
    __tablename__ = "conductor"

    id: Mapped[int] = mapped_column("id_driver", Integer, primary_key=True)
    name: Mapped[str] = mapped_column("nom", String(100))
    nationality: Mapped[str] = mapped_column("nacionalitat", String(60))
    number: Mapped[int] = mapped_column("numero", Integer, unique=True)

    car: Mapped[Car | None] = relationship(
        back_populates="driver", cascade="all, delete-orphan"
    )
    results: Mapped[list[RaceResult]] = relationship(
        back_populates="driver", cascade="all, delete-orphan"
    )


class Car(LastUpdateMixin, Base):
    __tablename__ = "cotxe"

    id: Mapped[int] = mapped_column("id_cotxe", Integer, primary_key=True)
    chassis_code: Mapped[str] = mapped_column("codi_xassis", String(50), unique=True)
    engine_supplier: Mapped[str] = mapped_column("proveidor_de_motors", String(80))
    horsepower: Mapped[int] = mapped_column("potencia_cv", Integer)
    weight_kg: Mapped[float] = mapped_column("pes_kg", Float)
    driver_id: Mapped[int] = mapped_column(
        "id_driver", ForeignKey("conductor.id_driver", ondelete="CASCADE"), unique=True
    )

    driver: Mapped[Driver] = relationship(back_populates="car")


class Track(LastUpdateMixin, Base):
    __tablename__ = "pista"

    id: Mapped[int] = mapped_column("id_track", Integer, primary_key=True)
    name: Mapped[str] = mapped_column("nom", String(100))
    country: Mapped[str] = mapped_column("pais", String(80))
    length_km: Mapped[float] = mapped_column("longitud_km", Float)

    races: Mapped[list[Race]] = relationship(
        back_populates="track", cascade="all, delete-orphan"
    )


class Race(LastUpdateMixin, Base):
    __tablename__ = "cursa"

    id: Mapped[int] = mapped_column("id_race", Integer, primary_key=True)
    grand_prix_name: Mapped[str] = mapped_column("nom_del_gran_premi", String(120))
    date: Mapped[dt.date] = mapped_column("data", Date)
    season: Mapped[int] = mapped_column("temporada", Integer, index=True)
    track_id: Mapped[int] = mapped_column(
        "id_track", ForeignKey("pista.id_track", ondelete="RESTRICT")
    )

    track: Mapped[Track] = relationship(back_populates="races")
    results: Mapped[list[RaceResult]] = relationship(
        back_populates="race", cascade="all, delete-orphan"
    )


class Tyre(LastUpdateMixin, Base):
    __tablename__ = "pneumatic"

    id: Mapped[int] = mapped_column("id_tyre", Integer, primary_key=True)
    compound_name: Mapped[str] = mapped_column("nom_compost", String(50), unique=True)
    description: Mapped[str | None] = mapped_column("descripcio", Text)

    usages: Mapped[list[TyreUsage]] = relationship(back_populates="tyre")


class RaceResult(LastUpdateMixin, Base):
    __tablename__ = "resultat_cursa"
    __table_args__ = (
        UniqueConstraint("id_driver", "id_race", name="uq_resultat_conductor_cursa"),
    )

    id: Mapped[int] = mapped_column("id_result", Integer, primary_key=True)
    final_position: Mapped[int] = mapped_column("posicio_final", Integer)
    points: Mapped[float] = mapped_column("punts", Float)
    total_time: Mapped[str | None] = mapped_column("temps_total", String(40))
    driver_id: Mapped[int] = mapped_column(
        "id_driver", ForeignKey("conductor.id_driver", ondelete="CASCADE"), index=True
    )
    race_id: Mapped[int] = mapped_column(
        "id_race", ForeignKey("cursa.id_race", ondelete="CASCADE"), index=True
    )

    driver: Mapped[Driver] = relationship(back_populates="results")
    race: Mapped[Race] = relationship(back_populates="results")
    tyre_usages: Mapped[list[TyreUsage]] = relationship(
        back_populates="result", cascade="all, delete-orphan"
    )


class TyreUsage(LastUpdateMixin, Base):
    __tablename__ = "resultat_pneumatic"

    result_id: Mapped[int] = mapped_column(
        "id_result",
        ForeignKey("resultat_cursa.id_result", ondelete="CASCADE"),
        primary_key=True,
    )
    stint: Mapped[int] = mapped_column("periode", Integer, primary_key=True)
    tyre_id: Mapped[int] = mapped_column(
        "id_tyre", ForeignKey("pneumatic.id_tyre", ondelete="RESTRICT")
    )
    laps: Mapped[int] = mapped_column("nombre_de_voltes", Integer)
    usage_number: Mapped[int] = mapped_column("numero_us", Integer)

    result: Mapped[RaceResult] = relationship(back_populates="tyre_usages")
    tyre: Mapped[Tyre] = relationship(back_populates="usages")
