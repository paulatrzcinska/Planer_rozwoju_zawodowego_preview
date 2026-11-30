"""Pobieranie ofert z portalu No Fluff Jobs (z przerwą między zapytaniami)."""

import json
import logging
import time
import urllib.parse
import urllib.request
from collections.abc import Iterator

from app.scraper.portal import OfertaSurowa
from app.stanowiska import NOFLUFFJOBS_KATEGORIE

PORTAL = "nofluffjobs"
BAZOWY_URL = "https://nofluffjobs.com/api"
NAGLOWKI = {"User-Agent": "Mozilla/5.0 (planer-rozwoju-zawodowego)", "Content-Type": "application/json"}

log = logging.getLogger(__name__)


def _zapytanie(url: str, dane: dict | None = None) -> dict:
    body = json.dumps(dane).encode() if dane is not None else None
    req = urllib.request.Request(url, data=body, headers=NAGLOWKI, method="POST" if body else "GET")
    with urllib.request.urlopen(req, timeout=30) as odpowiedz:
        return json.load(odpowiedz)


def _strona_ofert(kategoria: str, strona: int) -> tuple[list[dict], int]:
    """Zwraca (ogłoszenia z danej strony wyników, liczba wszystkich stron)."""
    url = f"{BAZOWY_URL}/search/posting?page={strona}&salaryCurrency=PLN&salaryPeriod=month&region=pl"
    wynik = _zapytanie(url, {"criteriaSearch": {"category": [kategoria]}, "page": strona})
    ogloszenia = [p for p in wynik.get("postings", []) if p.get("category") == kategoria]
    return ogloszenia, wynik.get("totalPages", 1)


def _rozne_oferty(kategoria: str, limit: int, przerwa_s: float) -> list[dict]:
    """Zbiera do `limit` różnych ofert (ta sama oferta w kilku lokalizacjach liczona raz)."""
    oferty: dict[str, dict] = {}
    strona, liczba_stron = 1, 1
    while len(oferty) < limit and strona <= liczba_stron:
        ogloszenia, liczba_stron = _strona_ofert(kategoria, strona)
        for ogloszenie in ogloszenia:
            if len(oferty) < limit:
                oferty.setdefault(ogloszenie["reference"], ogloszenie)
        strona += 1
        time.sleep(przerwa_s)
    return list(oferty.values())


def _wymagane_technologie(szczegoly: dict) -> list[str]:
    musts = szczegoly.get("requirements", {}).get("musts", [])
    return [m["value"] for m in musts if m.get("value")]


def pobierz_oferty(
    na_stanowisko: int, przerwa_s: float = 1.0, tylko_stanowisko: str | None = None
) -> Iterator[OfertaSurowa]:
    """Zwraca do `na_stanowisko` ofert dla każdej kategorii przypisanej do stanowiska."""
    for kategoria, stanowisko in NOFLUFFJOBS_KATEGORIE.items():
        if tylko_stanowisko and stanowisko != tylko_stanowisko:
            continue
        try:
            lista = _rozne_oferty(kategoria, na_stanowisko, przerwa_s)
        except Exception as e:  # jeden błąd portalu nie przerywa całego pobierania
            log.warning("Nie udało się pobrać listy ofert (%s): %s", kategoria, e)
            continue

        pobrane = 0
        for oferta in lista:
            try:
                szczegoly = _zapytanie(f"{BAZOWY_URL}/posting/{urllib.parse.quote(oferta['url'])}")
            except Exception as e:
                log.warning("Pominięto ofertę %s: %s", oferta.get("id"), e)
                continue
            finally:
                time.sleep(przerwa_s)

            poziomy = oferta.get("seniority") or []
            yield OfertaSurowa(
                portal=PORTAL,
                id_w_portalu=oferta["reference"],  # wspólne dla wszystkich lokalizacji oferty
                stanowisko=stanowisko,
                poziom_doswiadczenia=", ".join(poziomy) or None,
                technologie=_wymagane_technologie(szczegoly),
            )
            pobrane += 1
        log.info("%s: pobrano %d ofert", stanowisko, pobrane)
