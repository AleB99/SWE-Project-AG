# 1. Build the React app
FROM docker.io/library/node:24-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# 2. Serve it with nginx (website only; /api goes through the gateway container)
FROM docker.io/library/nginx:1.27-alpine
# Files in templates/ get ${ENV_VARS} filled in when the container starts
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html

# Setting, overridable with -e when the container is started:
#   LIVEQA_PUBLIC_HOST  network address put in QR codes (empty: the address the page was opened with)
ENV LIVEQA_PUBLIC_HOST=
EXPOSE 80
