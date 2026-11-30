"""Rejestracja, logowanie i usunięcie konta."""

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select

from app.api.zaleznosci import SesjaDB, Zalogowany
from app.models import Uzytkownik
from app.schemas import Rejestracja, Token
from app.security import hash_hasla, sprawdz_haslo, utworz_token

router = APIRouter(tags=["konto"])


@router.post("/auth/rejestracja", status_code=status.HTTP_201_CREATED)
def rejestracja(dane: Rejestracja, session: SesjaDB) -> Token:
    if not dane.zgoda_na_przetwarzanie:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Wymagana jest zgoda na przetwarzanie danych")
    email = dane.email.lower()
    if session.scalar(select(Uzytkownik).where(Uzytkownik.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Konto z tym adresem e-mail już istnieje")
    uzytkownik = Uzytkownik(
        email=email, haslo_hash=hash_hasla(dane.haslo), data_zgody=datetime.now(timezone.utc)
    )
    session.add(uzytkownik)
    session.commit()
    return Token(access_token=utworz_token(uzytkownik.id))


@router.post("/auth/logowanie")
def logowanie(form: Annotated[OAuth2PasswordRequestForm, Depends()], session: SesjaDB) -> Token:
    """Logowanie formularzem OAuth2: pole `username` zawiera adres e-mail."""
    uzytkownik = session.scalar(select(Uzytkownik).where(Uzytkownik.email == form.username.lower()))
    if uzytkownik is None or not sprawdz_haslo(form.password, uzytkownik.haslo_hash):
        # ten sam komunikat dla obu przypadków — nie ujawnia, czy konto istnieje
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Nieprawidłowy e-mail lub hasło")
    return Token(access_token=utworz_token(uzytkownik.id))


@router.delete("/konto", status_code=status.HTTP_204_NO_CONTENT)
def usun_konto(uzytkownik: Zalogowany, session: SesjaDB) -> None:
    """Trwałe usunięcie konta; baza usuwa kaskadowo profil, ścieżki i rekomendacje."""
    session.delete(uzytkownik)
    session.commit()
