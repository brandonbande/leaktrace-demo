# Local dev image for the Streamlit app. Hosting uses Streamlit Community Cloud (D-014), not this image.
FROM python:3.12-slim AS build
ENV PIP_NO_CACHE_DIR=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --prefix=/install -r requirements.txt

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app/src
# DejaVu Sans has glyphs for the five fingerprint spaces; PDF copies need it (SPEC-017)
RUN apt-get update && apt-get install -y --no-install-recommends fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 10001 app
COPY --from=build /install /usr/local
WORKDIR /app
COPY --chown=app:app . .
USER app
EXPOSE 8501
HEALTHCHECK --interval=15s --timeout=3s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=2)" || exit 1
CMD ["sh", "-c", "alembic upgrade head && exec streamlit run app/Home.py --server.address=0.0.0.0 --server.port=8501 --server.maxUploadSize=2"]
