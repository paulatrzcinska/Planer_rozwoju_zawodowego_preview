"""Dane użytkownika: uzytkownik, profil, profil_technologia."""

from datetime import datetime

from sqlalchemy import ARRAY, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Uzytkownik(Base):
    __tablename__ = "uzytkownik"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    haslo_hash: Mapped[str] = mapped_column(String(255))  # hasło nigdy nie jest zapisywane wprost
    data_zgody: Mapped[datetime] = mapped_column(DateTime(timezone=True))  # zgoda RODO

    # Usunięcie konta usuwa kaskadowo profil, a przez niego ścieżki i rekomendacje
    profil: Mapped["Profil | None"] = relationship(
        back_populates="uzytkownik", cascade="all, delete-orphan", passive_deletes=True
    )


class Profil(Base):
    __tablename__ = "profil"

    id: Mapped[int] = mapped_column(primary_key=True)
    uzytkownik_id: Mapped[int] = mapped_column(
        ForeignKey("uzytkownik.id", ondelete="CASCADE"), unique=True  # związek 1–1
    )
    stanowisko: Mapped[str] = mapped_column(String(100))
    lata_doswiadczenia: Mapped[int]
    preferencje: Mapped[str] = mapped_column(String(50))  # preferowany kierunek rozwoju = kategoria technologii
    # Opcjonalnie: wybrane talenty Gallupa (maks. 5, walidacja w schemacie API)
    wynik_gallupa: Mapped[list[str] | None] = mapped_column(ARRAY(String(50)))

    uzytkownik: Mapped[Uzytkownik] = relationship(back_populates="profil")
    technologie: Mapped[list["ProfilTechnologia"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True
    )
    sciezki: Mapped[list["SciezkaRozwoju"]] = relationship(  # noqa: F821
        back_populates="profil", cascade="all, delete-orphan", passive_deletes=True
    )


class ProfilTechnologia(Base):
    __tablename__ = "profil_technologia"

    profil_id: Mapped[int] = mapped_column(
        ForeignKey("profil.id", ondelete="CASCADE"), primary_key=True
    )
    technologia_id: Mapped[int] = mapped_column(
        ForeignKey("technologia.id", ondelete="RESTRICT"), primary_key=True
    )
    poziom: Mapped[str] = mapped_column(String(30))  # np. podstawowy, średniozaawansowany
