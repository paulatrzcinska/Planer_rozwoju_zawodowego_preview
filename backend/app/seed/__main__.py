"""Ładowanie danych początkowych (słownik technologii, certyfikaty). Uruchamianie: python -m app.seed"""

import json
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import Certyfikat, CertyfikatTechnologia, Technologia

DATA_DIR = Path(__file__).parent / "data"
POZIOMY = {"podstawowy", "średniozaawansowany", "zaawansowany"}


def wczytaj(nazwa_pliku: str) -> dict:
    return json.loads((DATA_DIR / nazwa_pliku).read_text(encoding="utf-8"))


def sprawdz_spojnosc(technologie: dict, certyfikaty: dict) -> None:
    """Zatrzymuje ładowanie, jeśli dane w plikach JSON są niespójne."""
    bledy: list[str] = []
    kategorie = set(technologie["kategorie"])
    nazwy: set[str] = set()
    zapisy: dict[str, str] = {}  # każdy zapis (nazwa lub wariant) -> technologia

    for t in technologie["technologie"]:
        if t["kategoria"] not in kategorie:
            bledy.append(f"{t['nazwa']}: nieznana kategoria '{t['kategoria']}'")
        if t["nazwa"] in nazwy:
            bledy.append(f"{t['nazwa']}: zduplikowana nazwa")
        nazwy.add(t["nazwa"])
        for zapis in [t["nazwa"], *t["warianty"]]:
            klucz = zapis.casefold()
            if klucz in zapisy and zapisy[klucz] != t["nazwa"]:
                bledy.append(f"zapis '{zapis}' pasuje do dwóch technologii: {zapisy[klucz]}, {t['nazwa']}")
            zapisy[klucz] = t["nazwa"]

    for c in certyfikaty["certyfikaty"]:
        if c["poziom"] not in POZIOMY:
            bledy.append(f"{c['nazwa']}: nieznany poziom '{c['poziom']}'")
        for nazwa in c["technologie"]:
            if nazwa not in nazwy:
                bledy.append(f"{c['nazwa']}: technologii '{nazwa}' nie ma w słowniku")

    if bledy:
        raise SystemExit("Niespójne dane początkowe:\n- " + "\n- ".join(bledy))


def zaladuj_technologie(session: Session, dane: dict) -> dict[str, Technologia]:
    istniejace = {t.nazwa: t for t in session.scalars(select(Technologia))}
    for t in dane["technologie"]:
        obiekt = istniejace.get(t["nazwa"]) or Technologia(nazwa=t["nazwa"])
        obiekt.kategoria = t["kategoria"]
        obiekt.warianty_zapisu = t["warianty"]
        session.add(obiekt)
        istniejace[t["nazwa"]] = obiekt
    session.flush()  # nadaje identyfikatory nowym technologiom
    return istniejace


def zaladuj_certyfikaty(session: Session, dane: dict, technologie: dict[str, Technologia]) -> None:
    istniejace = {c.nazwa: c for c in session.scalars(select(Certyfikat))}
    for c in dane["certyfikaty"]:
        obiekt = istniejace.get(c["nazwa"]) or Certyfikat(nazwa=c["nazwa"])
        obiekt.wystawca = c["wystawca"]
        obiekt.poziom = c["poziom"]
        obiekt.link = c["link"]
        session.add(obiekt)
        session.flush()
        # Powiązania certyfikat–technologia odtwarzane od nowa na podstawie pliku
        session.execute(delete(CertyfikatTechnologia).where(CertyfikatTechnologia.certyfikat_id == obiekt.id))
        for nazwa in c["technologie"]:
            session.add(CertyfikatTechnologia(certyfikat_id=obiekt.id, technologia_id=technologie[nazwa].id))


def main() -> None:
    technologie = wczytaj("technologie.json")
    certyfikaty = wczytaj("certyfikaty.json")
    sprawdz_spojnosc(technologie, certyfikaty)

    with SessionLocal() as session, session.begin():
        slownik = zaladuj_technologie(session, technologie)
        zaladuj_certyfikaty(session, certyfikaty, slownik)

    print(
        f"Załadowano {len(technologie['technologie'])} technologii "
        f"i {len(certyfikaty['certyfikaty'])} certyfikatów."
    )


if __name__ == "__main__":
    main()
