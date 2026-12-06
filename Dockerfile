FROM python:3.13-slim

WORKDIR /app

RUN pip install uv

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

COPY src/ ./src/

ENV PYTHONPATH=/app

EXPOSE 8002

# il modello di embedding si scarica prima di Gunicorn (il suo timeout non copre il download);
# se il download fallisce il server non parte
CMD ["sh", "-c", "uv run --no-sync python -m src.common.embeddings.download_model && exec uv run --no-sync gunicorn src.app:app -c python:src.common.configs.gunicorn_config"]
