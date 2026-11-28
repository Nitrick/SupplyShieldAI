FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/backend \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN python -m pip install --upgrade pip \
    && python -m pip install -r /app/requirements.txt

COPY source/backend /app/backend
COPY source/pipelines /app/pipelines
COPY source/data/interim/operational-sample.json /app/data/interim/operational-sample.json
COPY source/data/reference/recovery-policy.json /app/data/reference/recovery-policy.json
COPY source/data/external/gdelt /opt/supplyshield-seed/data/external/gdelt
COPY source/data/rag/sample_documents /opt/supplyshield-seed/data/rag/sample_documents
COPY source/frontend /app/frontend
COPY entrypoint.py /app/deployment_entrypoint.py
COPY prepare_storage.py /app/prepare_storage.py
COPY start.sh /app/start.sh

RUN groupadd --system --gid 10001 supplyshield \
    && useradd --system --uid 10001 --gid supplyshield supplyshield \
    && mkdir -p /app/data/application /app/data/rag /app/data/external/gdelt \
    && chown -R supplyshield:supplyshield /app /opt/supplyshield-seed

USER 10001:10001
EXPOSE 8000
ENTRYPOINT ["sh", "/app/start.sh"]
