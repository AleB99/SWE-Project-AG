# 1. Build the React app
FROM docker.io/library/node:24-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# 2. Serve it with nginx, which also forwards /api to the backend
FROM docker.io/library/nginx:1.27-alpine
# Files in templates/ get ${ENV_VARS} filled in when the container starts
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html

# Settings, all overridable with -e when the container is started:
#   BACKEND_URL         where /api requests go
#   LIVEQA_PUBLIC_HOST  network address put in QR codes (empty: the address the page was opened with)
# NGINX_ENTRYPOINT_LOCAL_RESOLVERS makes nginx use the container's DNS server,
# so BACKEND_URL can be a container name
ENV BACKEND_URL=http://backend:8000 \
    LIVEQA_PUBLIC_HOST= \
    NGINX_ENTRYPOINT_LOCAL_RESOLVERS=1
EXPOSE 80
