"""Silnik rekomendacji: udziały technologii, luki kompetencyjne, etapy i trendy."""

import math
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from urllib.parse import quote_plus

PROG_LUKI = 15.0  # % ofert; wartość dobrana na pobranych danych
MIESIECY_NA_ETAP = 4  # 12 miesięcy = 3 etapy
MAX_CERTYFIKATOW_NA_ETAP = 2
POZIOMY_CERTYFIKATOW = ["podstawowy", "średniozaawansowany", "zaawansowany"]
PROG_WZROSTU = 5.0  # punkty procentowe
MIN_OFERT_OKRESU = 10  # przy mniejszej liczbie ofert w którymś okresie trend nie jest wskazywany

# Szablony adresów wyszukiwarek platform kursowych: rekomendacja wskazuje,
# z czego zrobić kurs, a nie konkretny kurs.
PLATFORMY_KURSOWE = {
    "Udemy": "https://www.udemy.com/courses/search/?q={fraza}",
    "Coursera": "https://www.coursera.org/search?query={fraza}",
}


@dataclass(frozen=True)
class Technologia:
    id: int
    nazwa: str
    kategoria: str


@dataclass(frozen=True)
class Luka:
    technologia: Technologia
    udzial: float  # u(t) w %
    stanowisko: str | None = None  # stanowisko, z którego ofert policzono u(t); None = stanowisko użytkownika


@dataclass(frozen=True)
class CertyfikatKandydat:
    id: int
    nazwa: str
    poziom: str  # jeden z POZIOMY_CERTYFIKATOW
    liczba_technologii: int  # ilu technologii dotyczy certyfikat (mniej = bardziej specyficzny)


@dataclass
class Etap:
    numer: int
    miesiac_od: int
    miesiac_do: int
    luka: Luka
    certyfikaty_ids: list[int] = field(default_factory=list)


def oblicz_udzialy(oferty: list[set[int]]) -> dict[int, float]:
    """Udział procentowy każdej technologii w ofertach."""
    liczba_ofert = len(oferty)  # N
    if liczba_ofert == 0:
        return {}
    wystapienia = Counter(t for oferta in oferty for t in oferta)  # n(t)
    return {t: n / liczba_ofert * 100 for t, n in wystapienia.items()}


@dataclass(frozen=True)
class Wzrost:
    technologia_id: int
    udzial_poprzedni: float
    udzial_biezacy: float

    @property
    def zmiana(self) -> float:
        return self.udzial_biezacy - self.udzial_poprzedni


def wyznacz_wzrosty(
    biezace: list[set[int]],
    poprzednie: list[set[int]],
    prog: float = PROG_WZROSTU,
    min_ofert: int = MIN_OFERT_OKRESU,
) -> list[Wzrost] | None:
    """Technologie o rosnącym znaczeniu (None, gdy za mało ofert)."""
    if len(biezace) < min_ofert or len(poprzednie) < min_ofert:
        return None
    u_biez, u_poprz = oblicz_udzialy(biezace), oblicz_udzialy(poprzednie)
    wzrosty = [Wzrost(t, u_poprz.get(t, 0.0), u) for t, u in u_biez.items()]
    return sorted(
        (w for w in wzrosty if w.zmiana >= prog),
        key=lambda w: (-w.zmiana, w.technologia_id),
    )


def wyznacz_luki(
    udzialy: dict[int, float],
    technologie: dict[int, Technologia],
    posiadane: Iterable[int],
    preferowana_kategoria: str,
    prog: float = PROG_LUKI,
    udzialy_kierunku: dict[int, float] | None = None,
    stanowisko_kierunku: str | None = None,
) -> list[Luka]:
    """Luki kompetencyjne w kolejności rekomendacji."""
    posiadane = set(posiadane)
    luki = [
        Luka(technologie[t], u)
        for t, u in udzialy.items()
        if u >= prog and t not in posiadane
    ]
    juz_wskazane = {l.technologia.id for l in luki}
    luki += [
        Luka(technologie[t], u, stanowisko_kierunku)
        for t, u in (udzialy_kierunku or {}).items()
        if u >= prog and t not in posiadane and t not in juz_wskazane
        and technologie[t].kategoria == preferowana_kategoria
    ]
    # False < True, więc technologie z preferowanej kategorii trafiają na początek;
    # przy równym udziale decyduje nazwa, żeby wynik był zawsze taki sam.
    return sorted(
        luki,
        key=lambda l: (l.technologia.kategoria != preferowana_kategoria, -l.udzial, l.technologia.nazwa),
    )


def liczba_etapow(horyzont_miesiecy: int) -> int:
    return math.ceil(horyzont_miesiecy / MIESIECY_NA_ETAP)


def docelowy_poziom_certyfikatu(lata_doswiadczenia: int) -> int:
    """Indeks w POZIOMY_CERTYFIKATOW: do 2 lat podstawowy, 3–6 średniozaawansowany, 7+ zaawansowany."""
    if lata_doswiadczenia < 3:
        return 0
    return 1 if lata_doswiadczenia < 7 else 2


def dobierz_certyfikaty(
    kandydaci: list[CertyfikatKandydat], lata_doswiadczenia: int, limit: int = MAX_CERTYFIKATOW_NA_ETAP
) -> list[int]:
    """Najwyżej `limit` certyfikatów: najbliższy poziom, potem najbardziej specyficzne."""
    cel = docelowy_poziom_certyfikatu(lata_doswiadczenia)
    uporzadkowani = sorted(
        kandydaci,
        key=lambda c: (abs(POZIOMY_CERTYFIKATOW.index(c.poziom) - cel), c.liczba_technologii, c.nazwa),
    )
    return [c.id for c in uporzadkowani[:limit]]


def podziel_na_etapy(
    luki: list[Luka],
    horyzont_miesiecy: int,
    certyfikaty_technologii: dict[int, list[CertyfikatKandydat]],
    lata_doswiadczenia: int = 0,
) -> list[Etap]:
    """Przydziela kolejne luki do etapów i dobiera do nich certyfikaty z listy."""
    wybrane = luki[: liczba_etapow(horyzont_miesiecy)]
    if not wybrane:
        return []
    dlugosc = horyzont_miesiecy / len(wybrane)  # horyzont dzielony równo między etapy
    etapy = []
    for i, luka in enumerate(wybrane):
        etapy.append(
            Etap(
                numer=i + 1,
                miesiac_od=round(i * dlugosc) + 1,
                miesiac_do=round((i + 1) * dlugosc),
                luka=luka,
                certyfikaty_ids=dobierz_certyfikaty(
                    certyfikaty_technologii.get(luka.technologia.id, []), lata_doswiadczenia
                ),
            )
        )
    return etapy


def linki_do_kursow(nazwa_technologii: str) -> dict[str, str]:
    """Odnośniki do wyników wyszukiwania danej technologii na platformach kursowych."""
    fraza = quote_plus(nazwa_technologii)
    return {platforma: szablon.format(fraza=fraza) for platforma, szablon in PLATFORMY_KURSOWE.items()}
