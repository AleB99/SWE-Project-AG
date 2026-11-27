# Question service: questions and votes (own SQLite database in /data)
FROM docker.io/library/python:3.14-slim

WORKDIR /app
# Settings, all overridable with -e when the container is started:
#   LIVEQA_DB_PATH     SQLite file (mount a volume on /data to keep it)
#   EVENT_SERVICE_URL  checks that an event exists and is open
#   CATEGORIZER_URL    AI categories; without it questions just get none
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    LIVEQA_DB_PATH=/data/questions.db \
    EVENT_SERVICE_URL=http://event:8000 \
    CATEGORIZER_URL=http://categorizer:8000
VOLUME /data

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
