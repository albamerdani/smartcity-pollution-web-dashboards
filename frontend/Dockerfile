# syntax=docker/dockerfile:1
# Stage 1: build the Vue single-page app
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

# Stage 2: nginx serves the SPA and reverse-proxies the API (one origin)
FROM nginx:1.27-alpine
COPY --from=build /app/dist /usr/share/nginx/html
# default.conf.template is rendered with envsubst at start (BACKEND_UPSTREAM).
# docker-compose mounts config/nginx/default.conf.template over this copy.
COPY nginx.default.conf.template /etc/nginx/templates/default.conf.template
ENV BACKEND_UPSTREAM=backend:8000
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=5s CMD wget -qO- http://127.0.0.1/nginx-health || exit 1
