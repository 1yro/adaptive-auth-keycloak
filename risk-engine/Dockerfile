# Moteur de risque : Python 3.13, dépendances épinglées, utilisateur non privilégié.
FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY risk_engine ./risk_engine
COPY policy ./policy
COPY data ./data
COPY migrations ./migrations
COPY tests ./tests
COPY integration ./integration

USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "risk_engine.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-server-header"]
