# MCP Tool Assistant — production image
# Runs from `src/` layout so static files (`src/web`) and MCP script paths resolve correctly.
FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --upgrade pip && pip install \
    "fastapi>=0.115.0" \
    "uvicorn>=0.30.0" \
    "pydantic>=2.7.0" \
    "openai>=1.40.0" \
    "httpx>=0.27.0" \
    "python-dotenv>=1.0.1" \
    "mcp>=1.0.0"

COPY src ./src

RUN mkdir -p /app/data

EXPOSE 8000

ENV SHORTENER_PUBLIC_BASE_URL=http://127.0.0.1:8000

CMD ["uvicorn", "host.app:app", "--app-dir", "src", "--host", "0.0.0.0", "--port", "8000"]
