"""Integracja z modelem językowym OpenAI (odpowiedź JSON z walidacją i ponowieniami)."""

import json
import logging
import time
from dataclasses import dataclass

from openai import (
    APIConnectionError,
    APITimeoutError,
    InternalServerError,
    OpenAI,
    OpenAIError,
    RateLimitError,
)
from pydantic import BaseModel, ValidationError

from app.config import settings

MAX_PROB = 3
PRZERWA_S = 2.0  # przerwa przed ponowieniem po błędzie przejściowym: 2 s, potem 4 s
MAX_TOKENOW_ODPOWIEDZI = 3000  # limit kosztu pojedynczego zapytania

INSTRUKCJE = """Jesteś doradcą zawodowym dla specjalistów IT. Otrzymujesz profil użytkownika
oraz gotową ścieżkę rozwoju podzieloną na etapy. Technologie i certyfikaty w etapach zostały
wybrane na podstawie analizy ofert pracy — nie zmieniaj ich i nie dodawaj innych.

Napisz po polsku:
- "uzasadnienie": 2–3 zdania, dlaczego ta ścieżka pasuje do profilu i rynku pracy,
- dla każdego etapu "plan_dzialan": 2–4 zdania z konkretnymi działaniami na ten etap
  (czego się uczyć, jaki projekt praktyczny wykonać, kiedy podejść do certyfikatu, jeśli
  jest podany).
Jeśli udział technologii dotyczy ofert innego stanowiska niż stanowisko użytkownika,
jest to krok w stronę preferowanego kierunku rozwoju (zmiana kierunku kariery) — zaznacz to.
Jeśli podano talenty Gallupa, nawiąż do nich w uzasadnieniu lub planach.
Nie podawaj informacji o rynku pracy innych niż udział technologii w ofertach
z przekazanych danych.
Pisz zwykłym tekstem, bez Markdown i HTML."""


class PlanEtapu(BaseModel):
    numer: int
    plan_dzialan: str


class OdpowiedzModelu(BaseModel):
    uzasadnienie: str
    etapy: list[PlanEtapu]


@dataclass
class EtapDlaModelu:
    numer: int
    miesiace: str  # np. "1–4"
    technologia: str
    kategoria: str
    udzial_w_ofertach: float  # u(t) w %
    udzial_dotyczy_stanowiska: str  # oferty, z których policzono u(t)
    certyfikaty: list[str]


@dataclass
class DaneDlaModelu:
    """Wyłącznie dane wymienione w 5.6 — bez e-maila i identyfikatorów."""

    stanowisko: str
    lata_doswiadczenia: int
    preferowany_kierunek: str
    talenty_gallupa: list[str] | None
    etapy: list[EtapDlaModelu]


class BladOdpowiedzi(Exception):
    """Odpowiedź modelu niezgodna z oczekiwanym formatem lub treścią."""


class BladModelu(Exception):
    """Nie udało się uzyskać poprawnej odpowiedzi w limicie prób."""


log = logging.getLogger(__name__)


def zbuduj_zapytanie(dane: DaneDlaModelu) -> str:
    tresc = {
        "profil": {
            "stanowisko": dane.stanowisko,
            "lata_doswiadczenia": dane.lata_doswiadczenia,
            "preferowany_kierunek_rozwoju": dane.preferowany_kierunek,
        },
        "etapy": [
            {
                "numer": e.numer,
                "miesiace": e.miesiace,
                "technologia": e.technologia,
                "kategoria": e.kategoria,
                "udzial_w_ofertach_proc": round(e.udzial_w_ofertach, 1),
                "udzial_w_ofertach_dla_stanowiska": e.udzial_dotyczy_stanowiska,
                "certyfikaty": e.certyfikaty,
            }
            for e in dane.etapy
        ],
    }
    if dane.talenty_gallupa:
        tresc["profil"]["talenty_gallupa"] = dane.talenty_gallupa
    return json.dumps(tresc, ensure_ascii=False)


def sprawdz_odpowiedz(odpowiedz: OdpowiedzModelu | None, dane: DaneDlaModelu) -> OdpowiedzModelu:
    """Walidacja treści ponad zgodność ze schematem JSON."""
    if odpowiedz is None:
        raise BladOdpowiedzi("brak sparsowanej odpowiedzi (odmowa lub ucięta odpowiedź)")
    if not odpowiedz.uzasadnienie.strip():
        raise BladOdpowiedzi("puste uzasadnienie")
    oczekiwane = sorted(e.numer for e in dane.etapy)
    otrzymane = sorted(e.numer for e in odpowiedz.etapy)
    if otrzymane != oczekiwane:
        raise BladOdpowiedzi(f"numery etapów {otrzymane} zamiast {oczekiwane}")
    if any(not e.plan_dzialan.strip() for e in odpowiedz.etapy):
        raise BladOdpowiedzi("pusty plan działań w etapie")
    return odpowiedz


def blad_przejsciowy(e: OpenAIError) -> bool:
    """Czy ponowienie zapytania ma sens? Brak środków, zły klucz czy błędne zapytanie — nie."""
    if isinstance(e, RateLimitError):
        return e.type != "insufficient_quota"  # brak środków na koncie to błąd trwały
    return isinstance(e, (APIConnectionError, APITimeoutError, InternalServerError))


def opisz_sciezke(dane: DaneDlaModelu, klient: OpenAI | None = None) -> OdpowiedzModelu:
    """Jedno wywołanie modelu na generowanie ścieżki, z ponowieniami przy błędzie."""
    # max_retries=0: jedynym miejscem ponowień jest pętla poniżej (limit prób)
    klient = klient or OpenAI(api_key=settings.openai_api_key, max_retries=0, timeout=60)
    zapytanie = zbuduj_zapytanie(dane)
    ostatni_blad: Exception | None = None

    for proba in range(1, MAX_PROB + 1):
        try:
            wynik = klient.responses.parse(
                model=settings.openai_model,
                instructions=INSTRUKCJE,
                input=zapytanie,
                text_format=OdpowiedzModelu,  # wymuszony format JSON (structured outputs)
                max_output_tokens=MAX_TOKENOW_ODPOWIEDZI,
                store=False,
            )
            return sprawdz_odpowiedz(wynik.output_parsed, dane)
        except OpenAIError as e:
            if not blad_przejsciowy(e):
                raise BladModelu(f"Usługa modelu językowego odrzuciła zapytanie: {e}") from e
            ostatni_blad = e
            log.warning("Próba %d/%d nieudana (błąd przejściowy): %s", proba, MAX_PROB, e)
            if proba < MAX_PROB:
                time.sleep(PRZERWA_S * 2 ** (proba - 1))
        except (ValidationError, BladOdpowiedzi) as e:
            ostatni_blad = e  # błędna odpowiedź modelu — ponowienie od razu
            log.warning("Próba %d/%d nieudana (niepoprawna odpowiedź): %s", proba, MAX_PROB, e)

    raise BladModelu(f"Nie udało się wygenerować opisu ścieżki po {MAX_PROB} próbach") from ostatni_blad
