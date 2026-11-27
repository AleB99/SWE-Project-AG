# FastAPI backend
FROM docker.io/library/python:3.14-slim

WORKDIR /app
# Settings, all overridable with -e when the container is started:
#   LIVEQA_DB_PATH   SQLite file (mount a volume on /data to keep it)
#   CATEGORIZER_URL  the categorizer service; without it questions just get no category
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    LIVEQA_DB_PATH=/data/liveqa.db \
    CATEGORIZER_URL=http://categorizer:8000
VOLUME /data

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
