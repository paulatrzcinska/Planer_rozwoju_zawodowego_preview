"""Ocena rekomendacji na profilach testowych. Uruchomienie: python -m scripts.ocena_rekomendacji [--bez-modelu]"""

import argparse
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from openai import OpenAI
from sqlalchemy import select

from app.config import settings
from app.db import SessionLocal
from app.schemas import GenerowanieIn
from app.models import Certyfikat, CertyfikatTechnologia, Profil, ProfilTechnologia, Technologia, Uzytkownik
from app.services import analiza, silnik
from app.services.generowanie import BrakLuk, generuj_sciezke
from app.services.model_jezykowy import OdpowiedzModelu, PlanEtapu
from app.stanowiska import KIERUNEK_STANOWISKO

KATALOG = Path(__file__).parent
WYNIKI = KATALOG.parent / "wyniki_oceny"


class KlientZPomiarem:
    """Przekazuje zapytania do OpenAI i zapisuje liczbę wywołań oraz zużycie tokenów."""

    def __init__(self, klient):
        self.wywolania = []
        self._klient = klient
        self.responses = SimpleNamespace(parse=self._parse)

    def _parse(self, **kwargs):
        wynik = self._klient.responses.parse(**kwargs)
        uzycie = getattr(wynik, "usage", None)
        self.wywolania.append({
            "tokeny_wejscie": getattr(uzycie, "input_tokens", None),
            "tokeny_wyjscie": getattr(uzycie, "output_tokens", None),
        })
        return wynik


class AtrapaModelu:
    """Tryb --bez-modelu: zwraca szablonowy opis, żeby sprawdzić samą część deterministyczną."""

    def __init__(self):
        self.wywolania = []
        self.responses = SimpleNamespace(parse=self._parse)

    def _parse(self, **kwargs):
        etapy = json.loads(kwargs["input"])["etapy"]
        self.wywolania.append({"tokeny_wejscie": None, "tokeny_wyjscie": None})
        return SimpleNamespace(output_parsed=OdpowiedzModelu(
            uzasadnienie="(bez modelu)",
            etapy=[PlanEtapu(numer=e["numer"], plan_dzialan=f"(bez modelu) {e['technologia']}") for e in etapy],
        ))


def zaloz_profil(session, nr: int, p: dict, nazwy_ids: dict[str, int]) -> Profil:
    konto = Uzytkownik(email=f"ocena-profil-{nr}@example.invalid", haslo_hash="-",
                       data_zgody=datetime.now(timezone.utc))
    profil = Profil(stanowisko=p["stanowisko"], lata_doswiadczenia=p["lata_doswiadczenia"],
                    preferencje=p["preferencje"], wynik_gallupa=p["wynik_gallupa"])
    profil.technologie = [ProfilTechnologia(technologia_id=nazwy_ids[n], poziom=poz)
                          for n, poz in p["technologie"].items()]
    konto.profil = profil
    session.add(konto)
    session.commit()
    return profil


def sprawdz(session, p: dict, profil: Profil, sciezka, opis: dict) -> list[tuple[str, bool, str]]:
    """Kontrole poprawności. Zwraca listę (kontrola, wynik, szczegóły)."""
    technologie = analiza.slownik_technologii(session)
    udzialy_stanowisk = {}  # u(t) dla stanowiska użytkownika i stanowiska kierunku, liczone niezależnie od silnika

    def udzialy_dla(stanowisko):
        if stanowisko not in udzialy_stanowisk:
            udzialy_stanowisk[stanowisko] = silnik.oblicz_udzialy(analiza.technologie_ofert(session, stanowisko))
        return udzialy_stanowisk[stanowisko]

    udzialy = udzialy_dla(p["stanowisko"])
    posiadane = {pt.technologia_id for pt in profil.technologie}
    cert_tech = {(c.certyfikat_id, c.technologia_id) for c in session.scalars(select(CertyfikatTechnologia))}

    tech_etapow = {r.numer_etapu: r.technologia_id for r in sciezka.rekomendacje if r.technologia_id}
    certy_etapow = [(r.numer_etapu, r.certyfikat_id) for r in sciezka.rekomendacje if r.certyfikat_id]
    kolejne = [tech_etapow[n] for n in sorted(tech_etapow)]
    nazwy = [technologie[t].nazwa for t in kolejne]
    zrodlo = {tech_etapow[e["numer"]]: e["udzial_dotyczy_stanowiska"] for e in opis["etapy"]}
    u = {t: udzialy_dla(zrodlo[t]).get(t, 0) for t in kolejne}  # u(t) w ofertach stanowiska wskazanego w etapie
    wyniki = []

    wyniki.append(("K1 rekomendowane technologie spoza profilu",
                   not (set(kolejne) & posiadane), ", ".join(nazwy)))
    wyniki.append(("K2 udział każdej technologii ≥ próg luki",
                   all(u[t] >= silnik.PROG_LUKI for t in kolejne),
                   ", ".join(f"{technologie[t].nazwa} {u[t]:.1f}%"
                             + (f" ({zrodlo[t]})" if zrodlo[t] != p["stanowisko"] else "") for t in kolejne)))
    # K2b: technologie spoza ofert własnego stanowiska tylko z preferowanego kierunku
    obce = [t for t in kolejne if zrodlo[t] != p["stanowisko"]]
    wyniki.append(("K2b technologie z ofert innego stanowiska należą do preferowanego kierunku",
                   all(technologie[t].kategoria == p["preferencje"]
                       and zrodlo[t] == KIERUNEK_STANOWISKO.get(p["preferencje"]) for t in obce),
                   f"z ofert innego stanowiska: {len(obce)}"))
    # K3: kolejność — najpierw preferowana kategoria, w grupie malejąco według u(t)
    klucze = [(technologie[t].kategoria != p["preferencje"], -u[t]) for t in kolejne]
    wyniki.append(("K3 kolejność etapów zgodna z regułą z 5.4", klucze == sorted(klucze), ""))
    # K4: żadna luka o wyższym priorytecie nie została pominięta
    kierunek = KIERUNEK_STANOWISKO.get(p["preferencje"])
    kierunek = kierunek if kierunek != p["stanowisko"] else None
    luki = silnik.wyznacz_luki(udzialy, technologie, posiadane, p["preferencje"],
                               udzialy_kierunku=udzialy_dla(kierunek) if kierunek else None,
                               stanowisko_kierunku=kierunek)
    oczekiwane = [l.technologia.id for l in luki[: silnik.liczba_etapow(p["horyzont_miesiecy"])]]
    wyniki.append(("K4 etapy = luki o najwyższym priorytecie", kolejne == oczekiwane,
                   f"luk łącznie: {len(luki)}, etapów: {len(kolejne)}"))
    wyniki.append(("K5 certyfikaty dotyczą technologii swojego etapu",
                   all((c, tech_etapow[n]) in cert_tech for n, c in certy_etapow),
                   f"certyfikatów: {len(certy_etapow)}"))
    na_etap = [sum(1 for n, _ in certy_etapow if n == e) for e in tech_etapow]
    wyniki.append((f"K5b najwyżej {silnik.MAX_CERTYFIKATOW_NA_ETAP} certyfikaty na etap",
                   all(x <= silnik.MAX_CERTYFIKATOW_NA_ETAP for x in na_etap), f"na etap: {na_etap}"))

    # Kontrole tekstu modelu
    teksty = [opis["uzasadnienie"]] + [e["plan_dzialan"] for e in opis["etapy"]]
    # Nazwa albo wariant zapisu ze słownika (np. „Azure” dla „Microsoft Azure”), jako całe słowo.
    # Nazwy od 4 znaków mogą być odmienione (Angulara, Javy, Dockera): rdzeń bez ostatniej
    # litery + do 3 liter końcówki. Krótkie nazwy (Go, AWS, SQL) — tylko dokładnie.
    warianty = {t.id: [t.nazwa, *t.warianty_zapisu] for t in session.scalars(select(Technologia))}

    def wzorzec(w):
        if len(w) < 4:
            return rf"(?<!\w){re.escape(w)}(?!\w)"
        return rf"(?<!\w){re.escape(w[:-1])}\w{{0,4}}(?!\w)"

    def wymienia(tekst, technologia_id):
        return any(re.search(wzorzec(w), tekst, re.I) for w in warianty[technologia_id])

    bez_nazwy = [e["numer"] for e in opis["etapy"] if not wymienia(e["plan_dzialan"], tech_etapow[e["numer"]])]
    wyniki.append(("K6 plan każdego etapu wymienia jego technologię (nazwa lub wariant)", not bez_nazwy,
                   f"etapy bez nazwy: {bez_nazwy}" if bez_nazwy else ""))
    dozwolone = {f"{u[t]:.1f}".replace(".", ",") for t in kolejne} | {f"{u[t]:.1f}" for t in kolejne}
    dozwolone |= {f"{round(u[t])}" for t in kolejne}
    procenty = re.findall(r"(\d+(?:[.,]\d+)?)\s?%", " ".join(teksty))
    obce = [x for x in procenty if x not in dozwolone]
    wyniki.append(("K7 brak liczb procentowych spoza danych", not obce,
                   f"znalezione: {procenty}" + (f", spoza danych: {obce}" if obce else "")))
    wyniki.append(("K8 brak Markdown/HTML", not any(re.search(r"\*\*|^#|<[a-z]", t, re.M) for t in teksty), ""))
    if p["wynik_gallupa"]:
        wspomniane = [t for t in p["wynik_gallupa"] if t.lower() in " ".join(teksty).lower()]
        wyniki.append(("K9 nawiązanie do talentów Gallupa", bool(wspomniane), ", ".join(wspomniane)))
    return wyniki


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bez-modelu", action="store_true", help="bez wywołań API (atrapa modelu)")
    parser.add_argument("--zachowaj", action="store_true", help="nie usuwaj kont testowych")
    args = parser.parse_args()

    profile = json.loads((KATALOG / "profile_testowe.json").read_text(encoding="utf-8"))
    for p in profile:  # ta sama walidacja co w API (GenerowanieIn), bo skrypt omija warstwę API
        GenerowanieIn(horyzont_miesiecy=p["horyzont_miesiecy"])
    WYNIKI.mkdir(exist_ok=True)
    wyniki_json, raport = [], []
    znacznik = datetime.now().strftime("%Y%m%d-%H%M")
    tryb = "bez modelu" if args.bez_modelu else f"model {settings.openai_model}"
    raport.append(f"# Ocena rekomendacji — {datetime.now():%d.%m.%Y %H:%M} ({tryb})\n")

    with SessionLocal() as session:
        stan = analiza.stan_danych(session)
        raport.append(f"Dane rynkowe z dnia {stan.data_najnowszych}; próg luki {silnik.PROG_LUKI}%.\n")
        nazwy_ids = {t.nazwa: t.id for t in session.scalars(select(Technologia))}
        certyfikaty = {c.id: c for c in session.scalars(select(Certyfikat))}
        konta = []
        try:
            for nr, p in enumerate(profile, start=1):
                profil = zaloz_profil(session, nr, p, nazwy_ids)
                konta.append(profil.uzytkownik)
                klient = AtrapaModelu() if args.bez_modelu else KlientZPomiarem(
                    OpenAI(api_key=settings.openai_api_key, max_retries=0, timeout=60))
                raport.append(f"\n## {p['nazwa']}\n\n{p['opis']}. {p['stanowisko']}, "
                              f"{p['lata_doswiadczenia']} lat, kierunek: {p['preferencje']}, "
                              f"horyzont {p['horyzont_miesiecy']} mies., Gallup: {p['wynik_gallupa'] or 'brak'}.\n")
                start = time.perf_counter()
                try:
                    wynik = generuj_sciezke(session, profil, p["horyzont_miesiecy"], klient)
                except BrakLuk as e:
                    raport.append(f"Brak ścieżki: {e} (odpowiedź 409, przypadek brzegowy).\n")
                    wyniki_json.append({"profil": p["nazwa"], "brak_luk": True})
                    continue
                czas = time.perf_counter() - start
                opis = json.loads(wynik.sciezka.opis_planu)
                kontrole = sprawdz(session, p, profil, wynik.sciezka, opis)

                tok_we = sum(w["tokeny_wejscie"] or 0 for w in klient.wywolania)
                tok_wy = sum(w["tokeny_wyjscie"] or 0 for w in klient.wywolania)
                raport.append(f"Czas generowania: {czas:.1f} s; wywołań modelu: {len(klient.wywolania)}; "
                              f"tokeny: {tok_we} wejście / {tok_wy} wyjście.\n")
                raport.append("| Kontrola | Wynik | Szczegóły |\n|---|---|---|")
                raport += [f"| {k} | {'✅' if ok else '❌'} | {s} |" for k, ok, s in kontrole]
                raport.append(f"\n**Uzasadnienie:** {opis['uzasadnienie']}\n")
                tech_etapow = {r.numer_etapu: r.technologia_id for r in wynik.sciezka.rekomendacje if r.technologia_id}
                id_nazwy = {v: k for k, v in nazwy_ids.items()}
                for e in opis["etapy"]:
                    certy = [certyfikaty[r.certyfikat_id].nazwa for r in wynik.sciezka.rekomendacje
                             if r.certyfikat_id and r.numer_etapu == e["numer"]]
                    raport.append(f"- **Etap {e['numer']}** (mies. {e['miesiac_od']}–{e['miesiac_do']}): "
                                  f"{id_nazwy[tech_etapow[e['numer']]]} ({e['udzial_w_ofertach']}% ofert"
                                  f"{', ' + e['udzial_dotyczy_stanowiska'] if e['udzial_dotyczy_stanowiska'] != p['stanowisko'] else ''})"
                                  f"{'; certyfikaty: ' + ', '.join(certy) if certy else ''}  \n  {e['plan_dzialan']}")
                wyniki_json.append({
                    "profil": p["nazwa"], "czas_s": round(czas, 2), "wywolania": klient.wywolania,
                    "kontrole": [{"kontrola": k, "wynik": ok, "szczegoly": s} for k, ok, s in kontrole],
                    "opis": opis,
                })
        finally:
            if not args.zachowaj:
                for konto in konta:
                    session.delete(konto)  # kaskadowo profil, ścieżki, rekomendacje
                session.commit()

    sufiks = "-bez-modelu" if args.bez_modelu else ""
    (WYNIKI / f"ocena-{znacznik}{sufiks}.md").write_text("\n".join(raport) + "\n", encoding="utf-8")
    (WYNIKI / f"ocena-{znacznik}{sufiks}.json").write_text(
        json.dumps(wyniki_json, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n".join(raport))


if __name__ == "__main__":
    main()
