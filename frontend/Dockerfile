# syntax=docker/dockerfile:1

# Cerebro web - Next.js 16 (App Router) production image.
# Multi-stage: install deps, build the Next standalone output, then run a lean
# non-root runtime (node server.js). Shared by docker-compose.yml and
# docker-compose.prod.yml.
#
# NOTE: For Cloudflare Pages we do NOT use this image - we ship a static
# `output: export` build (./out) instead. See docs/DEPLOYMENT.md.

# ---- Dependencies ----
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

# ---- Build (Next.js standalone) ----
FROM node:22-alpine AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
# NEXT_PUBLIC_* is inlined at build time -> point the browser at the backend URL.
ARG NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_BASE_URL=$NEXT_PUBLIC_API_BASE_URL \
    NEXT_OUTPUT=standalone \
    NEXT_TELEMETRY_DISABLED=1
RUN npm run build

# ---- Runtime ----
FROM node:22-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0
# node:alpine ships a non-root `node` user (uid 1000). Copy only the standalone
# server plus static assets (no source, no node_modules bloat).
COPY --from=builder --chown=node:node /app/.next/standalone ./
COPY --from=builder --chown=node:node /app/.next/static ./.next/static
USER node
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD wget -qO- http://127.0.0.1:3000/ >/dev/null 2>&1 || exit 1
CMD ["node", "server.js"]
