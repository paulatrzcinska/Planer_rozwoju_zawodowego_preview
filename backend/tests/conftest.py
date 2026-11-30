"""Konfiguracja testów API: osobna baza testowa i atrapa modelu językowego."""

import os
from datetime import date
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.api.zaleznosci import klient_modelu
from app.db import Base, get_session
from app.main import app
from app.models import Certyfikat, CertyfikatTechnologia, Oferta, OfertaTechnologia, Technologia
from app.services.model_jezykowy import OdpowiedzModelu, PlanEtapu

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://planer:planer@localhost:5433/planer_test"
)
engine = create_engine(TEST_DATABASE_URL)
TestSession = sessionmaker(bind=engine, autoflush=False)


@pytest.fixture(scope="session", autouse=True)
def schemat():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    engine.dispose()


@pytest.fixture
def db():
    with engine.begin() as polaczenie:
        tabele = ", ".join(t.name for t in Base.metadata.sorted_tables)
        polaczenie.execute(text(f"TRUNCATE {tabele} RESTART IDENTITY CASCADE"))
    with TestSession() as session:
        yield session


class AtrapaModelu:
    """Udaje klienta OpenAI: odpowiada poprawnym opisem dla tylu etapów, ile otrzymał."""

    def __init__(self):
        self.zapytania = []
        self.responses = SimpleNamespace(parse=self._parse)

    def _parse(self, **kwargs):
        import json

        self.zapytania.append(kwargs)
        etapy = json.loads(kwargs["input"])["etapy"]
        return SimpleNamespace(
            output_parsed=OdpowiedzModelu(
                uzasadnienie="Uzasadnienie testowe.",
                etapy=[PlanEtapu(numer=e["numer"], plan_dzialan=f"Plan etapu {e['numer']}.") for e in etapy],
            )
        )


@pytest.fixture
def model():
    return AtrapaModelu()


@pytest.fixture
def client(db, model):
    app.dependency_overrides[get_session] = lambda: db
    app.dependency_overrides[klient_modelu] = lambda: model
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def dane_rynkowe(db):
    """Mały rynek dla „Backend Developer”: 4 oferty, Java 100%, AWS 50%, Docker 25%."""
    java = Technologia(nazwa="Java", kategoria="backend", warianty_zapisu=[])
    aws = Technologia(nazwa="AWS", kategoria="chmura", warianty_zapisu=[])
    docker = Technologia(nazwa="Docker", kategoria="DevOps", warianty_zapisu=[])
    cert = Certyfikat(nazwa="AWS Certified Cloud Practitioner", wystawca="Amazon Web Services",
                      poziom="podstawowy", link="https://aws.amazon.com/certification/")
    db.add_all([java, aws, docker, cert])
    db.flush()
    db.add(CertyfikatTechnologia(certyfikat_id=cert.id, technologia_id=aws.id))
    for i, wymagane in enumerate([[java, aws], [java, aws], [java, docker], [java]]):
        oferta = Oferta(portal="test", id_w_portalu=str(i), stanowisko="Backend Developer",
                        poziom_doswiadczenia="Mid", data_pobrania=date.today())
        db.add(oferta)
        db.flush()
        db.add_all(OfertaTechnologia(oferta_id=oferta.id, technologia_id=t.id) for t in wymagane)
    db.commit()
    return SimpleNamespace(java=java, aws=aws, docker=docker, cert=cert)
