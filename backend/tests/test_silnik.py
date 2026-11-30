"""Testy deterministycznej części silnika rekomendacji."""

import pytest

from app.services.silnik import (
    CertyfikatKandydat,
    Luka,
    Technologia,
    dobierz_certyfikaty,
    linki_do_kursow,
    liczba_etapow,
    oblicz_udzialy,
    podziel_na_etapy,
    wyznacz_luki,
    wyznacz_wzrosty,
)

TECHNOLOGIE = {
    1: Technologia(1, "Java", "backend"),
    2: Technologia(2, "AWS", "chmura"),
    3: Technologia(3, "Docker", "DevOps"),
    4: Technologia(4, "Kubernetes", "DevOps"),
    5: Technologia(5, "Azure", "chmura"),
    6: Technologia(6, "LLM", "AI"),
    7: Technologia(7, "Machine Learning", "AI"),
}


def test_udzial_to_odsetek_ofert_wymagajacych_technologii():
    oferty = [{1, 2}, {1}, {1, 3}, set()]  # N = 4, oferta bez technologii też się liczy
    assert oblicz_udzialy(oferty) == {1: 75.0, 2: 25.0, 3: 25.0}


def test_brak_ofert_daje_brak_udzialow():
    assert oblicz_udzialy([]) == {}


def test_luka_to_technologia_powyzej_progu_ktorej_nie_ma_w_profilu():
    udzialy = {1: 80.0, 2: 40.0, 3: 10.0}
    luki = wyznacz_luki(udzialy, TECHNOLOGIE, posiadane={1}, preferowana_kategoria="chmura", prog=15)
    assert [l.technologia.nazwa for l in luki] == ["AWS"]  # Java posiadana, Docker poniżej progu


def test_prog_jest_wlacznie():
    luki = wyznacz_luki({2: 15.0}, TECHNOLOGIE, posiadane=set(), preferowana_kategoria="chmura", prog=15)
    assert len(luki) == 1


def test_preferowana_kategoria_ma_pierwszenstwo_przed_wiekszym_udzialem():
    # Przykład: kierunek „chmura”, Docker ma większy udział niż AWS,
    # ale AWS i Azure (chmura) trafiają na początek ścieżki.
    udzialy = {2: 48.0, 3: 62.0, 4: 35.0, 5: 30.0}
    luki = wyznacz_luki(udzialy, TECHNOLOGIE, posiadane=set(), preferowana_kategoria="chmura", prog=15)
    assert [l.technologia.nazwa for l in luki] == ["AWS", "Azure", "Docker", "Kubernetes"]


@pytest.mark.parametrize("horyzont, oczekiwane", [(3, 1), (4, 1), (6, 2), (9, 3), (12, 3)])
def test_liczba_etapow_zalezy_od_horyzontu(horyzont, oczekiwane):
    assert liczba_etapow(horyzont) == oczekiwane


def test_podzial_na_etapy_dzieli_horyzont_i_dobiera_certyfikaty():
    luki = [Luka(TECHNOLOGIE[t], u) for t, u in [(2, 48.0), (4, 35.0), (3, 62.0), (5, 20.0)]]
    certyfikaty = {2: [CertyfikatKandydat(10, "A", "podstawowy", 1), CertyfikatKandydat(11, "B", "podstawowy", 1)]}
    etapy = podziel_na_etapy(luki, horyzont_miesiecy=12, certyfikaty_technologii=certyfikaty)

    assert [e.luka.technologia.nazwa for e in etapy] == ["AWS", "Kubernetes", "Docker"]  # 3 etapy
    assert [(e.miesiac_od, e.miesiac_do) for e in etapy] == [(1, 4), (5, 8), (9, 12)]
    assert etapy[0].certyfikaty_ids == [10, 11]
    assert etapy[1].certyfikaty_ids == []


def test_mniej_luk_niz_etapow():
    luki = [Luka(TECHNOLOGIE[2], 48.0)]
    etapy = podziel_na_etapy(luki, horyzont_miesiecy=12, certyfikaty_technologii={})
    assert [(e.numer, e.miesiac_od, e.miesiac_do) for e in etapy] == [(1, 1, 12)]


def test_brak_luk_daje_pusta_sciezke():
    assert podziel_na_etapy([], 12, {}) == []


def test_linki_do_kursow_koduja_nazwe_technologii():
    linki = linki_do_kursow("C#")
    assert linki["Udemy"] == "https://www.udemy.com/courses/search/?q=C%23"
    assert linki["Coursera"] == "https://www.coursera.org/search?query=C%23"


# --- technologie o rosnącym znaczeniu ---
def test_wzrost_to_zmiana_udzialu_co_najmniej_o_prog():
    # wcześniej: Java 100%, AWS 20%, Docker 50%; teraz: Java 100%, AWS 50%, Docker 40%, Azure 10%
    poprzednie = [{1, 2}] * 2 + [{1, 3}] * 5 + [{1}] * 3
    biezace = [{1, 2}] * 5 + [{1, 3}] * 4 + [{1, 5}]
    wzrosty = wyznacz_wzrosty(biezace, poprzednie, prog=5, min_ofert=10)
    assert [(w.technologia_id, w.udzial_poprzedni, w.udzial_biezacy) for w in wzrosty] == [
        (2, 20.0, 50.0),  # AWS +30 pp
        (5, 0.0, 10.0),   # Azure: nowa technologia, +10 pp
    ]  # Java bez zmian, Docker spadł


def test_za_malo_ofert_w_okresie_nie_daje_trendu():
    assert wyznacz_wzrosty([{1}] * 9, [{2}] * 10, min_ofert=10) is None
    assert wyznacz_wzrosty([{1}] * 10, [], min_ofert=10) is None  # tylko jedno pobranie


# --- preferowany kierunek z ofert innego stanowiska ---
def test_technologie_kierunku_z_ofert_innego_stanowiska():
    # Tester z kierunkiem „AI”: w ofertach testerów AI prawie nie występuje (LLM 3%),
    # więc technologie AI są brane z ofert stanowiska AI / ML Engineer.
    udzialy = {1: 30.0, 6: 3.0}
    udzialy_ai = {6: 45.0, 7: 40.0, 1: 70.0, 3: 20.0}
    luki = wyznacz_luki(udzialy, TECHNOLOGIE, posiadane=set(), preferowana_kategoria="AI", prog=15,
                        udzialy_kierunku=udzialy_ai, stanowisko_kierunku="AI / ML Engineer")
    assert [(l.technologia.nazwa, l.udzial, l.stanowisko) for l in luki] == [
        ("LLM", 45.0, "AI / ML Engineer"),
        ("Machine Learning", 40.0, "AI / ML Engineer"),
        ("Java", 30.0, None),  # luka z ofert własnego stanowiska
    ]  # z ofert AI / ML Engineer brane są tylko technologie z kategorii AI (bez Javy i Dockera)


def test_technologia_kierunku_z_wlasnych_ofert_nie_jest_dublowana():
    luki = wyznacz_luki({2: 20.0}, TECHNOLOGIE, posiadane=set(), preferowana_kategoria="chmura", prog=15,
                        udzialy_kierunku={2: 50.0}, stanowisko_kierunku="DevOps Engineer")
    assert [(l.technologia.nazwa, l.udzial, l.stanowisko) for l in luki] == [("AWS", 20.0, None)]


# --- dobór certyfikatów ---
AZURE = [
    CertyfikatKandydat(1, "AZ-900", "podstawowy", 1),
    CertyfikatKandydat(2, "DP-900", "podstawowy", 2),
    CertyfikatKandydat(3, "AZ-104", "średniozaawansowany", 1),
    CertyfikatKandydat(4, "AI-102", "średniozaawansowany", 2),
    CertyfikatKandydat(5, "AZ-204", "średniozaawansowany", 1),
    CertyfikatKandydat(6, "AZ-400", "zaawansowany", 3),
]


@pytest.mark.parametrize("lata, oczekiwane", [
    (1, [1, 2]),  # podstawowe, najpierw bardziej specyficzny
    (4, [3, 5]),  # średniozaawansowane dotyczące tylko Azure
    (10, [6, 3]),  # zaawansowany, potem najbliższy poziom
])
def test_certyfikaty_dobrane_do_doswiadczenia(lata, oczekiwane):
    assert dobierz_certyfikaty(AZURE, lata) == oczekiwane


def test_brak_certyfikatow_dla_technologii():
    assert dobierz_certyfikaty([], 5) == []
