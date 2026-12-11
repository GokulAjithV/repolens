# RepoLens frontend: Node builds the React app, nginx serves it and proxies /api to the backend.

# ---- build ----
# Debian-based (glibc) rather than alpine: Vite, Tailwind and TypeScript 7 ship native binaries.
FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# ---- serve ----
FROM nginx:alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
