"""Generowanie i odczyt ścieżki rozwoju z rekomendacjami."""

import json
from datetime import date, datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select

from app.api.zaleznosci import SesjaDB, Zalogowany, klient_modelu
from app.config import settings
from app.models import Certyfikat, SciezkaRozwoju, Technologia
from app.schemas import CertyfikatOut, EtapOut, GenerowanieIn, SciezkaOut
from app.services.analiza import DANE_AKTUALNE_DNI
from app.services.generowanie import BrakLuk, generuj_sciezke
from app.services.model_jezykowy import BladModelu
from app.services.silnik import linki_do_kursow

router = APIRouter(tags=["ścieżka rozwoju"])


def _ostrzezenie(dane_z_dnia: date | None, wygenerowano: date) -> str | None:
    """Komunikat o nieaktualnych danych rynkowych — nie blokuje generowania."""
    if dane_z_dnia is None:
        return "Brak danych rynkowych - rekomendacje mogą być niepełne."
    if wygenerowano - dane_z_dnia > timedelta(days=DANE_AKTUALNE_DNI):
        return f"Dane rynkowe z dnia {dane_z_dnia:%d.%m.%Y} - użyto ostatnich dostępnych."
    return None


def sciezka_out(session: SesjaDB, sciezka: SciezkaRozwoju) -> SciezkaOut:
    opis = json.loads(sciezka.opis_planu)
    dane_z_dnia = date.fromisoformat(opis["dane_rynkowe_z_dnia"]) if opis.get("dane_rynkowe_z_dnia") else None
    etapy = []
    for e in opis["etapy"]:
        rekomendacje = [r for r in sciezka.rekomendacje if r.numer_etapu == e["numer"]]
        technologia = next(session.get(Technologia, r.technologia_id) for r in rekomendacje if r.technologia_id)
        certyfikaty = [session.get(Certyfikat, r.certyfikat_id) for r in rekomendacje if r.certyfikat_id]
        etapy.append(
            EtapOut(
                numer=e["numer"],
                miesiac_od=e["miesiac_od"],
                miesiac_do=e["miesiac_do"],
                technologia=technologia.nazwa,
                kategoria=technologia.kategoria,
                udzial_w_ofertach=e["udzial_w_ofertach"],
                # ścieżki zapisane przed dodaniem pola dotyczą stanowiska z profilu
                udzial_dotyczy_stanowiska=e.get("udzial_dotyczy_stanowiska") or sciezka.profil.stanowisko,
                plan_dzialan=e["plan_dzialan"],
                linki_do_kursow=linki_do_kursow(technologia.nazwa),
                certyfikaty=[
                    CertyfikatOut(nazwa=c.nazwa, wystawca=c.wystawca, poziom=c.poziom, link=c.link)
                    for c in certyfikaty
                ],
            )
        )
    return SciezkaOut(
        data_wygenerowania=sciezka.data_wygenerowania,
        horyzont_miesiecy=sciezka.horyzont_miesiecy,
        uzasadnienie=opis["uzasadnienie"],
        etapy=etapy,
        dane_rynkowe_z_dnia=dane_z_dnia,
        ostrzezenie=_ostrzezenie(dane_z_dnia, sciezka.data_wygenerowania.date()),
    )


@router.post("/sciezki", status_code=status.HTTP_201_CREATED)
def generuj(
    dane: GenerowanieIn, uzytkownik: Zalogowany, session: SesjaDB, klient: Annotated[object, Depends(klient_modelu)]
) -> SciezkaOut:
    if uzytkownik.profil is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Najpierw uzupełnij profil")
    doba_temu = datetime.now(timezone.utc) - timedelta(days=1)
    wygenerowane = session.scalar(
        select(func.count()).select_from(SciezkaRozwoju).where(
            SciezkaRozwoju.profil_id == uzytkownik.profil.id, SciezkaRozwoju.data_wygenerowania >= doba_temu
        )
    )
    if wygenerowane >= settings.limit_sciezek_na_dobe:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"Osiągnięto limit {settings.limit_sciezek_na_dobe} wygenerowanych ścieżek na dobę. Spróbuj ponownie później.",
        )
    try:
        wynik = generuj_sciezke(session, uzytkownik.profil, dane.horyzont_miesiecy, klient)
    except BrakLuk:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Twój profil obejmuje wszystkie technologie najczęściej wymagane na tym stanowisku - "
            "brak luk kompetencyjnych do zaplanowania.",
        )
    except BladModelu:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Nie udało się wygenerować opisu ścieżki. Spróbuj ponownie za chwilę.",
        )
    return sciezka_out(session, wynik.sciezka)


@router.get("/sciezki/najnowsza")
def najnowsza(uzytkownik: Zalogowany, session: SesjaDB) -> SciezkaOut:
    sciezka = None
    if uzytkownik.profil is not None:
        sciezka = session.scalar(
            select(SciezkaRozwoju)
            .where(SciezkaRozwoju.profil_id == uzytkownik.profil.id)
            .order_by(SciezkaRozwoju.data_wygenerowania.desc())
            .limit(1)
        )
    if sciezka is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Nie wygenerowano jeszcze ścieżki rozwoju")
    return sciezka_out(session, sciezka)
