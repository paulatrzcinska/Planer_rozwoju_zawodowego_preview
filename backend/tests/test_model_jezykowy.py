"""Testy integracji z modelem językowym bez wywoływania API (atrapa klienta OpenAI)."""

import json
from types import SimpleNamespace

import httpx2
import pytest
from openai import APIConnectionError, RateLimitError

from app.services import model_jezykowy
from app.services.model_jezykowy import (
    MAX_PROB,
    BladModelu,
    DaneDlaModelu,
    EtapDlaModelu,
    OdpowiedzModelu,
    PlanEtapu,
    opisz_sciezke,
    zbuduj_zapytanie,
)

DANE = DaneDlaModelu(
    stanowisko="Backend Developer",
    lata_doswiadczenia=3,
    preferowany_kierunek="chmura",
    talenty_gallupa=["Strateg"],
    etapy=[
        EtapDlaModelu(1, "1–6", "AWS", "chmura", 27.5, "Backend Developer", ["AWS Certified Cloud Practitioner (podstawowy)"]),
        EtapDlaModelu(2, "7–12", "Docker", "DevOps", 20.0, "Backend Developer", []),
    ],
)
POPRAWNA = OdpowiedzModelu(
    uzasadnienie="Ścieżka wzmacnia kompetencje chmurowe.",
    etapy=[PlanEtapu(numer=1, plan_dzialan="Nauka AWS."), PlanEtapu(numer=2, plan_dzialan="Nauka Dockera.")],
)


class AtrapaKlienta:
    """Zwraca kolejno podane odpowiedzi (lub zgłasza podane wyjątki) i liczy wywołania."""

    def __init__(self, *odpowiedzi):
        self.odpowiedzi = list(odpowiedzi)
        self.wywolania = []
        self.responses = SimpleNamespace(parse=self._parse)

    def _parse(self, **kwargs):
        self.wywolania.append(kwargs)
        o = self.odpowiedzi.pop(0)
        if isinstance(o, Exception):
            raise o
        return SimpleNamespace(output_parsed=o)


def test_zapytanie_nie_zawiera_danych_identyfikujacych():
    tresc = json.loads(zbuduj_zapytanie(DANE))
    assert set(tresc["profil"]) == {
        "stanowisko", "lata_doswiadczenia", "preferowany_kierunek_rozwoju", "talenty_gallupa",
    }
    assert "email" not in zbuduj_zapytanie(DANE)
    assert [e["technologia"] for e in tresc["etapy"]] == ["AWS", "Docker"]


def test_poprawna_odpowiedz_za_pierwszym_razem():
    klient = AtrapaKlienta(POPRAWNA)
    assert opisz_sciezke(DANE, klient) == POPRAWNA
    assert len(klient.wywolania) == 1
    assert klient.wywolania[0]["store"] is False  # odpowiedź nie jest przechowywana u dostawcy


def test_ponowienie_po_blednej_odpowiedzi():
    zle_numery = OdpowiedzModelu(uzasadnienie="x", etapy=[PlanEtapu(numer=1, plan_dzialan="y")])
    klient = AtrapaKlienta(zle_numery, None, POPRAWNA)  # brak etapu 2, potem odmowa, potem OK
    assert opisz_sciezke(DANE, klient) == POPRAWNA
    assert len(klient.wywolania) == 3


@pytest.fixture(autouse=True)
def bez_czekania(monkeypatch):
    monkeypatch.setattr(model_jezykowy.time, "sleep", lambda s: None)


def test_blad_po_przekroczeniu_limitu_prob():
    blad_sieci = APIConnectionError(request=httpx2.Request("POST", "https://api.openai.com/v1/responses"))
    klient = AtrapaKlienta(*[blad_sieci] * MAX_PROB)
    with pytest.raises(BladModelu):
        opisz_sciezke(DANE, klient)
    assert len(klient.wywolania) == MAX_PROB


def test_pusty_plan_dzialan_jest_odrzucany():
    pusty = OdpowiedzModelu(
        uzasadnienie="x", etapy=[PlanEtapu(numer=1, plan_dzialan=" "), PlanEtapu(numer=2, plan_dzialan="y")]
    )
    klient = AtrapaKlienta(pusty, POPRAWNA)
    assert opisz_sciezke(DANE, klient) == POPRAWNA


def test_brak_srodkow_na_koncie_nie_jest_ponawiany():
    zadanie = httpx2.Request("POST", "https://api.openai.com/v1/responses")
    odpowiedz = httpx2.Response(
        429, request=zadanie,
        json={"error": {"message": "no credits", "type": "insufficient_quota", "code": "credit_balance_exhausted"}},
    )
    brak_srodkow = RateLimitError("no credits", response=odpowiedz, body=odpowiedz.json()["error"])
    klient = AtrapaKlienta(brak_srodkow, POPRAWNA)
    with pytest.raises(BladModelu):
        opisz_sciezke(DANE, klient)
    assert len(klient.wywolania) == 1
