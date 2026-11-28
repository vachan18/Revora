# ==============================================================================
# REVORA Frontend Dockerfile
# Multi-stage production build for React + Vite SPA
# ==============================================================================

# ------------------------------------------------------------------------------
# Stage 1: Build static distribution bundle
# ------------------------------------------------------------------------------
FROM node:26-alpine AS builder

WORKDIR /app

# Copy dependency manifests
COPY package.json package-lock.json ./
RUN npm ci

# Public marketing site URL, inlined into the brand links at build time
ARG VITE_MARKETING_URL

# Copy source code and build production assets
COPY . .
RUN npm run build

# ------------------------------------------------------------------------------
# Stage 2: Production Nginx web server
# ------------------------------------------------------------------------------
FROM nginx:alpine AS runner

# Upgrade OS packages to apply security patches and clean defaults
RUN apk upgrade --no-cache && \
    rm -rf /etc/nginx/conf.d/* /usr/share/nginx/html/*

# Copy custom Nginx configuration
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Copy compiled static assets from builder stage
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 80

# Health check probe against frontend health endpoint
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD wget -qO- http://localhost/health || exit 1

ENTRYPOINT ["nginx", "-g", "daemon off;"]
