"""Zapis ofert przez scraper."""

from datetime import date, timedelta

from app.models import Oferta
from app.scraper.__main__ import zapisz_oferte
from app.scraper.portal import OfertaSurowa


def test_ponowne_pobranie_nie_zmienia_daty_pierwszego_pobrania(db, dane_rynkowe):
    tydzien_temu = date.today() - timedelta(days=7)
    db.add(Oferta(portal="nofluffjobs", id_w_portalu="java-dev-abc", stanowisko="Backend Developer",
                  poziom_doswiadczenia="Mid", data_pobrania=tydzien_temu))
    db.commit()

    surowa = OfertaSurowa(portal="nofluffjobs", id_w_portalu="java-dev-abc", stanowisko="Backend Developer",
                          poziom_doswiadczenia="Senior", technologie=["Java", "AWS"])
    zapisz_oferte(db, surowa, {dane_rynkowe.java.id, dane_rynkowe.aws.id})
    zapisz_oferte(db, OfertaSurowa("nofluffjobs", "nowa-xyz", "Backend Developer", "Mid", ["Java"]),
                  {dane_rynkowe.java.id})
    db.commit()

    oferty = {o.id_w_portalu: o for o in db.query(Oferta).filter_by(portal="nofluffjobs")}
    assert oferty["java-dev-abc"].data_pobrania == tydzien_temu  # data pierwszego pobrania zostaje
    assert oferty["java-dev-abc"].poziom_doswiadczenia == "Senior"  # pozostałe dane są odświeżane
    assert oferty["nowa-xyz"].data_pobrania == date.today()
