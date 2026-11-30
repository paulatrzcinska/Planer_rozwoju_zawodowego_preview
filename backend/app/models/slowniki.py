"""Słowniki utrzymywane ręcznie: technologia, certyfikat, certyfikat_technologia."""

from sqlalchemy import ARRAY, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Technologia(Base):
    __tablename__ = "technologia"

    id: Mapped[int] = mapped_column(primary_key=True)
    nazwa: Mapped[str] = mapped_column(String(100), unique=True)  # nazwa znormalizowana
    kategoria: Mapped[str] = mapped_column(String(50))  # np. frontend, backend, chmura, AI
    # Warianty zapisu spotykane w ofertach, np. ["JS", "JavaScript"] — do rozpoznawania technologii
    warianty_zapisu: Mapped[list[str]] = mapped_column(ARRAY(String(100)), default=list)


class Certyfikat(Base):
    __tablename__ = "certyfikat"

    id: Mapped[int] = mapped_column(primary_key=True)
    nazwa: Mapped[str] = mapped_column(String(200))
    wystawca: Mapped[str] = mapped_column(String(100))
    poziom: Mapped[str] = mapped_column(String(50))
    link: Mapped[str] = mapped_column(String(500))  # oficjalna strona certyfikatu


class CertyfikatTechnologia(Base):
    __tablename__ = "certyfikat_technologia"

    certyfikat_id: Mapped[int] = mapped_column(
        ForeignKey("certyfikat.id", ondelete="CASCADE"), primary_key=True
    )
    technologia_id: Mapped[int] = mapped_column(
        ForeignKey("technologia.id", ondelete="CASCADE"), primary_key=True
    )
