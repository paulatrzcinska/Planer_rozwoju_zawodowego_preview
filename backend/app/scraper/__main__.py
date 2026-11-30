"""Scraper ofert pracy. Uruchamianie: python -m app.scraper [--na-stanowisko N] [--stanowisko "Nazwa"]"""

import argparse
import csv
import logging
from collections import Counter
from datetime import date
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal
from app.models import Oferta, OfertaTechnologia
from app.scraper import nofluffjobs
from app.scraper.portal import OfertaSurowa
from app.stanowiska import STANOWISKA
from app.services.rozpoznawanie import Rozpoznawacz

PLIK_NIEROZPOZNANYCH = Path(__file__).resolve().parents[2] / "dane_scrapera" / "nierozpoznane_technologie.csv"

log = logging.getLogger("scraper")


def zapisz_oferte(session: Session, surowa: OfertaSurowa, technologie_ids: set[int]) -> None:
    """Dodaje nową ofertę albo odświeża istniejącą (data_pobrania nie jest nadpisywana)."""
    oferta = session.scalar(
        select(Oferta).where(Oferta.portal == surowa.portal, Oferta.id_w_portalu == surowa.id_w_portalu)
    )
    if oferta is None:
        oferta = Oferta(portal=surowa.portal, id_w_portalu=surowa.id_w_portalu, data_pobrania=date.today())
        session.add(oferta)
    oferta.stanowisko = surowa.stanowisko
    oferta.poziom_doswiadczenia = surowa.poziom_doswiadczenia
    session.flush()

    session.execute(delete(OfertaTechnologia).where(OfertaTechnologia.oferta_id == oferta.id))
    session.add_all(OfertaTechnologia(oferta_id=oferta.id, technologia_id=t) for t in technologie_ids)


def zapisz_nierozpoznane(nowe: Counter[str], rozpoznawacz: Rozpoznawacz) -> None:
    """Dopisuje nierozpoznane nazwy technologii do pliku CSV."""
    licznik: Counter[str] = Counter()
    ostatnio: dict[str, str] = {}
    if PLIK_NIEROZPOZNANYCH.exists():
        with PLIK_NIEROZPOZNANYCH.open(encoding="utf-8", newline="") as f:
            for wiersz in csv.DictReader(f):
                licznik[wiersz["nazwa"]] += int(wiersz["liczba_wystapien"])
                ostatnio[wiersz["nazwa"]] = wiersz["ostatnio_widziana"]
    licznik.update(nowe)
    for nazwa in list(licznik):
        if not rozpoznawacz.rozpoznaj([nazwa])[1]:  # nazwa jest już w słowniku
            del licznik[nazwa]
    for nazwa in nowe:
        ostatnio[nazwa] = date.today().isoformat()

    PLIK_NIEROZPOZNANYCH.parent.mkdir(exist_ok=True)
    with PLIK_NIEROZPOZNANYCH.open("w", encoding="utf-8", newline="") as f:
        zapis = csv.writer(f)
        zapis.writerow(["nazwa", "liczba_wystapien", "ostatnio_widziana"])
        for nazwa, liczba in licznik.most_common():  # od najczęstszych
            zapis.writerow([nazwa, liczba, ostatnio[nazwa]])


def main() -> None:
    parser = argparse.ArgumentParser(description="Pobieranie ofert pracy z portali IT")
    parser.add_argument("--na-stanowisko", type=int, default=settings.scraper_ofert_na_stanowisko)
    parser.add_argument("--stanowisko", choices=STANOWISKA, help="pobierz oferty tylko dla jednego stanowiska")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    nierozpoznane: Counter[str] = Counter()
    liczba_ofert = 0
    liczba_rozpoznanych = 0  # wystąpienia nazw rozpoznanych w słowniku
    with SessionLocal() as session:
        rozpoznawacz = Rozpoznawacz.z_bazy(session)
        for surowa in nofluffjobs.pobierz_oferty(args.na_stanowisko, tylko_stanowisko=args.stanowisko):
            ids, nieznane = rozpoznawacz.rozpoznaj(surowa.technologie)
            nierozpoznane.update(nieznane)
            liczba_rozpoznanych += len(surowa.technologie) - len(nieznane)
            zapisz_oferte(session, surowa, ids)
            session.commit()  # zapis po każdej ofercie: przerwanie nie traci pobranych danych
            liczba_ofert += 1

    zapisz_nierozpoznane(nierozpoznane, rozpoznawacz)
    wszystkie = liczba_rozpoznanych + sum(nierozpoznane.values())
    pokrycie = 100 * liczba_rozpoznanych / wszystkie if wszystkie else 0
    log.info(
        "Zapisano %d ofert. Pokrycie słownika: %.0f%% wymaganych technologii rozpoznanych; "
        "nierozpoznane nazwy: %d różnych (plik: %s)",
        liczba_ofert, pokrycie, len(nierozpoznane), PLIK_NIEROZPOZNANYCH,
    )


if __name__ == "__main__":
    main()
