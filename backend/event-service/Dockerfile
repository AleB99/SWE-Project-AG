# Event service: events (own SQLite database in /data)
FROM docker.io/library/python:3.14-slim

WORKDIR /app
# Settings, all overridable with -e when the container is started:
#   LIVEQA_DB_PATH        SQLite file (mount a volume on /data to keep it)
#   QUESTION_SERVICE_URL  told when an event is deleted
#   USER_SERVICE_URL      told when an event is deleted
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    LIVEQA_DB_PATH=/data/events.db \
    QUESTION_SERVICE_URL=http://question:8000 \
    USER_SERVICE_URL=http://user:8000
VOLUME /data

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
