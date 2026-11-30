# Frontend image — builds the React app and serves the static bundle via nginx.
# Used by docker-compose.full.yml for CI/deploy.

# ---- Build stage ----
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json ./
RUN npm install
COPY . .
RUN npm run build

# ---- Serve stage ----
FROM nginx:alpine
# Serve the built static files.
COPY --from=build /app/dist /usr/share/nginx/html
# SPA routing: fall back to index.html for client-side routes.
RUN printf 'server {\n  listen 80;\n  location / {\n    root /usr/share/nginx/html;\n    try_files $uri /index.html;\n  }\n}\n' > /etc/nginx/conf.d/default.conf
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
