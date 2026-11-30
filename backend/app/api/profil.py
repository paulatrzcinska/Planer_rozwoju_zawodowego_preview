"""Profil pracownika i słowniki potrzebne do formularza profilu."""

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.zaleznosci import SesjaDB, Zalogowany
from app.models import Profil, ProfilTechnologia, Technologia
from app.schemas import (
    POZIOMY_ZNAJOMOSCI,
    ProfilIn,
    ProfilOut,
    Slowniki,
    TechnologiaOut,
    TechnologiaProfiluOut,
)
from app.services.silnik import PROG_LUKI
from app.stanowiska import STANOWISKA

router = APIRouter(tags=["profil"])


def _kategorie(session: SesjaDB) -> list[str]:
    return sorted(session.scalars(select(Technologia.kategoria).distinct()))


@router.get("/slowniki")
def slowniki(session: SesjaDB) -> Slowniki:
    """Listy wyboru formularza: stanowiska, kierunki rozwoju, poziomy i technologie (podpowiedzi)."""
    technologie = session.scalars(select(Technologia).order_by(Technologia.nazwa))
    return Slowniki(
        stanowiska=STANOWISKA,
        kategorie=_kategorie(session),
        poziomy=POZIOMY_ZNAJOMOSCI,
        technologie=[TechnologiaOut(id=t.id, nazwa=t.nazwa, kategoria=t.kategoria) for t in technologie],
        prog_luki=PROG_LUKI,
    )


def _profil_out(session: SesjaDB, profil: Profil) -> ProfilOut:
    technologie = {t.id: t for t in session.scalars(select(Technologia))}
    return ProfilOut(
        stanowisko=profil.stanowisko,
        lata_doswiadczenia=profil.lata_doswiadczenia,
        preferencje=profil.preferencje,
        wynik_gallupa=profil.wynik_gallupa,
        technologie=[
            TechnologiaProfiluOut(
                technologia_id=pt.technologia_id,
                poziom=pt.poziom,
                nazwa=technologie[pt.technologia_id].nazwa,
                kategoria=technologie[pt.technologia_id].kategoria,
            )
            for pt in profil.technologie
        ],
    )


@router.get("/profil")
def pobierz_profil(uzytkownik: Zalogowany, session: SesjaDB) -> ProfilOut:
    if uzytkownik.profil is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profil nie został jeszcze utworzony")
    return _profil_out(session, uzytkownik.profil)


@router.put("/profil")
def zapisz_profil(dane: ProfilIn, uzytkownik: Zalogowany, session: SesjaDB) -> ProfilOut:
    """Utworzenie lub edycja profilu — wartości muszą pochodzić ze słowników."""
    bledy = []
    if dane.stanowisko not in STANOWISKA:
        bledy.append(f"nieznane stanowisko: {dane.stanowisko}")
    if dane.preferencje not in _kategorie(session):
        bledy.append(f"nieznany kierunek rozwoju: {dane.preferencje}")
    ids = [t.technologia_id for t in dane.technologie]
    if len(ids) != len(set(ids)):
        bledy.append("technologia podana więcej niż raz")
    istniejace = set(session.scalars(select(Technologia.id).where(Technologia.id.in_(ids))))
    if missing := set(ids) - istniejace:
        bledy.append(f"nieznane technologie: {sorted(missing)}")
    if any(t.poziom not in POZIOMY_ZNAJOMOSCI for t in dane.technologie):
        bledy.append(f"poziom musi być jednym z: {', '.join(POZIOMY_ZNAJOMOSCI)}")
    if bledy:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, bledy)

    profil = uzytkownik.profil or Profil(uzytkownik=uzytkownik)
    profil.stanowisko = dane.stanowisko
    profil.lata_doswiadczenia = dane.lata_doswiadczenia
    profil.preferencje = dane.preferencje
    profil.wynik_gallupa = dane.wynik_gallupa or None
    profil.technologie = [
        ProfilTechnologia(technologia_id=t.technologia_id, poziom=t.poziom) for t in dane.technologie
    ]
    session.add(profil)
    session.commit()
    return _profil_out(session, profil)
