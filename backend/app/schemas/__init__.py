"""Schematy danych API (Pydantic): walidacja wejścia i format odpowiedzi."""

from datetime import date, datetime

from pydantic import BaseModel, EmailStr, Field

POZIOMY_ZNAJOMOSCI = ["podstawowy", "średniozaawansowany", "zaawansowany"]


# --- konto ---
class Rejestracja(BaseModel):
    email: EmailStr
    haslo: str = Field(min_length=8, max_length=128)
    zgoda_na_przetwarzanie: bool  # bez zgody konto nie powstaje


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# --- słowniki dla formularza profilu ---
class TechnologiaOut(BaseModel):
    id: int
    nazwa: str
    kategoria: str


class Slowniki(BaseModel):
    stanowiska: list[str]
    kategorie: list[str]  # = możliwe preferowane kierunki rozwoju
    poziomy: list[str]
    technologie: list[TechnologiaOut]
    prog_luki: float  # % ofert; ten sam próg co w silniku (mapa kompetencji)


# --- profil ---
class TechnologiaProfilu(BaseModel):
    technologia_id: int
    poziom: str


class ProfilIn(BaseModel):
    stanowisko: str
    lata_doswiadczenia: int = Field(ge=0, le=50)
    preferencje: str  # preferowany kierunek rozwoju = kategoria technologii
    wynik_gallupa: list[str] | None = Field(default=None, max_length=5)  # maks. 5 talentów
    technologie: list[TechnologiaProfilu]


class TechnologiaProfiluOut(TechnologiaProfilu):
    nazwa: str
    kategoria: str


class ProfilOut(BaseModel):
    stanowisko: str
    lata_doswiadczenia: int
    preferencje: str
    wynik_gallupa: list[str] | None
    technologie: list[TechnologiaProfiluOut]


# --- ścieżka rozwoju i rekomendacje ---
class GenerowanieIn(BaseModel):
    horyzont_miesiecy: int = Field(ge=3, le=12)  # plan na 3–12 miesięcy


class CertyfikatOut(BaseModel):
    nazwa: str
    wystawca: str
    poziom: str
    link: str


class EtapOut(BaseModel):
    numer: int
    miesiac_od: int
    miesiac_do: int
    technologia: str
    kategoria: str
    udzial_w_ofertach: float
    udzial_dotyczy_stanowiska: str  # inne niż stanowisko użytkownika: technologia z preferowanego kierunku
    plan_dzialan: str
    linki_do_kursow: dict[str, str]
    certyfikaty: list[CertyfikatOut]


class SciezkaOut(BaseModel):
    data_wygenerowania: datetime
    horyzont_miesiecy: int
    uzasadnienie: str
    etapy: list[EtapOut]
    dane_rynkowe_z_dnia: date | None
    ostrzezenie: str | None  # nieaktualne dane rynkowe


# --- trendy rynkowe ---
class TrendTechnologii(BaseModel):
    nazwa: str
    kategoria: str
    udzial_w_ofertach: float
    liczba_ofert: int


class TechnologiaRosnaca(BaseModel):
    nazwa: str
    kategoria: str
    udzial_poprzedni: float
    udzial_biezacy: float
    zmiana_pp: float  # punkty procentowe


class TrendWzrostowy(BaseModel):
    """Porównanie ofert z ostatniego pobrania z wcześniejszymi."""

    dostepny: bool  # False: za mało ofert w którymś okresie (np. tylko jedno pobranie)
    liczba_ofert_nowych: int
    liczba_ofert_wczesniejszych: int
    min_ofert: int
    prog_pp: float
    technologie: list[TechnologiaRosnaca]


class TrendyOut(BaseModel):
    stanowisko: str
    liczba_ofert: int
    dane_rynkowe_z_dnia: date | None
    technologie: list[TrendTechnologii]
    rosnace: TrendWzrostowy
