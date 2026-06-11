FROM node:20-alpine AS build
WORKDIR /app
# Next.js evaluates rewrites() at build time and bakes the destination into
# .next/routes-manifest.json, so the proxy target must be set BEFORE `npm run build`.
ARG BACKEND_URL=http://backend:8000
ENV BACKEND_URL=$BACKEND_URL
COPY package.json package-lock.json* ./
RUN npm install
COPY . .
RUN npm run build

FROM node:20-alpine AS run
WORKDIR /app
ENV NODE_ENV=production
# The server proxies /api/* to this backend (see next.config.mjs).
ENV BACKEND_URL=http://backend:8000
COPY --from=build /app ./
EXPOSE 3000
CMD ["npm", "run", "start"]
