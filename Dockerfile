# Utiliser une image Python légère
FROM python:3.11-slim

# Définir le répertoire de travail
WORKDIR /app

# Installer les dépendances système nécessaires
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    libxml2-dev \
    libxslt-dev \
    && rm -rf /var/lib/apt/lists/*

# Copier les fichiers de dépendances
COPY requirements.txt .

# Installer les dépendances Python
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copier le code source
COPY . .

# Créer les répertoires pour les données
RUN mkdir -p /app/data /app/logs

# Créer un utilisateur non-root pour plus de sécurité
RUN useradd -m -u 1000 botuser && \
    chown -R botuser:botuser /app
USER botuser

# Commande par défaut
CMD ["python", "main.py"]