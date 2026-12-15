FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY indian_smskit ./indian_smskit
COPY api ./api
RUN pip install --no-cache-dir ".[api]"
ENV PORT=8000
CMD ["sh", "-c", "uvicorn api.main:app --host 0.0.0.0 --port ${PORT}"]
