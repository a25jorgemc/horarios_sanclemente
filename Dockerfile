FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --system --uid 10001 horarios
COPY . .
RUN python scripts/fetch_assets.py
USER horarios
EXPOSE 8080
CMD ["sh","-ec","python -c 'from db import initialize; initialize()' && exec gunicorn --bind 0.0.0.0:8080 --workers 2 --worker-class gthread --threads 4 --timeout 45 app:app"]
