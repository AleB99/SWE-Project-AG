# Categorizer service: sorts questions into categories (no database)
FROM docker.io/library/python:3.14-slim

WORKDIR /app
# Settings, all overridable with -e when the container is started:
#   OLLAMA_URL    the Ollama server; without it /categorize answers 503
#   OLLAMA_MODEL  the model to use (must be pulled in Ollama)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    OLLAMA_URL=http://ollama:11434 \
    OLLAMA_MODEL=qwen3:4b

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
