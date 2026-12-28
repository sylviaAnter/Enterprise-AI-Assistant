FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_PYTHON_DOWNLOADS=never

# OCR packages required by the ingestion pipeline.
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng tesseract-ocr-ara && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir uv
COPY . /app
RUN uv sync --locked --no-dev --extra ai

# Seed only the fictional demo database and index documents offline at build time.
# No Gemini API key is used in the image build.
RUN APP_MODE=demo DB_BACKEND=sqlite TESSERACT_CMD=tesseract TESSDATA_DIR= OCR_LANG=ara+eng .venv/bin/enterprise-ai-assistant setup

RUN useradd --create-home appuser && chown -R appuser:appuser /app
USER appuser
EXPOSE 10000
CMD ["sh", "-c", "exec .venv/bin/python -m uvicorn enterprise_ai_assistant.api:app --host 0.0.0.0 --port ${PORT:-10000}"]
