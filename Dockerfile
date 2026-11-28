# Fase 1: ambiente Python completo; REBOUNDx si compila contro la versione installata di REBOUND
FROM python:3.12-slim AS compilazione
RUN apt-get update && apt-get install -y --no-install-recommends build-essential && rm -rf /var/lib/apt/lists/*
RUN python -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt setuptools wheel \
 && pip install --no-cache-dir --no-build-isolation reboundx==5.1.0

# Fase 2: immagine finale senza compilatore
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PLANETARIUM_DATI=/dati \
    PLANETARIUM_DATI_AGGIUNTIVI=/dati_aggiuntivi \
    PATH=/opt/venv/bin:$PATH

COPY --from=compilazione /opt/venv /opt/venv
WORKDIR /app
# licenza e termini aggiuntivi accompagnano ogni copia del programma (GPL-3.0, sezioni 4 e 7)
COPY LICENSE TERMINI_AGGIUNTIVI.md ./
COPY backend ./backend
COPY frontend ./frontend
# copia di riferimento dei dati (strumenti/prepara_dati_base.py): il primo avvio non scarica
# i file inclusi; ogni copia si controlla con l'impronta di dati_base/elenco.json
COPY dati_base ./dati_base

EXPOSE 1240
CMD ["uvicorn", "backend.api:app", "--host", "0.0.0.0", "--port", "1240"]
