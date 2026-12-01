FROM node:22-slim AS frontend-builder
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM mcr.microsoft.com/playwright/python:v1.50.0-noble

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --from=frontend-builder /dist/timeline ./dist/timeline
COPY README.md ./
COPY src/ ./src/
EXPOSE 8090

CMD ["sh", "-c", "python src/server.py & while true; do python src/run.py || true; sleep 21600; done"]
