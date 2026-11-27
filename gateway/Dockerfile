# API gateway: routes /api/... to the event, question and user services and
# everything else to the frontend. The only container reachable from outside.
FROM docker.io/library/nginx:1.27-alpine
# Files in templates/ get ${ENV_VARS} filled in when the container starts
COPY nginx.conf.template /etc/nginx/templates/default.conf.template

# Settings, all overridable with -e when the container is started:
#   FRONTEND_URL  the website (frontend container)
#   EVENT_URL     event service (events, join codes)
#   QUESTION_URL  question service (questions, votes)
#   USER_URL      user service (users, participants online)
# NGINX_ENTRYPOINT_LOCAL_RESOLVERS makes nginx use the container's DNS server,
# so the URLs can use container names
ENV FRONTEND_URL=http://frontend:80 \
    EVENT_URL=http://event:8000 \
    QUESTION_URL=http://question:8000 \
    USER_URL=http://user:8000 \
    NGINX_ENTRYPOINT_LOCAL_RESOLVERS=1
EXPOSE 80
