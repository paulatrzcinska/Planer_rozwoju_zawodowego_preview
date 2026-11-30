"""Dane rynkowe: oferta, oferta_technologia."""

from datetime import date

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Oferta(Base):
    __tablename__ = "oferta"
    # Ta sama oferta nie może zostać zapisana dwukrotnie
    __table_args__ = (UniqueConstraint("portal", "id_w_portalu"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    portal: Mapped[str] = mapped_column(String(50))
    id_w_portalu: Mapped[str] = mapped_column(String(200))
    stanowisko: Mapped[str] = mapped_column(String(200))
    poziom_doswiadczenia: Mapped[str | None] = mapped_column(String(50))
    data_pobrania: Mapped[date]


class OfertaTechnologia(Base):
    __tablename__ = "oferta_technologia"

    oferta_id: Mapped[int] = mapped_column(
        ForeignKey("oferta.id", ondelete="CASCADE"), primary_key=True
    )
    technologia_id: Mapped[int] = mapped_column(
        ForeignKey("technologia.id", ondelete="CASCADE"), primary_key=True
    )
