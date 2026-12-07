# syntax=docker/dockerfile:1
#
# Frontend image: Vite/React build, served as static files by nginx. nginx also reverse-proxies
# /api to the backend container so the browser keeps making same-origin requests in production,
# exactly like the Vite dev-server proxy does locally (see vite.config.ts) — no API base URL to
# configure in the frontend code.

# ---- Stage 1: build the static bundle ----
FROM node:20-slim AS build

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

# ---- Stage 2: serve with nginx ----
FROM nginx:1.27-alpine AS runtime

COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf.template /etc/nginx/templates/default.conf.template

# BACKEND_HOST/BACKEND_PORT are substituted into the template at container start (nginx:alpine's
# docker-entrypoint.d scripts run envsubst on every file under templates/ automatically).
ENV BACKEND_HOST=backend \
    BACKEND_PORT=8000

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD wget -qO- http://localhost/ >/dev/null || exit 1
