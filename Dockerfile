FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng tesseract-ocr-ara && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir uv
COPY . /app
RUN uv sync --no-dev
RUN useradd --create-home appuser && chown -R appuser:appuser /app
USER appuser
EXPOSE 8000
CMD ["sh","-c","uv run --no-dev enterprise-ai-assistant setup && uv run --no-dev uvicorn enterprise_ai_assistant.api:app --host 0.0.0.0 --port 8000"]
