/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "standalone",
  // Keep the OTel API a single runtime instance (spans from @vercel/otel must be
  // visible to lib/log.ts) and leave the Prometheus client unbundled — it
  // reads Node internals (perf_hooks, process) that bundling mangles.
  serverExternalPackages: ["@opentelemetry/api", "@vercel/otel", "@prometheus-io/client"],
};

export default nextConfig;
