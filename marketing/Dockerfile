# ==============================================================================
# REVORA Marketing Site Dockerfile
# Multi-stage build: static Astro site served by Nginx
# ==============================================================================

# Node 26 matches CI and engines.node (#204)
FROM node:26-alpine AS builder

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

# Public URL of the REVORA app, inlined into "Get Started" links at build time
ARG PUBLIC_APP_URL

COPY . .
RUN npm run build

FROM nginx:alpine AS runner

RUN apk upgrade --no-cache && \
    rm -rf /etc/nginx/conf.d/* /usr/share/nginx/html/*

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD wget -qO- http://localhost/health || exit 1

ENTRYPOINT ["nginx", "-g", "daemon off;"]
