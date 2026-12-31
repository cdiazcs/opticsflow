FROM python:3.12-slim AS api
RUN apt-get update && apt-get install -y --no-install-recommends poppler-utils tesseract-ocr tesseract-ocr-spa tzdata && rm -rf /var/lib/apt/lists/*
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 OPTICSFLOW_DATA=/app/api-data
COPY requirements.txt requirements-offline.txt requirements-api.txt ./
RUN python -m pip install --no-cache-dir -r requirements-api.txt \
    && mkdir /app/api-data && touch /app/api-data/.keep && chown 10001:10001 /app/api-data
COPY src/opticsflow src/opticsflow
COPY alembic.ini ./
COPY alembic alembic
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=4s --start-period=5s --retries=3 \
    CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/health/ready', timeout=3).close()"]
CMD ["python","-m","uvicorn","src.opticsflow.presentation.api.main:app","--host","0.0.0.0","--port","8000","--no-access-log"]

FROM python:3.12-slim AS legacy
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 FML_BIND=0.0.0.0 FML_DATA=/app/datos
RUN mkdir /app/datos && touch /app/datos/.keep && chown 10001:10001 /app/datos
COPY vendor vendor
COPY web web
COPY src/opticsflow src/opticsflow
COPY app.py catalogo.py etiquetas.py ./
USER 10001:10001
EXPOSE 8765
HEALTHCHECK --interval=10s --timeout=4s --start-period=5s --retries=3 \
    CMD ["python", "-c", "import sys; from http.client import HTTPConnection; c=HTTPConnection('127.0.0.1',8765,timeout=3); c.request('GET','/'); r=c.getresponse(); sys.exit(0 if r.status==200 and b'id=entry' in r.read() else 1)"]
CMD ["python","app.py"]
