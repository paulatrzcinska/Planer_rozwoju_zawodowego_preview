"""Wspólny format oferty pobranej z dowolnego portalu."""

from dataclasses import dataclass


@dataclass
class OfertaSurowa:
    portal: str
    id_w_portalu: str
    stanowisko: str  # wartość ze wspólnej listy STANOWISKA
    poziom_doswiadczenia: str | None
    technologie: list[str]  # nazwy wymaganych technologii w zapisie z portalu
