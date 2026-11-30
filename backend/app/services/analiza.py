"""Odczyt z bazy danych potrzebnych silnikowi rekomendacji."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Certyfikat, CertyfikatTechnologia, Oferta, OfertaTechnologia
from app.models import Technologia as TechnologiaModel
from app.services.silnik import CertyfikatKandydat, Technologia

OKNO_ANALIZY_DNI = 30  # analizowane są oferty pobrane w ciągu 30 dni przed najnowszym pobraniem
DANE_AKTUALNE_DNI = 7  # starsze dane: ostrzeżenie dla użytkownika z datą danych


@dataclass
class StanDanych:
    data_najnowszych: date | None
    aktualne: bool


def stan_danych(session: Session, dzis: date | None = None) -> StanDanych:
    """Czy dane rynkowe są aktualne? Nieaktualne dane nie blokują generowania."""
    najnowsze = session.scalar(select(func.max(Oferta.data_pobrania)))
    dzis = dzis or date.today()
    aktualne = najnowsze is not None and (dzis - najnowsze).days <= DANE_AKTUALNE_DNI
    return StanDanych(data_najnowszych=najnowsze, aktualne=aktualne)


def _oferty_z_okna(session: Session, stanowisko: str) -> list[tuple[date, set[int]]]:
    """(data pobrania, zbiór wymaganych technologii) dla ofert stanowiska z okna analizy."""
    najnowsze = session.scalar(select(func.max(Oferta.data_pobrania)))
    if najnowsze is None:
        return []
    od = najnowsze - timedelta(days=OKNO_ANALIZY_DNI)

    oferty = session.execute(
        select(Oferta.id, Oferta.data_pobrania).where(Oferta.stanowisko == stanowisko, Oferta.data_pobrania >= od)
    ).all()
    wymagania: dict[int, set[int]] = {oferta_id: set() for oferta_id, _ in oferty}
    wiersze = session.execute(
        select(OfertaTechnologia.oferta_id, OfertaTechnologia.technologia_id).where(
            OfertaTechnologia.oferta_id.in_(wymagania)
        )
    )
    for oferta_id, technologia_id in wiersze:
        wymagania[oferta_id].add(technologia_id)
    return [(data, wymagania[oferta_id]) for oferta_id, data in oferty]  # oferty bez rozpoznanych technologii też liczą się do N


def technologie_ofert(session: Session, stanowisko: str) -> list[set[int]]:
    """Zbiory wymaganych technologii dla ofert danego stanowiska z okna analizy."""
    return [technologie for _, technologie in _oferty_z_okna(session, stanowisko)]


def technologie_ofert_okresow(session: Session, stanowisko: str) -> tuple[list[set[int]], list[set[int]]]:
    """Oferty z ostatniego pobrania i wcześniejsze oferty z okna analizy."""
    ostatnia = session.scalar(select(func.max(Oferta.data_pobrania)))  # ostatnie pobranie (wszystkie stanowiska)
    oferty = _oferty_z_okna(session, stanowisko)
    biezace = [t for data, t in oferty if data == ostatnia]
    poprzednie = [t for data, t in oferty if data < ostatnia]
    return biezace, poprzednie


def slownik_technologii(session: Session) -> dict[int, Technologia]:
    return {
        t.id: Technologia(id=t.id, nazwa=t.nazwa, kategoria=t.kategoria)
        for t in session.scalars(select(TechnologiaModel))
    }


def certyfikaty_technologii(session: Session) -> dict[int, list[CertyfikatKandydat]]:
    """technologia_id -> certyfikaty, które jej dotyczą (z poziomem i liczbą technologii)."""
    powiazania = session.execute(
        select(CertyfikatTechnologia.certyfikat_id, CertyfikatTechnologia.technologia_id)
    ).all()
    liczba_technologii = Counter(c for c, _ in powiazania)
    certyfikaty = {c.id: c for c in session.scalars(select(Certyfikat))}
    wynik: dict[int, list[CertyfikatKandydat]] = defaultdict(list)
    for certyfikat_id, technologia_id in powiazania:
        c = certyfikaty[certyfikat_id]
        wynik[technologia_id].append(CertyfikatKandydat(c.id, c.nazwa, c.poziom, liczba_technologii[c.id]))
    return dict(wynik)
