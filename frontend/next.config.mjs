/** @type {import('next').NextConfig} */
// /health and /api/* are proxied at runtime by route handlers (app/health, app/api/[...path]) so BACKEND_URL can be set per environment.
const nextConfig = {
  output: "standalone",
};
export default nextConfig;
