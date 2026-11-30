"""Zależności współdzielone przez endpointy: sesja bazy, zalogowany użytkownik, klient modelu."""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Uzytkownik
from app.security import odczytaj_token

oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/logowanie")

SesjaDB = Annotated[Session, Depends(get_session)]


def aktualny_uzytkownik(session: SesjaDB, token: Annotated[str, Depends(oauth2)]) -> Uzytkownik:
    uzytkownik_id = odczytaj_token(token)
    uzytkownik = session.get(Uzytkownik, uzytkownik_id) if uzytkownik_id else None
    if uzytkownik is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Sesja wygasła lub jest nieprawidłowa - zaloguj się ponownie",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return uzytkownik


def klient_modelu():
    """Klient OpenAI; None = domyślny z konfiguracji. Testy podmieniają go na atrapę."""
    return None


Zalogowany = Annotated[Uzytkownik, Depends(aktualny_uzytkownik)]
