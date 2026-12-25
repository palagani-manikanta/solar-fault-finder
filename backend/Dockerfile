# Build from the repository root: docker build -f backend/Dockerfile .
FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/srv/backend:/srv
WORKDIR /srv/backend

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/alembic.ini backend/start.sh ./
COPY backend/migrations migrations
COPY backend/app app
COPY fault_model /srv/fault_model

RUN useradd --system app
USER app

EXPOSE 8000
CMD ["sh", "start.sh"]
