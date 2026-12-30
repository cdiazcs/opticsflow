FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 FML_BIND=0.0.0.0 FML_DATA=/app/datos
RUN mkdir /app/datos && touch /app/datos/.keep && chown 10001:10001 /app/datos
COPY vendor vendor
COPY web web
COPY src/opticsflow src/opticsflow
COPY app.py catalogo.py etiquetas.py ./
USER 10001:10001
EXPOSE 8765
CMD ["python","app.py"]
