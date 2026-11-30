# Planer_rozwoju_zawodowego

Aplikacja webowa wspierająca planowanie rozwoju zawodowego specjalistów IT
(praca inżynierska).

## Struktura

```
backend/            API (FastAPI) + scraper ofert (osobny proces), wspólne modele bazy
  app/models/       10 encji bazy danych (SQLAlchemy)
  app/api/          endpointy REST
  app/schemas/      schematy danych API (Pydantic)
  app/services/     analiza luk, silnik rekomendacji, integracja z modelem językowym
  app/scraper/      pobieranie ofert pracy (python -m app.scraper)
  app/seed/         dane początkowe: data/technologie.json, data/certyfikaty.json
  alembic/          migracje bazy danych
  tests/
frontend/           React + TypeScript + Vite: 5 ekranów (powitanie, profil, wyniki, rekomendacje, trendy)
```

## Uruchomienie lokalne (backend)

```bash
docker compose up -d                 # PostgreSQL na porcie 5433
cd backend
python -m venv .venv
.venv\Scripts\activate               # Windows
pip install -r requirements.txt
copy .env.example .env               # uzupełnij klucze
alembic upgrade head                 # utworzenie tabel
python -m app.seed                   # słownik technologii i lista certyfikatów
python -m app.scraper                # pobranie ofert (ok. 10 min; --na-stanowisko N)
uvicorn app.main:app --reload        # API: http://localhost:8000/docs
```

## Uruchomienie lokalne (frontend)

```bash
cd frontend
npm install
npm run dev                          # http://localhost:5173 (zapytania /api trafiają do backendu na :8000)
```

## Uruchomienie w kontenerach (cała aplikacja)

```bash
docker compose --profile app up -d --build            # http://localhost:8080
docker compose run --rm backend python -m app.seed    # dane początkowe (jednorazowo)
docker compose --profile scraper run --rm scraper     # pobranie ofert pracy
docker compose stop backend frontend                  # zatrzymanie aplikacji (baza działa dalej)
```

Klucz OpenAI i `JWT_SECRET` są wczytywane z `backend/.env`. Backend przy starcie wykonuje
migracje bazy (`alembic upgrade head`). nginx w kontenerze frontendu serwuje aplikację
i przekazuje `/api` do backendu.

## Testy

```bash
docker compose exec db psql -U planer -c "CREATE DATABASE planer_test;"   # jednorazowo
pip install -r requirements-dev.txt
pytest                               # testy API używają bazy planer_test, nie deweloperskiej
```
