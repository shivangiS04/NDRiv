/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "standalone",
  async rewrites() {
    // /health and the public webhook are proxied straight to the API; /api/* goes through the route handler
    const raw = process.env.BACKEND_URL || "http://localhost:8000";
    const b = (raw.startsWith("http") ? raw : `http://${raw}`).replace(/\/$/, "");
    return [{ source: "/health", destination: `${b}/health` }];
  },
};
export default nextConfig;
