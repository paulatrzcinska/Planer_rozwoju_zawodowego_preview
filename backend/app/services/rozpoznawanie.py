"""Rozpoznawanie technologii w ofertach na podstawie słownika."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Technologia


def _klucz(nazwa: str) -> str:
    return " ".join(nazwa.split()).casefold()


class Rozpoznawacz:
    def __init__(self, technologie: list[Technologia]) -> None:
        self._indeks: dict[str, int] = {}
        for t in technologie:
            for zapis in [t.nazwa, *t.warianty_zapisu]:
                self._indeks[_klucz(zapis)] = t.id

    @classmethod
    def z_bazy(cls, session: Session) -> "Rozpoznawacz":
        return cls(list(session.scalars(select(Technologia))))

    def rozpoznaj(self, nazwy: list[str]) -> tuple[set[int], list[str]]:
        """Zwraca (identyfikatory rozpoznanych technologii, nierozpoznane nazwy)."""
        rozpoznane: set[int] = set()
        nierozpoznane: list[str] = []
        for nazwa in nazwy:
            technologia_id = self._indeks.get(_klucz(nazwa))
            if technologia_id is None:
                nierozpoznane.append(nazwa.strip())
            else:
                rozpoznane.add(technologia_id)
        return rozpoznane, nierozpoznane
