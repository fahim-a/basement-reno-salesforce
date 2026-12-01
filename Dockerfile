FROM mcr.microsoft.com/playwright/python:v1.50.0-noble

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/
EXPOSE 8090

CMD ["sh", "-c", "python src/server.py & while true; do python src/run.py || true; sleep 21600; done"]
