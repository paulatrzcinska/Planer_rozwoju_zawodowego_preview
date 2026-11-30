"""Punkt startowy API REST (dokumentacja endpointów: /docs)."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import konto, profil, sciezki, trendy
from app.config import settings

app = FastAPI(title="Planer rozwoju zawodowego")

# Frontend (SPA) działa pod innym adresem niż API — przeglądarka wymaga zgody CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

for modul in (konto, profil, sciezki, trendy):
    app.include_router(modul.router, prefix="/api")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
