"""Generowanie ścieżki rozwoju: silnik rekomendacji, model językowy i zapis wyniku."""

import json
from dataclasses import dataclass
from datetime import datetime, timezone

from openai import OpenAI
from sqlalchemy.orm import Session

from app.models import Certyfikat, Profil, Rekomendacja, SciezkaRozwoju
from app.services import analiza, silnik
from app.services.analiza import StanDanych
from app.services.model_jezykowy import DaneDlaModelu, EtapDlaModelu, opisz_sciezke
from app.stanowiska import KIERUNEK_STANOWISKO


class BrakLuk(Exception):
    """Profil pokrywa wszystkie technologie powyżej progu — brak etapów do zaplanowania."""


@dataclass
class WynikGenerowania:
    sciezka: SciezkaRozwoju
    stan_danych: StanDanych  # do wyświetlenia ostrzeżenia z datą danych


def generuj_sciezke(
    session: Session, profil: Profil, horyzont_miesiecy: int, klient: OpenAI | None = None
) -> WynikGenerowania:
    stan = analiza.stan_danych(session)

    technologie = analiza.slownik_technologii(session)
    udzialy = silnik.oblicz_udzialy(analiza.technologie_ofert(session, profil.stanowisko))
    posiadane = {pt.technologia_id for pt in profil.technologie}
    stanowisko_kierunku = KIERUNEK_STANOWISKO.get(profil.preferencje)
    if stanowisko_kierunku == profil.stanowisko:
        stanowisko_kierunku = None  # kierunek zgodny ze stanowiskiem: wystarczą oferty użytkownika
    udzialy_kierunku = (
        silnik.oblicz_udzialy(analiza.technologie_ofert(session, stanowisko_kierunku))
        if stanowisko_kierunku else None
    )
    luki = silnik.wyznacz_luki(udzialy, technologie, posiadane, profil.preferencje,
                               udzialy_kierunku=udzialy_kierunku, stanowisko_kierunku=stanowisko_kierunku)
    etapy = silnik.podziel_na_etapy(luki, horyzont_miesiecy, analiza.certyfikaty_technologii(session),
                                    profil.lata_doswiadczenia)
    if not etapy:
        raise BrakLuk("Brak luk kompetencyjnych powyżej progu dla tego stanowiska")

    certyfikaty = {c.id: c for c in session.query(Certyfikat).all()}
    dane = DaneDlaModelu(
        stanowisko=profil.stanowisko,
        lata_doswiadczenia=profil.lata_doswiadczenia,
        preferowany_kierunek=profil.preferencje,
        talenty_gallupa=profil.wynik_gallupa,
        etapy=[
            EtapDlaModelu(
                numer=e.numer,
                miesiace=f"{e.miesiac_od}–{e.miesiac_do}",
                technologia=e.luka.technologia.nazwa,
                kategoria=e.luka.technologia.kategoria,
                udzial_w_ofertach=e.luka.udzial,
                udzial_dotyczy_stanowiska=e.luka.stanowisko or profil.stanowisko,
                certyfikaty=[f"{certyfikaty[c].nazwa} ({certyfikaty[c].poziom})" for c in e.certyfikaty_ids],
            )
            for e in etapy
        ],
    )
    opis = opisz_sciezke(dane, klient)  # BladModelu po przekroczeniu limitu prób → nic nie jest zapisywane

    plany = {p.numer: p.plan_dzialan for p in opis.etapy}
    sciezka = SciezkaRozwoju(
        profil_id=profil.id,
        data_wygenerowania=datetime.now(timezone.utc),
        horyzont_miesiecy=horyzont_miesiecy,
        opis_planu=json.dumps(
            {
                "uzasadnienie": opis.uzasadnienie,
                "etapy": [
                    {
                        "numer": e.numer,
                        "miesiac_od": e.miesiac_od,
                        "miesiac_do": e.miesiac_do,
                        "udzial_w_ofertach": round(e.luka.udzial, 1),
                        "udzial_dotyczy_stanowiska": e.luka.stanowisko or profil.stanowisko,
                        "plan_dzialan": plany[e.numer],
                    }
                    for e in etapy
                ],
                "dane_rynkowe_z_dnia": stan.data_najnowszych.isoformat() if stan.data_najnowszych else None,
            },
            ensure_ascii=False,
        ),
    )
    for e in etapy:
        sciezka.rekomendacje.append(Rekomendacja(numer_etapu=e.numer, technologia_id=e.luka.technologia.id))
        for certyfikat_id in e.certyfikaty_ids:
            sciezka.rekomendacje.append(Rekomendacja(numer_etapu=e.numer, certyfikat_id=certyfikat_id))
    session.add(sciezka)
    session.commit()
    return WynikGenerowania(sciezka=sciezka, stan_danych=stan)
