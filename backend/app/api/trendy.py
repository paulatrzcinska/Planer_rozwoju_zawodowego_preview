"""Trendy rynkowe: najczęściej wymagane technologie i technologie o rosnącym znaczeniu."""

from collections import Counter

from fastapi import APIRouter, HTTPException, status

from app.api.zaleznosci import SesjaDB
from app.schemas import TechnologiaRosnaca, TrendTechnologii, TrendWzrostowy, TrendyOut
from app.services import analiza, silnik
from app.stanowiska import STANOWISKA

router = APIRouter(tags=["trendy"])


@router.get("/trendy")
def trendy(stanowisko: str, session: SesjaDB, limit: int = 20) -> TrendyOut:
    if stanowisko not in STANOWISKA:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Nieznane stanowisko: {stanowisko}")
    oferty = analiza.technologie_ofert(session, stanowisko)
    udzialy = silnik.oblicz_udzialy(oferty)
    liczby = Counter(t for oferta in oferty for t in oferta)
    technologie = analiza.slownik_technologii(session)
    najczestsze = sorted(udzialy.items(), key=lambda x: (-x[1], technologie[x[0]].nazwa))[:limit]
    nowe, wczesniejsze = analiza.technologie_ofert_okresow(session, stanowisko)
    wzrosty = silnik.wyznacz_wzrosty(nowe, wczesniejsze)
    return TrendyOut(
        stanowisko=stanowisko,
        liczba_ofert=len(oferty),
        dane_rynkowe_z_dnia=analiza.stan_danych(session).data_najnowszych,
        technologie=[
            TrendTechnologii(
                nazwa=technologie[t].nazwa,
                kategoria=technologie[t].kategoria,
                udzial_w_ofertach=round(u, 1),
                liczba_ofert=liczby[t],
            )
            for t, u in najczestsze
        ],
        rosnace=TrendWzrostowy(
            dostepny=wzrosty is not None,
            liczba_ofert_nowych=len(nowe),
            liczba_ofert_wczesniejszych=len(wczesniejsze),
            min_ofert=silnik.MIN_OFERT_OKRESU,
            prog_pp=silnik.PROG_WZROSTU,
            technologie=[
                TechnologiaRosnaca(
                    nazwa=technologie[w.technologia_id].nazwa,
                    kategoria=technologie[w.technologia_id].kategoria,
                    udzial_poprzedni=round(w.udzial_poprzedni, 1),
                    udzial_biezacy=round(w.udzial_biezacy, 1),
                    zmiana_pp=round(w.zmiana, 1),
                )
                for w in (wzrosty or [])[:limit]
            ],
        ),
    )
