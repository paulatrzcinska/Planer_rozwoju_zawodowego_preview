"""Wyniki działania systemu: sciezka_rozwoju, rekomendacja."""

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class SciezkaRozwoju(Base):
    __tablename__ = "sciezka_rozwoju"

    id: Mapped[int] = mapped_column(primary_key=True)
    profil_id: Mapped[int] = mapped_column(ForeignKey("profil.id", ondelete="CASCADE"))
    data_wygenerowania: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    horyzont_miesiecy: Mapped[int]
    opis_planu: Mapped[str] = mapped_column(Text)  # opis wygenerowany przez model językowy

    profil: Mapped["Profil"] = relationship(back_populates="sciezki")  # noqa: F821
    rekomendacje: Mapped[list["Rekomendacja"]] = relationship(
        back_populates="sciezka", cascade="all, delete-orphan", passive_deletes=True
    )


class Rekomendacja(Base):
    __tablename__ = "rekomendacja"
    # Rekomendacja wskazuje albo technologię (temat nauki), albo certyfikat — dokładnie jedno
    __table_args__ = (
        CheckConstraint(
            "num_nonnulls(technologia_id, certyfikat_id) = 1",
            name="rekomendacja_technologia_albo_certyfikat",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    sciezka_id: Mapped[int] = mapped_column(ForeignKey("sciezka_rozwoju.id", ondelete="CASCADE"))
    numer_etapu: Mapped[int]
    technologia_id: Mapped[int | None] = mapped_column(ForeignKey("technologia.id"))
    certyfikat_id: Mapped[int | None] = mapped_column(ForeignKey("certyfikat.id"))

    sciezka: Mapped[SciezkaRozwoju] = relationship(back_populates="rekomendacje")
