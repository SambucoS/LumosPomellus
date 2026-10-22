# Ambiente riproducibile per gli script del progetto.
# Costruzione:  docker build -t lumos .
# Esecuzione (dalla cartella del progetto, cosi' raw/ e processed/ restano sul PC):
#   docker run --rm -v "$PWD":/app --env-file lumos.env lumos scripts/20_luce_blackmarble.py --help
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends libexpat1 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY scripts/ ./scripts/
ENTRYPOINT ["python"]
