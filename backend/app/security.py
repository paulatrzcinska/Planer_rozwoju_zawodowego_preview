"""Hashowanie haseł (Argon2) i tokeny JWT."""

import secrets
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from app.config import settings

ALGORYTM = "HS256"
_KLUCZ = settings.jwt_secret or secrets.token_urlsafe(32)
_hasla = PasswordHash.recommended()  # Argon2


def hash_hasla(haslo: str) -> str:
    return _hasla.hash(haslo)


def sprawdz_haslo(haslo: str, hash_: str) -> bool:
    return _hasla.verify(haslo, hash_)


def utworz_token(uzytkownik_id: int) -> str:
    wygasa = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_waznosc_minut)
    return jwt.encode({"sub": str(uzytkownik_id), "exp": wygasa}, _KLUCZ, algorithm=ALGORYTM)


def odczytaj_token(token: str) -> int | None:
    """Identyfikator użytkownika z poprawnego, ważnego tokenu; inaczej None."""
    try:
        dane = jwt.decode(token, _KLUCZ, algorithms=[ALGORYTM])
        return int(dane["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        return None
