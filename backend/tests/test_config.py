"""Konfiguracja: adres bazy podawany przez Render."""

import pytest

from app.config import Settings


@pytest.mark.parametrize("adres, oczekiwany", [
    ("postgresql://u:h@host:5432/db", "postgresql+psycopg://u:h@host:5432/db"),
    ("postgres://u:h@host/db", "postgresql+psycopg://u:h@host/db"),
    ("postgresql+psycopg://u:h@localhost:5433/planer", "postgresql+psycopg://u:h@localhost:5433/planer"),
])
def test_adres_bazy_z_renderu_dostaje_sterownik_psycopg(adres, oczekiwany):
    assert Settings(database_url=adres).database_url == oczekiwany
