FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends libexpat1 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY 01_gbif_download.py luce_lucciole.py copertura_celle.py celle_perimetro.py analizza_copertura.py ./
ENTRYPOINT ["python"]