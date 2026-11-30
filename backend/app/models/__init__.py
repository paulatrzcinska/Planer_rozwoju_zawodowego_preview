"""Modele bazy danych (import wszystkich modeli na potrzeby SQLAlchemy i Alembic)."""

from app.models.rynek import Oferta, OfertaTechnologia
from app.models.slowniki import Certyfikat, CertyfikatTechnologia, Technologia
from app.models.uzytkownik import Profil, ProfilTechnologia, Uzytkownik
from app.models.wyniki import Rekomendacja, SciezkaRozwoju

__all__ = [
    "Certyfikat",
    "CertyfikatTechnologia",
    "Oferta",
    "OfertaTechnologia",
    "Profil",
    "ProfilTechnologia",
    "Rekomendacja",
    "SciezkaRozwoju",
    "Technologia",
    "Uzytkownik",
]
