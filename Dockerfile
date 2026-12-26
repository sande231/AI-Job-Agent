FROM node:22-bookworm-slim AS ui
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN VITE_API_BASE_URL=/api npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 ENABLE_EMAIL_SCHEDULER=false
COPY backend/requirements.txt /srv/requirements.txt
COPY deploy/constraints.txt /srv/constraints.txt
RUN pip install --no-cache-dir -r /srv/requirements.txt -c /srv/constraints.txt && useradd --uid 10001 --no-create-home agent
COPY backend/ /srv/backend/
COPY --from=ui /ui/dist/ /srv/ui/
COPY deploy/ /srv/deploy/
WORKDIR /srv/backend
CMD ["python", "/srv/deploy/start.py"]
