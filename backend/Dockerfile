# Obraz backendu: API REST, a także scraper i ładowanie danych początkowych.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Najpierw zależności — warstwa z bibliotekami jest odbudowywana tylko po zmianie requirements.txt
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Aplikacja nie działa jako root
RUN useradd --create-home aplikacja && chown -R aplikacja /app
USER aplikacja

EXPOSE 8000

# Przy starcie: migracje bazy, potem serwer API. Port z PORT (Render), lokalnie 8000.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
