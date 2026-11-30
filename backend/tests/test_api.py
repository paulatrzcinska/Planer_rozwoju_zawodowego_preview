"""Testy funkcjonalne API REST: konto, profil, ścieżka rozwoju, trendy."""

import json
from datetime import date, timedelta

from sqlalchemy import func, select

from app.models import Oferta, OfertaTechnologia, Profil, Rekomendacja, SciezkaRozwoju

KONTO = {"email": "Anna@Example.com", "haslo": "tajnehaslo123", "zgoda_na_przetwarzanie": True}


def zarejestruj(client) -> dict:
    token = client.post("/api/auth/rejestracja", json=KONTO).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def profil(ids, preferencje="chmura"):
    return {
        "stanowisko": "Backend Developer",
        "lata_doswiadczenia": 3,
        "preferencje": preferencje,
        "wynik_gallupa": ["Strateg"],
        "technologie": [{"technologia_id": i, "poziom": "średniozaawansowany"} for i in ids],
    }


# --- konto ---
def test_rejestracja_wymaga_zgody(client):
    odp = client.post("/api/auth/rejestracja", json={**KONTO, "zgoda_na_przetwarzanie": False})
    assert odp.status_code == 422


def test_rejestracja_i_logowanie(client, db):
    assert client.post("/api/auth/rejestracja", json=KONTO).status_code == 201
    assert client.post("/api/auth/rejestracja", json=KONTO).status_code == 409  # ten sam e-mail

    ok = client.post("/api/auth/logowanie", data={"username": "anna@example.com", "password": KONTO["haslo"]})
    assert ok.status_code == 200 and ok.json()["token_type"] == "bearer"
    zle = client.post("/api/auth/logowanie", data={"username": "anna@example.com", "password": "zlehaslo1"})
    assert zle.status_code == 401


def test_haslo_nie_jest_zapisywane_wprost(client, db):
    client.post("/api/auth/rejestracja", json=KONTO)
    from app.models import Uzytkownik

    hash_ = db.scalar(select(Uzytkownik.haslo_hash))
    assert KONTO["haslo"] not in hash_ and hash_.startswith("$argon2")


def test_endpointy_wymagaja_logowania(client):
    assert client.get("/api/profil").status_code == 401
    assert client.get("/api/profil", headers={"Authorization": "Bearer zly-token"}).status_code == 401


# --- profil ---
def test_zapis_i_odczyt_profilu(client, dane_rynkowe):
    naglowki = zarejestruj(client)
    assert client.get("/api/profil", headers=naglowki).status_code == 404

    odp = client.put("/api/profil", json=profil([dane_rynkowe.java.id]), headers=naglowki)
    assert odp.status_code == 200
    assert odp.json()["technologie"][0]["nazwa"] == "Java"
    assert client.get("/api/profil", headers=naglowki).json()["preferencje"] == "chmura"


def test_profil_odrzuca_wartosci_spoza_slownikow(client, dane_rynkowe):
    naglowki = zarejestruj(client)
    zly = {**profil([999]), "stanowisko": "Kosmonauta", "wynik_gallupa": ["a", "b", "c", "d", "e", "f"]}
    assert client.put("/api/profil", json=zly, headers=naglowki).status_code == 422


def test_slowniki_dla_formularza(client, dane_rynkowe):
    s = client.get("/api/slowniki").json()
    assert "Backend Developer" in s["stanowiska"]
    assert s["kategorie"] == ["DevOps", "backend", "chmura"]
    assert {t["nazwa"] for t in s["technologie"]} == {"AWS", "Docker", "Java"}
    assert s["prog_luki"] == 15.0


# --- ścieżka rozwoju ---
def test_generowanie_sciezki(client, dane_rynkowe, model):
    naglowki = zarejestruj(client)
    client.put("/api/profil", json=profil([dane_rynkowe.java.id]), headers=naglowki)

    odp = client.post("/api/sciezki", json={"horyzont_miesiecy": 6}, headers=naglowki)
    assert odp.status_code == 201
    sciezka = odp.json()
    # 6 miesięcy = 2 etapy; AWS (chmura, 50%) przed Dockerem (25%); Java posiadana
    assert [e["technologia"] for e in sciezka["etapy"]] == ["AWS", "Docker"]
    assert sciezka["etapy"][0]["udzial_w_ofertach"] == 50.0
    assert sciezka["etapy"][0]["certyfikaty"][0]["nazwa"] == "AWS Certified Cloud Practitioner"
    assert sciezka["etapy"][0]["linki_do_kursow"]["Udemy"].endswith("q=AWS")
    assert sciezka["ostrzezenie"] is None
    assert client.get("/api/sciezki/najnowsza", headers=naglowki).json() == sciezka

    # do modelu nie trafia e-mail
    assert "example.com" not in model.zapytania[0]["input"].lower()


def test_generowanie_bez_profilu(client, dane_rynkowe):
    naglowki = zarejestruj(client)
    assert client.post("/api/sciezki", json={"horyzont_miesiecy": 6}, headers=naglowki).status_code == 409


def test_horyzont_poza_zakresem(client, dane_rynkowe):
    naglowki = zarejestruj(client)
    client.put("/api/profil", json=profil([dane_rynkowe.java.id]), headers=naglowki)
    assert client.post("/api/sciezki", json={"horyzont_miesiecy": 24}, headers=naglowki).status_code == 422


def test_brak_luk(client, dane_rynkowe):
    naglowki = zarejestruj(client)
    wszystkie = [dane_rynkowe.java.id, dane_rynkowe.aws.id, dane_rynkowe.docker.id]
    client.put("/api/profil", json=profil(wszystkie), headers=naglowki)
    odp = client.post("/api/sciezki", json={"horyzont_miesiecy": 6}, headers=naglowki)
    assert odp.status_code == 409 and "brak luk" in odp.json()["detail"]


# --- usunięcie konta ---
def test_usuniecie_konta_usuwa_dane(client, db, dane_rynkowe):
    naglowki = zarejestruj(client)
    client.put("/api/profil", json=profil([dane_rynkowe.java.id]), headers=naglowki)
    client.post("/api/sciezki", json={"horyzont_miesiecy": 6}, headers=naglowki)

    assert client.delete("/api/konto", headers=naglowki).status_code == 204
    for model in (Profil, SciezkaRozwoju, Rekomendacja):
        assert db.scalar(select(func.count()).select_from(model)) == 0
    assert client.get("/api/profil", headers=naglowki).status_code == 401


# --- trendy ---
def test_trendy(client, dane_rynkowe):
    odp = client.get("/api/trendy", params={"stanowisko": "Backend Developer"}).json()
    assert odp["liczba_ofert"] == 4
    assert [(t["nazwa"], t["udzial_w_ofertach"], t["liczba_ofert"]) for t in odp["technologie"]] == [
        ("Java", 100.0, 4), ("AWS", 50.0, 2), ("Docker", 25.0, 1),
    ]


def test_trendy_przy_jednym_pobraniu_nie_wskazuja_wzrostu(client, dane_rynkowe):
    rosnace = client.get("/api/trendy", params={"stanowisko": "Backend Developer"}).json()["rosnace"]
    assert rosnace["dostepny"] is False
    assert rosnace["technologie"] == []


def test_trendy_wskazuja_technologie_o_rosnacym_znaczeniu(client, db, dane_rynkowe):
    # dane_rynkowe to 4 oferty z dziś; dochodzi 10 starszych (AWS 10%) i 8 nowych (AWS 75%)
    def dodaj(n, data, wymagane, start):
        for i in range(n):
            oferta = Oferta(portal="test", id_w_portalu=f"{start + i}", stanowisko="Backend Developer",
                            poziom_doswiadczenia="Mid", data_pobrania=data)
            db.add(oferta)
            db.flush()
            db.add_all(OfertaTechnologia(oferta_id=oferta.id, technologia_id=t.id) for t in wymagane(i))
    r = dane_rynkowe
    dodaj(10, date.today() - timedelta(days=7), lambda i: [r.java, r.aws] if i == 0 else [r.java], 100)
    dodaj(8, date.today(), lambda i: [r.java, r.aws] if i < 6 else [r.java, r.docker], 200)
    db.commit()

    rosnace = client.get("/api/trendy", params={"stanowisko": "Backend Developer"}).json()["rosnace"]
    assert rosnace["dostepny"] is True
    assert (rosnace["liczba_ofert_nowych"], rosnace["liczba_ofert_wczesniejszych"]) == (12, 10)
    # nowe: AWS 8/12 = 66,7%, Docker 3/12 = 25%; wcześniejsze: AWS 10%, Docker 0%
    assert [(t["nazwa"], t["udzial_poprzedni"], t["udzial_biezacy"], t["zmiana_pp"])
            for t in rosnace["technologie"]] == [("AWS", 10.0, 66.7, 56.7), ("Docker", 0.0, 25.0, 25.0)]


def test_limit_generowania_sciezek_na_dobe(client, dane_rynkowe, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "limit_sciezek_na_dobe", 2)
    naglowki = zarejestruj(client)
    client.put("/api/profil", json=profil([dane_rynkowe.java.id]), headers=naglowki)
    for _ in range(2):
        assert client.post("/api/sciezki", json={"horyzont_miesiecy": 6}, headers=naglowki).status_code == 201
    odp = client.post("/api/sciezki", json={"horyzont_miesiecy": 6}, headers=naglowki)
    assert odp.status_code == 429
    assert "limit 2" in odp.json()["detail"]
