# syntax=docker/dockerfile:1
# Cross-build: dependencies and `next build` run on the build host's own
# architecture (--platform=$BUILDPLATFORM). The JavaScript output is
# architecture-independent, and Node under QEMU cannot fetch packages
# (ECONNRESET storms), so only the final `runner` stage is per target
# platform. pnpm-workspace.yaml `supportedArchitectures` makes pnpm fetch the
# sharp binaries for both linux/x64 and linux/arm64, so the traced standalone
# output works on either runtime.
FROM --platform=$BUILDPLATFORM node:24-bookworm-slim AS base

WORKDIR /app

RUN corepack enable pnpm

COPY package.json pnpm-*.yaml ./

RUN --mount=type=cache,target=/root/.local/share/pnpm/store \
  pnpm install --frozen-lockfile --ignore-scripts && pnpm rebuild;

FROM base AS builder

COPY . .

ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1

RUN pnpm --config.verifyDepsBeforeRun=false build;

FROM node:24-bookworm-slim AS runner

WORKDIR /app

ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME="0.0.0.0"

RUN useradd -m -u 1001 nextjs
RUN mkdir .next && chown nextjs:nextjs .next

COPY --from=builder /app/public ./public
COPY --from=builder --chown=nextjs:nextjs /app/.next/standalone ./
COPY --from=builder --chown=nextjs:nextjs /app/.next/static ./.next/static

USER nextjs
EXPOSE 3000

HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
  CMD node -e "fetch('http://127.0.0.1:3000/api/health').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"
  
CMD ["node", "server.js"]
