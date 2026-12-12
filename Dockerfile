# Dockerfile
FROM python:3.11-slim

# git : utile si l'on construit l'image avec le dépôt ;
# ici .git est exclu et DVC tourne en mode no_scm
RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Réglages S3 non secrets pour Backblaze B2 (les clés sont passées à l'exécution)
ENV AWS_EC2_METADATA_DISABLED=true \
    AWS_REQUEST_CHECKSUM_CALCULATION=when_required \
    AWS_RESPONSE_CHECKSUM_VALIDATION=when_required

# Dépendances Python (dont dvc[s3])
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Code du projet (filtré par .dockerignore : ni clés, ni cache, ni données)
COPY . .

# Le dépôt Git n'est pas copié (.git exclu) : DVC fonctionne alors sans SCM
RUN dvc config --local core.no_scm true

# Par défaut : récupérer les données depuis B2 puis reproduire le pipeline
CMD ["sh", "-c", "dvc pull && dvc repro"]
